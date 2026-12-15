from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import random
import sqlite3
import statistics

UK = ZoneInfo('Europe/London')
SLOTS = ('07:30', '12:30', '16:30', '18:00', '20:00', '22:00', '00:00')

def plan(start, days=30):
    """Preassign two distinct slots per day; each seven-day block is balanced."""
    if not isinstance(start, date) or isinstance(start, datetime) or not 1 <= days <= 90:
        raise ValueError('Choose a start date and 1–90 days.')
    rows = []
    for block in range((days+6)//7):
        order = list(SLOTS)
        random.Random(f'{start.isoformat()}:{block}').shuffle(order)
        for i in range(7):
            day = block*7+i
            if day >= days:
                break
            for slot in sorted((order[i], order[(i+3)%7])):
                rows.append((start+timedelta(days=day), slot))
    return rows

def parse_time(value):
    dt = datetime.fromisoformat(value.strip())
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError('Use an ISO timestamp with offset, e.g. 2026-12-15T18:00+00:00.')
    return dt.astimezone(timezone.utc)

def slot_for(dt):
    local = dt.astimezone(UK)
    mins = local.hour*60+local.minute+local.second/60
    for s in SLOTS:
        h,m = map(int,s.split(':'))
        distance = abs(mins-(h*60+m))
        if min(distance,1440-distance) <= 15:
            return s
    return None

class Store:
    def __init__(self, path):
        path=Path(path); path.parent.mkdir(parents=True, exist_ok=True)
        self.db=sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS trials (id INTEGER PRIMARY KEY, label TEXT NOT NULL UNIQUE, published TEXT NOT NULL, seconds INTEGER NOT NULL, observed TEXT, views INTEGER)')
    def close(self):
        self.db.close()
    def add(self,label,published,seconds):
        label=label.strip()
        dt=parse_time(published)
        if not label or len(label)>200 or not 1<=seconds<=180:
            raise ValueError('Enter a unique label and duration 1–180 seconds.')
        if dt>datetime.now(timezone.utc):
            raise ValueError('Publication must already have happened.')
        with self.db:
            self.db.execute('INSERT INTO trials(label,published,seconds) VALUES(?,?,?)',(label,dt.isoformat(),seconds))
    def record(self, rowid, observed, views):
        dt=parse_time(observed)
        row=self.db.execute('SELECT published FROM trials WHERE id=?',(rowid,)).fetchone()
        if row is None: raise ValueError('Select a saved upload.')
        age=(dt-parse_time(row[0])).total_seconds()
        if not 23.5*3600 <= age <= 24.5*3600:
            raise ValueError('24h observation must be taken within 30 minutes of 24h after publication.')
        if dt>datetime.now(timezone.utc) or views<0:
            raise ValueError('Observation cannot be in the future; views must be nonnegative.')
        with self.db:
            self.db.execute('UPDATE trials SET observed=?,views=? WHERE id=?',(dt.isoformat(),views,rowid))
    def rows(self):
        return self.db.execute('SELECT id,label,published,seconds,observed,views FROM trials ORDER BY published DESC').fetchall()
    def delete(self,rowid):
        with self.db: self.db.execute('DELETE FROM trials WHERE id=?',(rowid,))
    def summary(self):
        groups={s:[] for s in SLOTS}
        for _,_,published,_,observed,views in self.rows():
            slot=slot_for(parse_time(published))
            if slot and observed is not None and views is not None: groups[slot].append(views)
        return [(s,len(v),statistics.median(v) if v else None) for s,v in groups.items()]


def pilot_week(start):
    """Seven UK calendar days: two fixed, comparable upload windows per day."""
    if not isinstance(start, date) or isinstance(start, datetime):
        raise ValueError('Choose a valid UK start date.')
    return [(start + timedelta(days=day), slot)
            for day in range(7) for slot in ('12:00', '18:00')]


def upload_patterns(records):
    """Summarise sampled YouTube publish timestamps, not video performance.

    Each (channel_name, selector, Video, ...) row is a latest-scan observation.
    Repeated video IDs count only once per channel, even across scan snapshots.
    Published times are converted from the official timestamp to UK civil time.
    """
    from collections import Counter

    channels = {}
    for record in records:
        try:
            name, selector, video = record[:3]
            ident = video.id
            if (not isinstance(name, str) or not isinstance(selector, str) or
                    not isinstance(ident, str) or not name or not selector or not ident):
                continue
            published = parse_time(video.published)
        except (TypeError, ValueError, AttributeError, IndexError):
            continue
        group = channels.setdefault(selector, {'channel': name, 'videos': {}})
        group['videos'].setdefault(ident, published)

    result = []
    for group in channels.values():
        dates = tuple(group['videos'].values())
        if not dates:
            continue
        local = Counter(stamp.astimezone(UK).strftime('%H:%M') for stamp in dates)
        utc = Counter(stamp.astimezone(timezone.utc).strftime('%H:%M') for stamp in dates)
        uk_time, uk_count = sorted(local.items(), key=lambda x: (-x[1], x[0]))[0]
        utc_time, utc_count = sorted(utc.items(), key=lambda x: (-x[1], x[0]))[0]
        on_hour = sum(stamp.astimezone(UK).minute == 0 for stamp in dates)
        on_half = sum(stamp.astimezone(UK).minute == 30 for stamp in dates)
        result.append({
            'channel': group['channel'],
            'uploads': len(dates),
            'on_hour': on_hour,
            'on_half_hour': on_half,
            'top_uk': uk_time,
            'top_uk_count': uk_count,
            'top_utc': utc_time,
            'top_utc_count': utc_count,
        })
    return sorted(result, key=lambda x: (-x['uploads'], x['channel'].casefold()))
