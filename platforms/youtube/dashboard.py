"""Pulse Social YouTube Intelligence window."""
import json
import os
import queue
import threading
from datetime import datetime, timezone
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from .intelligence import APIError, Budget, Client, load_watchlist, save_watchlist, quota_wait_ms
from .timing import UK
from .table_style import install_youtube_table_style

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

    label(root,'YOUTUBE INTELLIGENCE  /  v0.3',font=('Segoe UI',18,'bold')).pack(anchor='w',padx=14,pady=8)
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
    label(pages['Overview'],'API results stay in memory. No publishing, scraping, derived metrics or historical API statistics.').pack(anchor='w')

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
    key = tk.StringVar(value=os.environ.get('PULSE_YOUTUBE_API_KEY',''))
    interval = tk.StringVar(value='600')
    b = row(settings)
    label(b,'Restricted Google API key (session only)').pack(side='left')
    entry(b,key,secret=True,width=38)
    b = row(settings)
    label(b,'Monitor interval (120–3600 seconds)').pack(side='left')
    entry(b,interval,width=8)
    label(settings,'Local safeguard: 40 searches and 4,000 other requests per Pacific day. Project quota can differ.').pack(anchor='w')
    estimate = tk.StringVar(value='Use a longer interval for all-day monitoring of larger watchlists.')
    label(settings,textvariable=estimate,wraplength=690,justify='left').pack(anchor='w')
    label(settings,'Discovery is manual and separate from automated channel monitoring.').pack(anchor='w')

    live = pages['Live Monitor']
    buttons = row(live)
    columns = [('channel','Channel',160),('title','Video',300),('published','Published (UK)',135),('views','Views',85),('likes','Likes',80),('comments','Comments',80),('event','Evidence',145)]
    monitor_tree = table(live,columns)
    label(live,'Latest 20 uploads per channel. Short video duration does not establish YouTube Shorts status.').pack(anchor='w',pady=4)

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
    current = None
    latest_api = None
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
        def work():
            by_id = {}
            status_rows = []
            video_rows = []
            next_seen = seen.copy()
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
                next_seen[selector] = tuple(dict.fromkeys((*ids, *seen.get(selector, ()))))[:200]
                for v in ids:
                    by_id[v] = name, selector in seen and v not in seen[selector]
            client.diagnostic_channel = None
            videos, missing = client.videos(by_id)
            for v in videos:
                name, added = by_id[v.id]
                def count(raw): return f'{int(raw):,}' if raw.isdecimal() else raw
                video_rows.append((name,v.title,local_time(v.published),count(v.views),count(v.likes),count(v.comments),'New upload' if added else 'Observed'))
            video_rows.extend((by_id[v][0],v,'','','','','Not returned') for v in missing)
            return video_rows,status_rows,cached,next_seen,ok,len(selectors)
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
        nonlocal running,paused,generation,current,failures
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
        current = client,selectors,seconds
        generation += 1
        failures = 0
        running,paused = True,False
        scan()

    def stop():
        nonlocal running,paused,generation,current
        running,paused = False,False
        generation += 1
        current = None
        stop_scan.set()
        cancel()
        routes.clear()
        previous.clear()
        fill(monitor_tree,())
        fill(channel_tree,())
        state.set('Stopped. Live results cleared.')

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
        else:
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
        nonlocal busy,pending,poll_job,failures,routes,previous,running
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
                state.set(f'Degraded ({failures}): {error}')
                if getattr(error,'quota',False):
                    state.set('Quota paused. Monitoring resumes after the next midnight Pacific reset.')
                    pending = root.after(quota_wait_ms(),scan)
                elif getattr(error,'retryable',False):
                    pending = root.after(min(900,30*2**min(failures,5))*1000,scan)
                else:
                    running = False
            else:
                rows,statuses,routes,previous,ok,total = result
                fill(monitor_tree,rows)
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
