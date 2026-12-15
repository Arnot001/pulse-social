"""Read-only YouTube Data API display. No API-data history or derived metrics."""
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import re
import urllib.error
import urllib.parse
import urllib.request

ENDPOINT = 'https://www.googleapis.com/youtube/v3/videos'
VIDEO_ID = re.compile(r'[A-Za-z0-9_-]{11}\Z')


def parse_ids(text):
    ids = []
    for value in re.split(r'[\s,]+', text.strip()):
        if not value:
            continue
        if VIDEO_ID.fullmatch(value):
            ident = value
        else:
            url = urllib.parse.urlsplit(value)
            if url.scheme != 'https' or url.username or url.password or url.port not in (None, 443):
                raise ValueError('Use video IDs or HTTPS YouTube video links.')
            host = url.hostname
            parts = url.path.strip('/').split('/')
            if host == 'youtu.be' and len(parts) == 1:
                ident = parts[0]
            elif host in ('youtube.com', 'www.youtube.com', 'm.youtube.com'):
                if url.path == '/watch':
                    ident = urllib.parse.parse_qs(url.query).get('v', [''])[0]
                elif len(parts) == 2 and parts[0] in ('shorts', 'live', 'embed'):
                    ident = parts[1]
                else:
                    ident = ''
            else:
                ident = ''
            if not VIDEO_ID.fullmatch(ident):
                raise ValueError('Invalid YouTube video link or ID.')
        if ident not in ids:
            ids.append(ident)
    if not 1 <= len(ids) <= 50:
        raise ValueError('Enter 1–50 distinct videos.')
    return tuple(ids)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class Video:
    id: str
    title: str
    published: str
    views: str
    likes: str
    comments: str
    channel_id: str = ''
    duration_seconds: int | None = None


def duration_seconds(value):
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r'P(?:(\d{1,4})D)?(?:T(?:(\d{1,4})H)?(?:(\d{1,4})M)?(?:(\d{1,4})S)?)?', value)
    if not match or not any(x is not None for x in match.groups()) or value.endswith('T'):
        return None
    return sum(int(n or 0)*factor for n,factor in zip(match.groups(), (86400,3600,60,1)))


def publication_time(value):
    try:
        stamp = datetime.fromisoformat(value)
        return stamp.astimezone(timezone.utc) if stamp.utcoffset() is not None else None
    except (TypeError, ValueError, OverflowError):
        return None


def new_upload(video, seen, threshold, observed):
    published = publication_time(video.published)
    return video.id not in seen and published is not None and threshold < published <= observed


def canonical_links(video):
    channel = video.channel_id
    return (
        'https://www.youtube.com/watch?v='+video.id if VIDEO_ID.fullmatch(video.id) else '',
        'https://www.youtube.com/channel/'+channel if re.fullmatch(r'UC[A-Za-z0-9_-]{22}', channel) else '',
    )


def _count(stats, key):
    value = stats.get(key)
    return value if isinstance(value, str) and value.isascii() and value.isdecimal() else 'Unavailable'


def fetch_videos(key, ids, opener=None):
    """One official request. API key is never stored, logged or included in errors."""
    key = key.strip()
    if not key or len(key) > 256 or not key.isascii() or not re.fullmatch(r'[A-Za-z0-9_-]+', key):
        raise ValueError('Enter a valid Google API key.')
    if not 1 <= len(ids) <= 50 or any(not VIDEO_ID.fullmatch(i) for i in ids):
        raise ValueError('Invalid video IDs.')
    params = urllib.parse.urlencode({'part': 'snippet,statistics', 'id': ','.join(ids),
        'fields': 'items(id,snippet(title,publishedAt),statistics(viewCount,likeCount,commentCount))'})
    request = urllib.request.Request(ENDPOINT + '?' + params, headers={'Accept':'application/json', 'X-Goog-Api-Key':key})
    opener = opener or urllib.request.build_opener(NoRedirect())
    try:
        with opener.open(request, timeout=15) as response:
            raw = response.read(2_000_001)
        if len(raw)>2_000_000:
            raise ValueError('YouTube response too large.')
        data = json.loads(raw)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f'YouTube HTTP {exc.code}. Check API access, key restrictions and quota.') from None
    except (OSError, ValueError):
        raise RuntimeError('YouTube connection or response failed.') from None
    if not isinstance(data, dict) or not isinstance(data.get('items'), list):
        raise RuntimeError('Unexpected YouTube API response.')
    return parse_video_result(data, ids)


def parse_video_result(data, ids):
    found = {}
    for item in data['items']:
        if not isinstance(item, dict) or item.get('id') not in ids:
            continue
        snippet, stats = item.get('snippet'), item.get('statistics')
        if not isinstance(snippet, dict): snippet = {}
        if not isinstance(stats, dict): stats = {}
        ident = item['id']
        title = snippet.get('title')
        published = snippet.get('publishedAt')
        details = item.get('contentDetails')
        channel = snippet.get('channelId')
        found[ident] = Video(ident, title if isinstance(title,str) else 'Unavailable', published if isinstance(published,str) else 'Unavailable', _count(stats,'viewCount'), _count(stats,'likeCount'), _count(stats,'commentCount'), channel if isinstance(channel,str) else '', duration_seconds(details.get('duration')) if isinstance(details,dict) else None)
    return datetime.now(timezone.utc), tuple(found[i] for i in ids if i in found), tuple(i for i in ids if i not in found)
