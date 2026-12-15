"""Read-only channel monitoring and discovery. API results stay in memory."""
from collections import deque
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
LIST_KINDS = {'channels':'youtube#channelListResponse',
              'playlistItems':'youtube#playlistItemListResponse',
              'videos':'youtube#videoListResponse',
              'search':'youtube#searchListResponse'}
HOSTS = {'youtube.com', 'www.youtube.com', 'm.youtube.com'}


class APIError(RuntimeError):
    def __init__(self, message, *, retryable=False, quota=False, item_local=False):
        super().__init__(message)
        self.retryable = retryable
        self.quota = quota
        self.item_local = item_local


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
        self.diagnostics = deque(maxlen=100)
        self.diagnostic_channel = None
        self.opener = opener or urllib.request.build_opener(NoRedirect())

    def request(self, endpoint, **params):
        if self.cancelled():
            raise APIError('Scan stopped.')
        kind = LIST_KINDS[endpoint]
        selector = 'handle' if 'forHandle' in params else ('channel-id' if endpoint == 'channels' else 'playlist-id' if endpoint == 'playlistItems' else 'video-batch' if endpoint == 'videos' else 'search')
        candidate = params.get('forHandle') or (params.get('id') if endpoint == 'channels' else None) or self.diagnostic_channel
        try:
            _, channel = channel_input(candidate) if isinstance(candidate, str) else (None, None)
        except ValueError:
            channel = None
        def record(code, shape, *, kind_ok=None, total=None, count=None, per_page=None):
            self.diagnostics.append(dict(endpoint=endpoint, selector=selector, http=code, shape=shape,
                kind_matches=kind_ok, total=total, items=count, results_per_page=per_page, channel=channel,
                time=datetime.now(PACIFIC).isoformat(timespec="seconds")))
        params['fields'] = 'kind,pageInfo(totalResults,resultsPerPage),' + params['fields']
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
            record(e.code,'http-error')
            quota = False
            if e.code == 403:
                try:
                    errors = json.loads(e.read(16384)).get('error', {}).get('errors', [])
                    quota = any(x.get('reason') in ('quotaExceeded','dailyLimitExceeded') for x in errors)
                except (ValueError, TypeError, AttributeError, OSError):
                    pass
            raise APIError(f'YouTube HTTP {e.code}. Check API access and quota.', retryable=e.code == 429 or 500 <= e.code < 600, quota=quota,
                item_local=e.code == 404 and endpoint in ('channels','playlistItems')) from None
        except OSError:
            record(None,'connection-failed')
            raise APIError('YouTube connection failed.', retryable=True) from None
        except ValueError:
            record(200,'invalid-json-or-size')
            raise APIError('Invalid YouTube list response.',item_local=endpoint in ('channels','playlistItems')) from None
        def count(value):
            return value if type(value) is int and 0 <= value <= 10**12 else None
        obj = self.mapping(obj)
        meta = self.mapping(obj.get('pageInfo'))
        total, per_page = count(meta.get('totalResults')), count(meta.get('resultsPerPage'))
        kind_ok = obj.get('kind') == kind
        items = obj.get('items')
        n = len(items) if isinstance(items,list) else None
        no_error = 'error' not in obj and kind_ok and total is not None and per_page is not None
        if no_error and total == 0 and ('items' not in obj or items == []):
            record(200,'confirmed-empty',kind_ok=True,total=total,count=n,per_page=per_page)
            return []
        # Search totalResults is approximate; do not require it to equal page size.
        if no_error and total > 0 and items and isinstance(items,list) and all(isinstance(x,dict) for x in items):
            record(200,'list',kind_ok=True,total=total,count=n,per_page=per_page)
            return items
        record(200,'malformed-list',kind_ok=kind_ok,total=total,count=n,per_page=per_page)
        raise APIError(f'Unexpected YouTube {endpoint} list structure.',
                       item_local=endpoint in ('channels','playlistItems'))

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
            raise APIError('Channel has no usable uploads playlist.', item_local=True)
        return self.mapping(item.get('snippet')).get('title', selector), playlist

    def uploads(self, playlist):
        rows = self.request('playlistItems', part='contentDetails', playlistId=playlist, maxResults=20, fields='items(contentDetails(videoId))')
        return tuple(v for item in rows if isinstance((v := self.mapping(item.get('contentDetails')).get('videoId')), str) and VIDEO_ID.fullmatch(v))

    def videos(self, ids):
        data, missing = [], []
        ids = list(dict.fromkeys(ids))
        for i in range(0, len(ids), 50):
            batch = ids[i:i+50]
            items = self.request('videos', part='snippet,statistics,contentDetails', id=','.join(batch),
                fields='items(id,snippet(title,publishedAt,channelId),statistics(viewCount,likeCount,commentCount),contentDetails(duration))')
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
