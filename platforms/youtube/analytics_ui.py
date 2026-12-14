"""Read-only native UI; credentials, tokens and report rows remain in session."""
from datetime import date, timedelta
import queue
import threading
import tkinter as tk
from tkinter import filedialog, ttk
from .analytics import REPORTS, authorize, report

BG, PANEL, WHITE, PINK = '#070910', '#101827', '#f8f9fc', '#ff0a8a'


def open_analytics(parent):
    existing = getattr(parent, '_youtube_analytics', None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        return existing
    win = tk.Toplevel(parent, bg=BG)
    parent._youtube_analytics = win
    win.title('Pulse Social / YouTube Audience Analytics')
    win.geometry('990x560')
    win.minsize(700, 480)
    out = queue.Queue()
    stop = threading.Event()
    token = None
    job = None
    busy = False
    status = tk.StringVar(value='Disconnected. Choose your Google Desktop OAuth client JSON to connect.')
    today = date.today()
    start = tk.StringVar(value=(today - timedelta(days=29)).isoformat())
    end = tk.StringVar(value=today.isoformat())
    video = tk.StringVar()
    kind = tk.StringVar(value=next(iter(REPORTS)))
    tk.Label(win, text='YOUTUBE / AUDIENCE ANALYTICS', bg=BG, fg=WHITE,
             font=('Segoe UI', 16, 'bold')).pack(anchor='w', padx=14, pady=(12, 5))
    tk.Label(win, text='Own channel only • Google-reported data • Nothing saved • No Studio audience activity heatmap',
             bg=BG, fg=WHITE, wraplength=650, justify='left').pack(anchor='w', padx=14)
    bar = tk.Frame(win, bg=BG)
    bar.pack(fill='x', padx=14, pady=6)
    actions = tk.Frame(win, bg=BG)
    actions.pack(fill='x', padx=14, pady=4)
    table = tk.Frame(win, bg=BG)
    table.pack(fill='both', expand=True, padx=14, pady=6)
    styles = ttk.Style(win)
    styles.configure('Analytics.Treeview', background=PANEL, fieldbackground=PANEL, foreground=WHITE)
    styles.configure('Analytics.Treeview.Heading', background=BG, foreground=WHITE)
    styles.map('Analytics.Treeview', background=[('selected', PINK)])
    tree = ttk.Treeview(table, show='headings', style='Analytics.Treeview')
    ys = ttk.Scrollbar(table, orient='vertical', command=tree.yview)
    xs = ttk.Scrollbar(table, orient='horizontal', command=tree.xview)
    tree.configure(xscrollcommand=xs.set, yscrollcommand=ys.set)
    table.columnconfigure(0, weight=1)
    table.rowconfigure(0, weight=1)
    tree.grid(row=0, column=0, sticky='nsew')
    ys.grid(row=0, column=1, sticky='ns')
    xs.grid(row=1, column=0, sticky='ew')

    def button(text, command):
        widget = tk.Button(actions, text=text, command=command, bg=PANEL, fg=WHITE,
                           activebackground=PINK, activeforeground=WHITE, relief='flat', padx=8)
        widget.pack(side='left', padx=(0, 8))
        return widget

    def work(op, function):
        nonlocal busy
        busy = True
        enable()
        def worker():
            try:
                result = function()
                out.put((op, result, None))
            except (RuntimeError, ValueError) as exc:
                out.put((op, None, str(exc)))
            except Exception:
                out.put((op, None, 'Operation failed. No details or credentials were logged.'))
        threading.Thread(target=worker, daemon=True).start()

    def connect():
        if busy:
            return
        path = filedialog.askopenfilename(parent=win, title='Google Desktop OAuth client JSON',
                                         filetypes=[('JSON files', '*.json')])
        if path:
            status.set('Waiting for manual Google authorization in your browser…')
            work('connect', lambda: authorize(path, stop))

    def clear():
        tree.delete(*tree.get_children())
        tree.configure(columns=())

    def disconnect():
        nonlocal token
        token = None
        clear()
        enable()
        status.set('Disconnected. This session’s report and token were cleared.')

    def request():
        if not token or busy:
            return
        args = (token, kind.get(), start.get(), end.get(), video.get().strip())
        clear()
        status.set('Reading your own channel report…')
        work('report', lambda: report(*args))

    def enable():
        connect_button.config(state='normal' if not (busy or token) else 'disabled')
        for button_ in (run_button, disconnect_button):
            button_.config(state='normal' if token and not busy else 'disabled')

    def poll():
        nonlocal job, busy, token
        try:
            op, result, error = out.get_nowait()
        except queue.Empty:
            pass
        else:
            busy = False
            if error:
                status.set(error)
                if op == 'report' and 'HTTP 401' in error:
                    token = None
            elif op == 'connect':
                token = result
                status.set('Connected read-only. Choose a report.')
            else:
                names, rows = result
                cols = tuple(f'c{i}' for i in range(len(names)))
                tree.configure(columns=cols)
                for col, name in zip(cols, names):
                    tree.heading(col, text=name)
                    tree.column(col, width=max(110, 8 * len(name)))
                for row in rows:
                    tree.insert('', 'end', values=['Unavailable' if x is None else x for x in row])
                status.set(f'{len(rows)} rows returned (limit 200). Empty or suppressed data is not zero.'
                           if rows else 'No data returned. It may be unavailable or privacy-suppressed.')
            enable()
        job = win.after(150, poll)

    ttk.Combobox(bar, textvariable=kind, values=tuple(REPORTS), state='readonly',
                 width=16).grid(row=0, column=0, padx=(0, 8), sticky='w')
    for col, (label, var, width) in enumerate((('From', start, 11), ('To', end, 11),
                                                ('Video ID (retention)', video, 15)), 1):
        group = tk.Frame(bar, bg=BG)
        group.grid(row=0, column=col, padx=(0, 5), sticky='w')
        tk.Label(group, text=label, bg=BG, fg=WHITE).pack(side='left', padx=3)
        tk.Entry(group, textvariable=var, width=width, bg=PANEL, fg=WHITE,
                 insertbackground=WHITE).pack(side='left')
    connect_button = button('Connect Google', connect)
    disconnect_button = button('Disconnect', disconnect)
    run_button = button('Run report', request)
    tk.Label(win, textvariable=status, bg=BG, fg=PINK, wraplength=650,
             justify='left').pack(anchor='w', padx=14, pady=(0, 8))

    def close(event):
        nonlocal token
        if event.widget is win:
            token = None
            stop.set()
            if job is not None:
                win.after_cancel(job)
    win.bind('<Destroy>', close, add='+')
    enable()
    job = win.after(150, poll)
    return win
