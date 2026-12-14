"""Read-only channel monitoring and discovery. API results stay in memory."""
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .monitor import VIDEO_ID, NoRedirect, parse_video_result

PACIFIC = ZoneInfo('America/Los_Angeles')
CHANNEL = re.compile(r'UC[A-Za-z0-9_-]{22}\Z')
HOSTS = {'youtube.com', 'www.youtube.com', 'm.youtube.com'}


class APIError(RuntimeError):
    def __init__(self, message, *, retryable=False, quota=False):
        super().__init__(message)
        self.retryable = retryable
        self.quota = quota


def channel_input(value):
    value = value.strip()
    if '://' in value:
        url = urllib.parse.urlsplit(value)
        pieces = url.path.strip('/').split('/')
        if url.scheme != 'https' or url.hostname not in HOSTS or url.username or url.password or url.port not in (None, 443):
            raise ValueError('Enter an official HTTPS YouTube channel URL.')
        if len(pieces) >= 2 and pieces[0] == 'channel':
            value = pieces[1]
        elif pieces and pieces[0].startswith('@'):
            value = pieces[0]
        else:
            raise ValueError('Use a channel ID or @handle URL.')
    if CHANNEL.fullmatch(value):
        return 'id', value
    if re.fullmatch(r'@[\w.-]{2,30}', value):
        return 'forHandle', value
    raise ValueError('Enter a YouTube channel ID or @handle.')


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
    temporary.replace(path)


def load_watchlist(path):
    if not path.exists():
        return []
    rows = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(rows, list) or len(rows) > 50 or any(not isinstance(row, str) for row in rows):
        raise ValueError('Invalid channel watchlist.')
    return rows


def save_watchlist(path, inputs):
    if len(inputs) > 50:
        raise ValueError('Maximum 50 channels.')
    rows = []
    seen = set()
    for value in inputs:
        field, selector = channel_input(value)
        key = field, selector.casefold() if field == 'forHandle' else selector
        if key not in seen:
            seen.add(key)
            rows.append(selector)
    write_json(path, rows)
    return rows


class Budget:
    """Persistent local request ceiling. This is not the project's actual quota."""
    def __init__(self, file, now=None):
        self.file = Path(file)
        self.now = now or (lambda: datetime.now(PACIFIC))

    def charge(self, search=False):
        day = self.now().astimezone(PACIFIC).date().isoformat()
        state = json.loads(self.file.read_text(encoding='utf-8')) if self.file.exists() else {}
        if state.get('day') != day:
            state = dict(day=day, search=0, regular=0)
        field, limit = ('search', 40) if search else ('regular', 4000)
        if state[field] >= limit:
            raise APIError('Local request budget exhausted until midnight Pacific.', quota=True)
        state[field] += 1
        write_json(self.file, state)
        return state


def quota_wait_ms(now=None):
    # Subtract epoch times, not wall times, to handle 23/25-hour Pacific days.
    now = (now or datetime.now(PACIFIC)).astimezone(PACIFIC)
    reset = datetime.combine(now.date() + timedelta(days=1), time.min, PACIFIC)
    return max(1000, int((reset.timestamp() - now.timestamp()) * 1000) + 2000)


class Client:
    def __init__(self, key, budget, opener=None):
        self.key = key.strip()
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,256}', self.key):
            raise ValueError('Enter a valid Google API key.')
        self.budget = budget
        self.cancelled = lambda: False
        self.opener = opener or urllib.request.build_opener(NoRedirect())

    def request(self, endpoint, **params):
        if self.cancelled():
            raise APIError('Scan stopped.')
        self.budget.charge(endpoint == 'search')
        url = 'https://www.googleapis.com/youtube/v3/' + endpoint + '?' + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={'Accept':'application/json', 'X-Goog-Api-Key':self.key})
        try:
            with self.opener.open(req, timeout=15) as response:
                raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ValueError()
            obj = json.loads(raw)
        except urllib.error.HTTPError as e:
            quota = False
            if e.code == 403:
                try:
                    errors = json.loads(e.read(16384)).get('error', {}).get('errors', [])
                    quota = any(x.get('reason') in ('quotaExceeded','dailyLimitExceeded') for x in errors)
                except (ValueError, TypeError, AttributeError, OSError):
                    pass
            raise APIError(f'YouTube HTTP {e.code}. Check API access and quota.', retryable=e.code == 429 or 500 <= e.code < 600, quota=quota) from None
        except OSError:
            raise APIError('YouTube connection failed.', retryable=True) from None
        except ValueError:
            raise APIError('Invalid YouTube response.') from None
        if not isinstance(obj, dict) or not isinstance(obj.get('items'), list) or not all(isinstance(x, dict) for x in obj['items']):
            raise APIError('Invalid YouTube items response.')
        return obj['items']

    @staticmethod
    def mapping(value):
        return value if isinstance(value, dict) else {}

    def resolve(self, value):
        field, selector = channel_input(value)
        rows = self.request('channels', part='snippet,contentDetails', fields='items(id,snippet(title),contentDetails(relatedPlaylists(uploads)))', **{field:selector})
        if not rows:
            return None
        item = rows[0]
        playlist = self.mapping(self.mapping(item.get('contentDetails')).get('relatedPlaylists')).get('uploads', '')
        if not isinstance(playlist,str) or not re.fullmatch(r'[A-Za-z0-9_-]{4,128}', playlist):
            return None
        return self.mapping(item.get('snippet')).get('title', selector), playlist

    def uploads(self, playlist):
        rows = self.request('playlistItems', part='contentDetails', playlistId=playlist, maxResults=20, fields='items(contentDetails(videoId))')
        return tuple(v for item in rows if isinstance((v := self.mapping(item.get('contentDetails')).get('videoId')), str) and VIDEO_ID.fullmatch(v))

    def videos(self, ids):
        data, missing = [], []
        ids = list(dict.fromkeys(ids))
        for i in range(0, len(ids), 50):
            batch = ids[i:i+50]
            items = self.request('videos', part='snippet,statistics', id=','.join(batch),
                fields='items(id,snippet(title,publishedAt),statistics(viewCount,likeCount,commentCount))')
            _, rows, absent = parse_video_result({'items':items}, batch)
            data.extend(rows)
            missing.extend(absent)
        return data, missing

    def discover(self, term, after=None, duration='any'):
        if not term.strip() or len(term) > 200 or duration not in ('any','short','medium','long'):
            raise ValueError('Enter a search term and a valid duration filter.')
        args = dict(part='snippet', type='video', q=term.strip(), regionCode='GB',
                    relevanceLanguage='en', maxResults=25, videoDuration=duration, fields='items(id(videoId),snippet(title,publishedAt))')
        if after:
            args['publishedAfter'] = after
        return [{**item,'id':self.mapping(item.get('id')),'snippet':self.mapping(item.get('snippet'))}
                for item in self.request('search', **args)]
