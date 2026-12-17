"""Pulse Social YouTube Intelligence window."""
from collections import deque
import json
import os
import queue
import threading
from datetime import datetime, timezone
from pathlib import Path
import tkinter as tk
import webbrowser
from tkinter import ttk

from .intelligence import APIError, Budget, Client, load_watchlist, save_watchlist, quota_wait_ms
from .timing import UK, upload_patterns
from .monitor import canonical_links, new_upload, publication_time
from .table_style import install_youtube_table_style
from .key_vault import KeyVault, KeyVaultError

BG = '#070910'
PANEL = '#101827'
TEXT = '#f8f9fc'
PINK = '#ff0a8a'


def local_time(value):
    try:
        stamp = datetime.fromisoformat(value)
        if stamp.tzinfo is None:
            return 'Unavailable'
        return stamp.astimezone(UK).strftime('%d %b %Y %H:%M %Z')
    except (TypeError, ValueError):
        return 'Unavailable'


def open_dashboard(parent, data_dir=None):
    data = Path(data_dir or Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'Pulse Social')
    watch_file = data / 'youtube-watchlist.json'
    root = tk.Toplevel(parent)
    root.title('Pulse Social / YouTube Intelligence')
    root.geometry('1120x660')
    root.minsize(820, 480)
    root.configure(bg=BG)
    install_youtube_table_style(root)

    def label(page, text='', **kw):
        return tk.Label(page, text=text, bg=BG, fg=TEXT, **kw)

    def button(page, text, command):
        item = tk.Button(page,text=text,command=command,bg=PANEL,fg=TEXT,activebackground=PINK,activeforeground=TEXT, relief='flat',padx=10,pady=5)
        item.pack(side='left', padx=(0,5), pady=3)
        return item

    def entry(page, variable, *, secret=False, width=22):
        e = tk.Entry(page,textvariable=variable,width=width,show='*' if secret else '',bg=PANEL,fg=TEXT,insertbackground=TEXT)
        e.pack(side='left', padx=5, pady=3)
        return e

    def row(page):
        bar = tk.Frame(page,bg=BG)
        bar.pack(fill='x',pady=3)
        return bar

    def table(page, columns):
        frame = tk.Frame(page,bg=BG)
        frame.pack(fill='both',expand=True)
        tree = ttk.Treeview(frame,columns=tuple(k for k,_,_ in columns),show='headings',style='PulseYT.Treeview')
        sy = ttk.Scrollbar(frame,orient='vertical',command=tree.yview)
        sx = ttk.Scrollbar(frame,orient='horizontal',command=tree.xview)
        frame.columnconfigure(0,weight=1)
        frame.rowconfigure(0,weight=1)
        tree.grid(row=0,column=0,sticky='nsew')
        sy.grid(row=0,column=1,sticky='ns')
        sx.grid(row=1,column=0,sticky='ew')
        tree.configure(yscrollcommand=sy.set,xscrollcommand=sx.set)
        for key,title,width in columns:
            def sort(col=key):
                def rank(i):
                    raw = tree.set(i,col).replace(',','')
                    return (0,int(raw)) if raw.isdecimal() else (1,raw.casefold())
                ordered = sorted(tree.get_children(),key=rank,reverse=sort_dirs.get(col,False))
                for position,item in enumerate(ordered): tree.move(item,'',position)
                sort_dirs[col] = not sort_dirs.get(col,False)
            tree.heading(key,text=title,command=sort)
            tree.column(key,width=width,minwidth=70,stretch=key=='title')
        sort_dirs = {}
        tree.tag_configure('alternate',background='#151f30')
        return tree

    def fill(tree, rows):
        tree.delete(*tree.get_children())
        for i, values in enumerate(rows):
            tree.insert('','end',values=values,tags=('alternate',) if i%2 else ())

    label(root,'YOUTUBE INTELLIGENCE  /  v0.4',font=('Segoe UI',18,'bold')).pack(anchor='w',padx=14,pady=8)
    state = tk.StringVar(value='Stopped')
    last = tk.StringVar(value='Last successful refresh: not yet')
    label(root,textvariable=state,anchor='w').pack(fill='x',padx=14)
    label(root,textvariable=last,anchor='w').pack(fill='x',padx=14)
    nav = row(root)
    nav.configure(padx=14)
    content = tk.Frame(root,bg=BG,padx=14,pady=5)
    content.pack(fill='both',expand=True)
    names = ('Overview','Live Monitor','Channel Watchlist','Meme Discovery','Upload Planner','Audience Analytics','Timing Intelligence','Settings')
    pages = {name:tk.Frame(content,bg=BG) for name in names}
    def show(name):
        for pane in pages.values(): pane.pack_forget()
        pages[name].pack(fill='both',expand=True)
    # Keep Settings (and the key field it exposes) reachable at minimum width.
    for group in (names[:4], names[4:]):
        strip = tk.Frame(nav, bg=BG)
        strip.pack(fill='x')
        for name in group:
            button(strip, name, lambda n=name:show(n))
    label(pages['Overview'],'Monitor public uploads, search UK-targeted results and run independent timing experiments.').pack(anchor='w',pady=8)
    label(pages['Overview'],'API results stay in memory. No publishing or scraping; time patterns are sampled, not performance predictions.').pack(anchor='w')

    watch = pages['Channel Watchlist']
    label(watch,'Enter one @handle, channel ID or official channel URL per line (up to 50).').pack(anchor='w')
    inputs = tk.Text(watch,height=9,bg=PANEL,fg=TEXT,insertbackground=TEXT)
    inputs.configure(height=4)
    inputs.pack(fill='x',pady=4)
    watch_status = tk.StringVar()
    try:
        inputs.insert('1.0','\n'.join(load_watchlist(watch_file)))
    except (OSError,ValueError):
        watch_status.set('Watchlist could not be loaded; saved file was left untouched.')
    def save():
        try:
            rows = save_watchlist(watch_file,[line.strip() for line in inputs.get('1.0','end').splitlines() if line.strip()])
            watch_status.set(f'Saved {len(rows)} channels. Restart monitoring to apply changes.')
        except (OSError,ValueError) as e:
            watch_status.set(str(e) if isinstance(e,ValueError) else 'Could not save the channel list.')
    button(row(watch),'SAVE CHANNELS',save)
    label(watch,textvariable=watch_status).pack(anchor='w')
    label(watch,'Channel connection and upload status from the most recent cycle').pack(anchor='w',pady=(8,4))
    channel_tree = table(watch,[('channel','Watchlist channel',180),('status','Status',135),('details','Details',400)])

    settings = pages['Settings']
    vault = KeyVault(data / 'youtube-api-key.dpapi')
    key_status = tk.StringVar(value='Keys are session-only unless you explicitly save one with Windows encryption.')
    initial_key = os.environ.get('PULSE_YOUTUBE_API_KEY','')
    if not initial_key and os.name == 'nt':
        try:
            saved = vault.load()
            if saved:
                initial_key = saved
                key_status.set('Saved key unlocked for this Windows profile.')
        except KeyVaultError as e:
            key_status.set(str(e))
    key = tk.StringVar(value=initial_key)
    del initial_key
    interval = tk.StringVar(value='600')
    b = row(settings)
    label(b,'Restricted Google API key').pack(side='left')
    entry(b,key,secret=True,width=38)
    if os.name == 'nt':
        def save_key():
            try:
                vault.save(key.get().strip())
                key_status.set('Saved with Windows encryption for this user only.')
            except KeyVaultError as e:
                key_status.set(str(e))
        def forget_key():
            try:
                vault.forget()
                key.set('')
                key_status.set('Saved key removed. Stop monitoring to clear an active session key.')
            except KeyVaultError as e:
                key_status.set(str(e))
        actions = row(settings)
        button(actions,'SAVE KEY ENCRYPTED',save_key)
        button(actions,'FORGET SAVED KEY',forget_key)
    label(settings,textvariable=key_status,wraplength=680,justify='left').pack(anchor='w')
    b = row(settings)
    label(b,'Monitor interval (120–3600 seconds)').pack(side='left')
    entry(b,interval,width=8)
    label(settings,'Local safeguard: 40 searches and 4,000 other requests per Pacific day. Project quota can differ.').pack(anchor='w')
    estimate = tk.StringVar(value='Use a longer interval for all-day monitoring of larger watchlists.')
    label(settings,textvariable=estimate,wraplength=690,justify='left').pack(anchor='w')
    label(settings,'Discovery is manual and separate from automated channel monitoring.').pack(anchor='w')

    live = pages['Live Monitor']
    buttons = row(live)
    columns = [('channel','Channel',160),('title','Video',300),('published','Published (UK)',135),('views','Views',85),('likes','Likes',80),('comments','Comments',80),('duration','Duration',80),('event','Evidence',145)]
    filters = row(live)
    date_from = tk.StringVar()
    channel_filter = tk.StringVar()
    min_seconds = tk.StringVar()
    max_seconds = tk.StringVar()
    for caption,var,width in [('From date',date_from,11),('Channel',channel_filter,14),
                              ('Seconds min',min_seconds,5),('Max',max_seconds,5)]:
        label(filters,caption).pack(side='left')
        entry(filters,var,width=width)
    filter_state = tk.StringVar()
    label(live,textvariable=filter_state,anchor='w').pack(fill='x')
    views = ttk.Notebook(live,style='PulseYT.TNotebook')
    views.pack(fill='both',expand=True)
    all_panel, recent_panel = tk.Frame(views,bg=BG),tk.Frame(views,bg=BG)
    views.add(all_panel,text='Latest observed')
    views.add(recent_panel,text='New since monitoring started')
    monitor_tree, recent_tree = table(all_panel,columns),table(recent_panel,columns)
    link_map = {}
    monitor_records = ()
    recent_records = {}
    def render_records():
        try:
            day = datetime.strptime(date_from.get().strip(),'%Y-%m-%d').date() if date_from.get().strip() else None
            low = int(min_seconds.get()) if min_seconds.get().strip() else None
            high = int(max_seconds.get()) if max_seconds.get().strip() else None
            if (low is not None and low < 0) or (high is not None and high < 0) or (low is not None and high is not None and low > high):
                raise ValueError()
        except ValueError:
            filter_state.set('Use YYYY-MM-DD and nonnegative seconds, with minimum no higher than maximum.')
            return
        channel = channel_filter.get().strip().casefold()
        def match(record):
            name, selector, video, _ = record
            if channel and channel not in name.casefold() and channel not in selector.casefold():
                return False
            stamp = publication_time(video.published)
            duration = video.duration_seconds
            return ((day is None or (stamp is not None and stamp.astimezone(UK).date() >= day))
                    and (low is None or (duration is not None and duration >= low))
                    and (high is None or (duration is not None and duration <= high)))
        def render(tree, records, *, recent=False):
            rows, targets = [], []
            for name,selector,video,added in records:
                duration = video.duration_seconds
                def count(raw): return f'{int(raw):,}' if raw.isdecimal() else raw
                rows.append((name,video.title,local_time(video.published),count(video.views),count(video.likes),count(video.comments),
                             'Unavailable' if duration is None else f'{duration:,} s','New upload' if added or recent else 'Observed'))
                targets.append(canonical_links(video))
            fill(tree,rows)
            link_map[tree] = dict(zip(tree.get_children(),targets))
        observed = [r for r in monitor_records if match(r)]
        recent = sorted((r for r in recent_records.values() if match(r)),key=lambda r:publication_time(r[2].published),reverse=True)
        render(monitor_tree,observed)
        render(recent_tree,recent,recent=True)
        filter_state.set(f'{len(observed)} matching observed video(s); {len(recent)} new since Start. Duration is not a YouTube Shorts label.')
    def open_selected(index=0):
        tree = recent_tree if views.select() == str(recent_panel) else monitor_tree
        selection = tree.selection()
        url = link_map.get(tree,{}).get(selection[0],('',''))[index] if selection else ''
        if url:
            webbrowser.open(url)
        else:
            filter_state.set('Select a video with a verified YouTube link.')
    for tree in (monitor_tree,recent_tree):
        tree.bind('<Double-1>',lambda e:open_selected())
        tree.bind('<Return>',lambda e:open_selected())
    actions = row(live)
    actions.pack_configure(before=views)
    button(actions,'APPLY FILTERS',render_records)
    button(actions,'OPEN VIDEO',open_selected)
    button(actions,'OPEN CHANNEL',lambda:open_selected(1))

    discovery = pages['Meme Discovery']
    opts = row(discovery)
    term = tk.StringVar(value='British humour')
    start_date = tk.StringVar()
    duration = tk.StringVar(value='any')
    for caption,var,width in [('Search',term,24),('After (YYYY-MM-DD)',start_date,12),('Duration',duration,8)]:
        label(opts,caption).pack(side='left')
        entry(opts,var,width=width)
    label(discovery,'UK-targeted English search; not verified UK viewers. Duration: any / short / medium / long.').pack(anchor='w',pady=4)
    discovery_table = table(discovery,[('title','YouTube title',430),('published','Published (UK)',165),('id','Video ID',160)])
    discover_state = tk.StringVar()
    label(discovery,textvariable=discover_state).pack(anchor='w')

    for name, explanation in [('Upload Planner','Plan and record your own upload experiments.'),('Timing Intelligence','Review manually logged results without mixing in API statistics.')]:
        label(pages[name],explanation).pack(anchor='w',pady=5)
        def timing():
            from .ui import open_window
            existing = getattr(root,'timing_lab',None)
            if existing is not None and existing.winfo_exists():
                existing.lift()
            else:
                root.timing_lab = open_window(root)
        button(row(pages[name]),'OPEN TIMING LAB',timing)
    patterns_page = pages['Timing Intelligence']
    label(patterns_page,
          'Public upload-time patterns from the latest channel scan only. Repeated times are not evidence of better views.',
          wraplength=800, justify='left').pack(anchor='w', pady=(12, 4))
    pattern_state = tk.StringVar(value='Start Live Monitor to analyse sampled publication timestamps.')
    label(patterns_page, textvariable=pattern_state, wraplength=800,
          justify='left').pack(anchor='w', pady=4)
    pattern_tree = table(patterns_page, [
        ('channel', 'Channel', 170), ('n', 'Uploads', 70),
        ('hour', ':00', 60), ('half', ':30', 60),
        ('boundary', 'On :00 or :30', 110),
        ('uk', 'Top UK time', 110), ('uk_n', 'Repeats', 80),
        ('utc', 'Top UTC time', 110), ('utc_n', 'Repeats', 80),
    ])

    def refresh_patterns():
        patterns = upload_patterns(monitor_records)
        fill(pattern_tree, [
            (p['channel'], p['uploads'], p['on_hour'], p['on_half_hour'],
             f"{(p['on_hour'] + p['on_half_hour']) / p['uploads']:.0%}",
             p['top_uk'], p['top_uk_count'], p['top_utc'], p['top_utc_count'])
            for p in patterns
        ])
        pattern_state.set(
            f'{len(patterns)} sampled channel(s). Each video counted once per channel. UK times adjust for BST/GMT.'
            if patterns else 'No sampled uploads available. Start Live Monitor and wait for a completed scan.'
        )
    button(row(patterns_page), 'REFRESH TIME PATTERNS', refresh_patterns)

    audience = pages['Audience Analytics']
    label(audience, 'Read raw reports for your own channel. An API key cannot access private analytics.',
          wraplength=650, justify='left').pack(anchor='w', pady=8)
    label(audience, 'Requires a Google Desktop OAuth client and your consent. No reports or tokens are saved.',
          wraplength=650, justify='left').pack(anchor='w')
    def analytics():
        from .analytics_ui import open_analytics
        open_analytics(root)
    button(row(audience), 'OPEN AUDIENCE ANALYTICS', analytics)

    messages = queue.Queue()
    budget = Budget(data / 'youtube-request-budget.json')
    running = paused = busy = False
    generation = failures = 0
    pending = None
    poll_job = None
    stop_scan = threading.Event()
    routes = {}
    previous = {}
    observed_until = {}
    session_start = None
    current = None
    latest_api = None
    monitor_events = deque(maxlen=500)

    def log_monitor_event(message):
        # A bounded, in-memory log: no keys, tokens, request headers or device data.
        timestamp = datetime.now(UK).strftime('%d %b %Y %H:%M:%S %Z')
        monitor_events.append(f'{timestamp} | {message}')

    def copy_monitor_log():
        if not monitor_events:
            filter_state.set('No monitoring log yet. Press START to collect events.')
            return
        lines = [
            'PULSE SOCIAL / YOUTUBE INTELLIGENCE / MONITOR LOG',
            'Copied (UK): ' + datetime.now(UK).strftime('%d %b %Y %H:%M:%S %Z'),
            'Session events (most recent 500):',
            *monitor_events,
            '',
            f'New since monitoring started (currently available): {len(recent_records)}',
            'Channel\tTitle\tPublished (UK)\tViews\tLikes\tComments\tSeconds\tVideo link',
        ]
        def add_video(name, video):
            video_url, _ = canonical_links(video)
            def clean(value):
                return ' '.join(str(value).split())
            return '\t'.join(map(clean, (
                name, video.title, local_time(video.published),
                video.views, video.likes, video.comments,
                video.duration_seconds if video.duration_seconds is not None else 'Unavailable',
                video_url,
            )))
        for name, _selector, video, _new in recent_records.values():
            lines.append(add_video(name, video))
        lines.extend((
            '', f'Latest observed video snapshot: {len(monitor_records)}',
            'Channel\tTitle\tPublished (UK)\tViews\tLikes\tComments\tSeconds\tVideo link',
        ))
        for name, _selector, video, _new in monitor_records:
            lines.append(add_video(name, video))
        try:
            root.clipboard_clear()
            root.clipboard_append('\n'.join(lines))
            root.update_idletasks()
        except tk.TclError:
            filter_state.set('Clipboard unavailable. Monitoring data was not changed.')
        else:
            filter_state.set(f'Copied {len(monitor_events)} events, {len(recent_records)} new uploads and {len(monitor_records)} observed videos.')

    button(buttons,'COPY MONITOR LOG',copy_monitor_log)
    def copy_report():
        if latest_api is None:
            state.set('No API diagnostics available yet.')
            return
        root.clipboard_clear()
        report = tuple(latest_api.diagnostics)
        root.clipboard_append(json.dumps({'status':state.get(),'last_refresh':last.get(),'api':report},indent=2))
    button(buttons,'COPY API DIAGNOSTICS',copy_report)

    def launch(kind, function):
        nonlocal busy
        if busy:
            return False
        busy = True
        epoch = generation
        def worker():
            try:
                messages.put((epoch,kind,function(),None))
            except Exception as e:
                messages.put((epoch,kind,None,e if isinstance(e,(APIError,ValueError)) else APIError('Request failed; check connectivity.',retryable=True)))
        threading.Thread(target=worker,daemon=True).start()
        return True

    def scan():
        nonlocal pending,stop_scan,latest_api
        pending = None
        if not running or paused:
            return
        if busy:
            pending = root.after(500,scan)
            return
        client, selectors, _ = current
        latest_api = client
        stop_scan = threading.Event()
        client.cancelled = stop_scan.is_set
        cached = routes.copy()
        seen = previous.copy()
        watermarks = observed_until.copy()
        initial = session_start
        cutoff = datetime.now(timezone.utc)
        def work():
            by_id = {}
            status_rows = []
            video_rows = []
            next_seen = seen.copy()
            next_watermarks = watermarks.copy()
            accepted = {}
            ok = 0
            for selector in selectors:
                client.diagnostic_channel = selector
                try:
                    resolved = cached.get(selector) or client.resolve(selector)
                    if not resolved:
                        status_rows.append((selector,'Unavailable','YouTube returned no matching channel. Check the exact @handle.'))
                        continue
                    cached[selector] = resolved
                    name, playlist = resolved
                    ids = client.uploads(playlist)
                except APIError as e:
                    if not e.item_local:
                        raise
                    cached.pop(selector,None)
                    status_rows.append((selector,'Channel error',str(e)))
                    continue
                ok += 1
                status_rows.append((selector,'Monitoring' if ids else 'No public uploads',f'{len(ids)} public uploads returned.'))
                accepted[selector] = ids
                for v in ids:
                    by_id.setdefault(v,(name,selector))
            client.diagnostic_channel = None
            videos, missing = client.videos(by_id)
            missing_ids = set(missing)
            for selector,ids in accepted.items():
                # Never advance a channel's new-upload watermark past unresolved video details.
                if not any(v in missing_ids for v in ids):
                    next_watermarks[selector] = cutoff
                next_seen[selector] = tuple(dict.fromkeys((*(v for v in ids if v not in missing_ids), *seen.get(selector, ()))))[:200]
            for v in videos:
                name,selector = by_id[v.id]
                added = new_upload(v,seen.get(selector,()),watermarks.get(selector,initial),cutoff)
                video_rows.append((name,selector,v,added))
            return video_rows,status_rows,cached,next_seen,next_watermarks,ok,len(selectors)
        if launch('scan',work):
            state.set('Scanning public uploads…')
        else:
            pending = root.after(500,scan)

    def cancel():
        nonlocal pending
        if pending is not None:
            root.after_cancel(pending)
            pending = None

    def start():
        nonlocal running,paused,generation,current,failures,session_start,monitor_records
        if running or busy:
            return
        try:
            seconds = int(interval.get())
            selectors = load_watchlist(watch_file)
            if not selectors or not 120 <= seconds <= 3600:
                raise ValueError('Save at least one channel and enter a 120–3600 second interval.')
            client = Client(key.get(),budget)
            count = len(selectors)
            worst = count + (90_000 // seconds + 1) * (count + (count * 20 + 49) // 50)
            estimate.set(f'Up to {worst:,} requests over a full Pacific day at this setting (local cap: 4,000).'
                         + (' Increase the interval for all-day operation.' if worst > 4000 else ''))
        except (ValueError,OSError) as e:
            state.set(str(e) if isinstance(e,ValueError) else 'Could not load the watchlist.')
            return
        routes.clear()
        previous.clear()
        observed_until.clear()
        monitor_records = ()
        recent_records.clear()
        session_start = datetime.now(timezone.utc)
        monitor_events.clear()
        log_monitor_event(f'Monitoring started; {count} channels; interval {seconds}s.')
        render_records()
        current = client,selectors,seconds
        generation += 1
        failures = 0
        running,paused = True,False
        scan()

    def stop():
        nonlocal running,paused,generation,current,monitor_records
        running,paused = False,False
        generation += 1
        current = None
        stop_scan.set()
        cancel()
        routes.clear()
        previous.clear()
        observed_until.clear()
        monitor_records = ()
        recent_records.clear()
        render_records()
        refresh_patterns()
        fill(channel_tree,())
        state.set('Stopped. Live results cleared.')
        log_monitor_event('Monitoring stopped. Last session log retained until next Start or window close.')

    def pause():
        nonlocal paused,generation
        if not running:
            return
        paused = not paused
        if paused:
            stop_scan.set()
            generation += 1
            cancel()
            state.set('Paused')
            log_monitor_event('Monitoring paused.')
        else:
            log_monitor_event('Monitoring resumed.')
            scan()

    def search():
        try:
            client = Client(key.get(),budget)
            query,dur = term.get(),duration.get()
            day = start_date.get().strip()
            after = datetime.strptime(day,'%Y-%m-%d').replace(tzinfo=UK).astimezone(timezone.utc).isoformat().replace('+00:00','Z') if day else None
        except ValueError as e:
            discover_state.set(str(e))
            return
        discover_state.set('Searching YouTube…' if launch('search',lambda:client.discover(query,after,dur)) else 'Wait for the current request to finish.')

    def process():
        nonlocal busy,pending,poll_job,failures,routes,previous,running,observed_until,monitor_records
        try:
            epoch,kind,result,error = messages.get_nowait()
        except queue.Empty:
            poll_job = root.after(150,process)
            return
        busy = False
        if kind == 'search':
            if error:
                discover_state.set(str(error))
            else:
                fill(discovery_table,((x.get('snippet',{}).get('title',''),local_time(x.get('snippet',{}).get('publishedAt')),x.get('id',{}).get('videoId','')) for x in result))
                discover_state.set(f'{len(result)} public results returned.')
        elif epoch == generation and running and not paused:
            if error:
                failures += 1
                log_monitor_event(f'Scan failed ({failures} consecutive): {error}')
                state.set(f'Degraded ({failures}): {error}')
                if getattr(error,'quota',False):
                    state.set('Quota paused. Monitoring resumes after the next midnight Pacific reset.')
                    pending = root.after(quota_wait_ms(),scan)
                elif getattr(error,'retryable',False):
                    pending = root.after(min(900,30*2**min(failures,5))*1000,scan)
                else:
                    running = False
            else:
                rows,statuses,routes,previous,observed_until,ok,total = result
                newly_detected = sum(1 for _name, _selector, _video, is_new in rows if is_new)
                log_monitor_event(f'Scan completed: {ok}/{total} channels, {len(rows)} visible video records, {newly_detected} newly detected uploads.')
                for channel, channel_status, details in statuses:
                    if channel_status != 'Monitoring':
                        log_monitor_event(f'Channel {channel}: {channel_status}; {details}')
                monitor_records = rows
                for record in rows:
                    ident = record[2].id
                    if record[3] or ident in recent_records:
                        recent_records[ident] = record
                # The recent feed is current API data, not retained snapshots.
                for ident in list(recent_records):
                    if not any(r[2].id == ident for r in rows):
                        del recent_records[ident]
                render_records()
                refresh_patterns()
                fill(channel_tree,statuses)
                if ok:
                    last.set('Last successful refresh: '+datetime.now(UK).strftime('%d %b %H:%M:%S %Z')+f' ({ok}/{total} channels)')
                    health = ('Recovered' if failures else 'Healthy') if ok == total else 'Degraded / partial scan'
                    state.set(f'{health} / {ok} of {total} channels refreshed')
                    failures = 0 if ok == total else failures+1
                else:
                    failures += 1
                    state.set(f'Degraded ({failures}) / no channels refreshed (0 of {total}); retry scheduled')
                pending = root.after(current[2]*1000,scan)
        poll_job = root.after(150,process)

    for title,callback in [('START',start),('PAUSE / RESUME',pause),('STOP',stop)]: button(buttons,title,callback)
    button(opts,'SEARCH',search)
    label(pages['Overview'],'Open Settings to provide a key, then save channels before pressing Start.').pack(anchor='w',pady=8)
    show('Overview')
    def close(event):
        if event.widget is root:
            stop_scan.set()
            cancel()
            if poll_job is not None:
                root.after_cancel(poll_job)
    root.bind('<Destroy>',close,add='+')
    poll_job = root.after(150,process)
    return root
