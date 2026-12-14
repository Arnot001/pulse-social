"""Session-only Google Desktop OAuth and own-channel raw Analytics reports."""
import base64
from datetime import date
import hashlib
from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import secrets
from time import monotonic
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, build_opener
from pathlib import Path
import webbrowser

from .monitor import NoRedirect

AUTH = 'https://accounts.google.com/o/oauth2/v2/auth'
TOKEN = 'https://oauth2.googleapis.com/token'
REPORT = 'https://youtubeanalytics.googleapis.com/v2/reports'
SCOPES = ('https://www.googleapis.com/auth/yt-analytics.readonly',
          'https://www.googleapis.com/auth/youtube.readonly')
REPORTS = {
    'Performance': ('day', 'views,engagedViews,estimatedMinutesWatched,subscribersGained,subscribersLost', ''),
    'Geography': ('country', 'views,estimatedMinutesWatched', '-views'),
    'Videos': ('video', 'views,estimatedMinutesWatched', '-views'),
    'Video retention': ('elapsedVideoTimeRatio', 'audienceWatchRatio,relativeRetentionPerformance', ''),
}


def desktop_config(path):
    try:
        with Path(path).open('rb') as file:
            raw = file.read(32_769)
        if len(raw) > 32_768:
            raise ValueError
        config = json.loads(raw)['installed']
        client, secret = config['client_id'], config['client_secret']
        if not (isinstance(client, str) and client.endswith('.apps.googleusercontent.com')
                and len(client) <= 256 and isinstance(secret, str) and 1 <= len(secret) <= 512):
            raise ValueError
        return client, secret
    except (OSError, ValueError, TypeError, KeyError):
        raise ValueError('Choose a valid Google Desktop OAuth client JSON file.') from None


def exchange(request, opener=None):
    try:
        with (opener or build_opener(NoRedirect())).open(request, timeout=15) as response:
            raw = response.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ValueError
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise ValueError
        return result
    except HTTPError as exc:
        raise RuntimeError(f'Google returned HTTP {exc.code}. No report was saved.') from None
    except (OSError, ValueError):
        raise RuntimeError('Google connection or response failed.') from None


def authorize(path, stop, browser=webbrowser.open, timeout=120):
    client, secret = desktop_config(path)
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    result = {}

    class Callback(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(2)
            super().setup()

        def log_message(self, *args):
            pass  # No OAuth code in HTTP access logs.

        def do_GET(self):
            parts = urlsplit(self.path)
            params = parse_qs(parts.query)
            supplied = params.get('state', [])
            if parts.path != '/callback' or len(supplied) != 1 or not secrets.compare_digest(
                    supplied[0].encode(), state.encode()):
                self.send_error(404)
                return
            code = params.get('code', [])
            if len(code) == 1 and not params.get('error') and len(code[0]) <= 2048:
                result['code'] = code[0]
            else:
                result['denied'] = True
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            self.wfile.write(b'Return to Pulse Social. You may close this browser tab.')

    with HTTPServer(('127.0.0.1', 0), Callback) as server:
        server.timeout = .25
        redirect = f'http://127.0.0.1:{server.server_port}/callback'
        args = {'client_id': client, 'redirect_uri': redirect, 'response_type': 'code',
                'scope': ' '.join(SCOPES), 'state': state, 'code_challenge': challenge,
                'code_challenge_method': 'S256', 'access_type': 'online'}
        if not browser(AUTH + '?' + urlencode(args)):
            raise RuntimeError('Could not open your default browser.')
        end = monotonic() + timeout
        while not result and not stop.is_set() and monotonic() < end:
            server.handle_request()
    if stop.is_set() or not result.get('code'):
        raise RuntimeError('Google authorization was cancelled, denied or timed out.')
    form = {'client_id': client, 'client_secret': secret, 'code': result['code'],
            'code_verifier': verifier, 'redirect_uri': redirect, 'grant_type': 'authorization_code'}
    data = exchange(Request(TOKEN, data=urlencode(form).encode(),
                            headers={'Accept': 'application/json'}))
    token = data.get('access_token')
    granted = data.get('scope')
    if not (isinstance(token, str) and token.isascii() and 0 < len(token) <= 4096 and
            all(33 <= ord(c) <= 126 for c in token) and
            (granted is None or (isinstance(granted, str) and set(granted.split()) == set(SCOPES)))):
        raise RuntimeError('Google did not grant the requested read-only access.')
    return token


def report(token, kind, start, end, video='', opener=None):
    from .monitor import VIDEO_ID
    try:
        start, end = date.fromisoformat(start), date.fromisoformat(end)
        dims, metrics, sort = REPORTS[kind]
    except (KeyError, TypeError, ValueError):
        raise ValueError('Choose a report and enter dates as YYYY-MM-DD.') from None
    if not 0 <= (end - start).days <= 89 or end > date.today():
        raise ValueError('Choose an ordered date range of up to 90 days ending today or earlier.')
    args = {'ids': 'channel==MINE', 'startDate': start.isoformat(), 'endDate': end.isoformat(),
            'metrics': metrics, 'dimensions': dims, 'maxResults': '200'}
    if sort:
        args['sort'] = sort
    if kind == 'Video retention':
        if not VIDEO_ID.fullmatch(video):
            raise ValueError('Enter one YouTube video ID for retention.')
        args['filters'] = 'video==' + video
    data = exchange(Request(REPORT + '?' + urlencode(args), headers={'Authorization': 'Bearer ' + token,
                            'Accept': 'application/json'}), opener)
    heads, rows = data.get('columnHeaders'), data.get('rows', [])
    if not isinstance(heads, list) or not all(isinstance(h, dict) and isinstance(h.get('name'), str)
                                              for h in heads) or not isinstance(rows, list):
        raise RuntimeError('Unexpected YouTube Analytics report format.')
    if not all(isinstance(row, list) and len(row) == len(heads) for row in rows):
        raise RuntimeError('Unexpected YouTube Analytics report rows.')
    return [head['name'] for head in heads], rows[:200]
