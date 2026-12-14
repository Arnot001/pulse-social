"""Separate, in-memory live monitor; manual Start/Stop, no uploads or scraping."""
import os
import queue
import threading
import tkinter as tk
from tkinter import ttk
import webbrowser
from .monitor import parse_ids, fetch_videos
from .timing import UK

BG='#070910'; PANEL='#101827'; TEXT='#f8f9fc'; MUTED='#93a0b4'; PINK='#ff0a8a'


def open_monitor(parent):
    root=tk.Toplevel(parent); root.title('Pulse Social / YouTube Live Monitor'); root.geometry('1080x620'); root.minsize(760,480); root.configure(bg=BG)
    def label(p,text,**kw): return tk.Label(p,text=text,bg=BG,fg=TEXT,**kw)
    def btn(p,text,fn): return tk.Button(p,text=text,command=fn,bg=PANEL,fg=TEXT,activebackground=PINK,activeforeground=TEXT,relief='flat',padx=12,pady=6)
    label(root,'YOUTUBE / LIVE MONITOR',font=('Segoe UI',20,'bold')).pack(anchor='w',padx=16,pady=(12,4))
    label(root,'Source: YouTube Data API • Current public counts only • No historical API data or scores',font=('Segoe UI',10)).pack(anchor='w',padx=16)
    controls=tk.Frame(root,bg=BG); controls.pack(fill='x',padx=16,pady=10)
    label(controls,'Google API key (session only)').grid(row=0,column=0,sticky='w')
    key=tk.StringVar(value=os.environ.get('PULSE_YOUTUBE_API_KEY',''))
    tk.Entry(controls,textvariable=key,show='*',bg=PANEL,fg=TEXT,insertbackground=TEXT).grid(row=0,column=1,sticky='ew',padx=8)
    btn(controls,'API SETUP',lambda:webbrowser.open('https://developers.google.com/youtube/data/getting-started')).grid(row=0,column=2,padx=3)
    controls.columnconfigure(1,weight=1)
    label(root,'Paste up to 50 public video IDs / Shorts links, separated by spaces or newlines.').pack(anchor='w',padx=16)
    ids=tk.Text(root,height=4,bg=PANEL,fg=TEXT,insertbackground=TEXT,wrap='word'); ids.pack(fill='x',padx=16,pady=5)
    bar=tk.Frame(root,bg=BG); bar.pack(fill='x',padx=16,pady=5)
    status=tk.StringVar(value='STOPPED • No API calls made'); last=tk.StringVar(value='Last successful refresh: —')
    frame=tk.Frame(root,bg=BG); frame.pack(fill='both',expand=True,padx=16,pady=6)
    columns=[('id','Video ID',105),('title','Title',290),('published','Published (YouTube UTC)',180),('views','Views',100),('likes','Likes',95),('comments','Comments',95)]
    tree=ttk.Treeview(frame,columns=[c[0] for c in columns],show='headings'); sy=ttk.Scrollbar(frame,orient='vertical',command=tree.yview); sx=ttk.Scrollbar(frame,orient='horizontal',command=tree.xview)
    tree.configure(yscrollcommand=sy.set,xscrollcommand=sx.set); frame.rowconfigure(0,weight=1); frame.columnconfigure(0,weight=1)
    tree.grid(row=0,column=0,sticky='nsew'); sy.grid(row=0,column=1,sticky='ns'); sx.grid(row=1,column=0,sticky='ew')
    for col,name,w in columns: tree.heading(col,text=name); tree.column(col,width=w,minwidth=65)
    tk.Label(root,textvariable=last,bg=BG,fg=MUTED).pack(anchor='w',padx=16)
    tk.Label(root,textvariable=status,bg=BG,fg=PINK,wraplength=700,justify='left').pack(anchor='w',padx=16,pady=(2,10))
    label(root,'Raw lifetime totals may lag or be revised. No UK viewer location or exact best upload time is inferred.',font=('Segoe UI',9)).pack(anchor='w',padx=16,pady=(0,8))
    messages=queue.Queue(); generation=0; active=False; inflight=False; pending=None; poll_id=None; closed=False; settings=None
    def clear():
        tree.delete(*tree.get_children()); last.set('Last successful refresh: —')
    def request():
        nonlocal inflight,pending
        pending=None
        if not active or closed or inflight: return
        inflight=True; token=generation; args=settings
        status.set('RUNNING • Requesting current YouTube counts...')
        def worker():
            try: messages.put((token,fetch_videos(*args),None))
            except Exception as exc: messages.put((token,None,str(exc)))
        threading.Thread(target=worker,daemon=True).start()
    def start():
        nonlocal generation,active,settings
        if active or inflight: return
        try:
            parsed=parse_ids(ids.get('1.0','end')); credential=key.get().strip()
            if not credential: raise ValueError('Enter your Google API key first.')
        except ValueError as exc: status.set(str(exc)); return
        generation+=1; active=True; settings=(credential,parsed); clear(); start_button.config(state='disabled'); stop_button.config(state='normal'); request()
    def stop():
        nonlocal generation,active,pending,settings
        generation+=1; active=False; settings=None
        if pending is not None: root.after_cancel(pending); pending=None
        clear(); status.set('STOPPED • Live data cleared'); stop_button.config(state='disabled'); start_button.config(state='disabled' if inflight else 'normal')
    def poll():
        nonlocal inflight,pending,poll_id,active,settings
        if closed: return
        try:
            token,result,error=messages.get_nowait()
        except queue.Empty: pass
        else:
            inflight=False
            if active and token==generation:
                if error:
                    clear(); status.set('STOPPED • '+error); active=False; settings=None; stop_button.config(state='disabled'); start_button.config(state='normal')
                else:
                    stamp,videos,missing=result; clear()
                    for v in videos: tree.insert('','end',values=(v.id,v.title,v.published,v.views,v.likes,v.comments))
                    for ident in missing: tree.insert('','end',values=(ident,'Not returned / unavailable','—','—','—','—'))
                    last.set('Last successful refresh: '+stamp.astimezone(UK).strftime('%d %b %H:%M:%S %Z'))
                    status.set(f'RUNNING • {len(videos)} videos returned; {len(missing)} unavailable • Next request in 60 seconds')
                    pending=root.after(60_000,request)
            elif not active: start_button.config(state='normal')
        poll_id=root.after(150,poll)
    def destroy(event):
        nonlocal closed,settings
        if event.widget is root:
            closed=True; settings=None; key.set('')
            for ident in (pending,poll_id):
                if ident is not None:
                    try: root.after_cancel(ident)
                    except tk.TclError: pass
    start_button=btn(bar,'START MONITOR',start); start_button.pack(side='left')
    stop_button=btn(bar,'STOP',stop); stop_button.pack(side='left',padx=8); stop_button.config(state='disabled')
    root.bind('<Destroy>',destroy,add='+'); poll_id=root.after(150,poll); return root
