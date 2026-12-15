import sqlite3
import os
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date, datetime, timedelta
from pathlib import Path
import webbrowser
from .timing import Store, UK, parse_time, plan, pilot_week

BG='#070910'; PANEL='#101827'; TEXT='#f8f9fc'; MUTED='#93a0b4'; ACCENT='#ff0a8a'

def open_window(parent):
    root=tk.Toplevel(parent); root.title('Pulse Social / YouTube Timing Lab'); root.geometry('1050x680'); root.minsize(760,520); root.configure(bg=BG)
    store=Store(Path(os.environ.get('LOCALAPPDATA',Path.home()))/'Pulse Social'/'youtube-timing.db')
    def label(p,text,**kw): return tk.Label(p,text=text,bg=BG,fg=TEXT,**kw)
    def button(p,text,cmd): return tk.Button(p,text=text,command=cmd,bg=PANEL,fg=TEXT,activebackground=ACCENT,activeforeground=TEXT,relief='flat',padx=10,pady=5)
    header=tk.Frame(root,bg=BG); header.pack(fill='x',padx=14,pady=10)
    label(header,'YOUTUBE / TIMING LAB',font=('Segoe UI',20,'bold')).pack(side='left')
    button(header,'OPEN YOUTUBE STUDIO',lambda:webbrowser.open('https://studio.youtube.com/')).pack(side='right')
    def open_live():
        from .monitor_ui import open_monitor
        existing=getattr(root,'live_monitor',None)
        if existing is not None and existing.winfo_exists(): existing.lift(); return
        root.live_monitor=open_monitor(root)
    button(header,'LIVE MONITOR',open_live).pack(side='right',padx=8)
    label(root,'LOCAL EXPERIMENT • UK time • Manual Studio observations only • No automated collection or publishing',font=('Segoe UI',10)).pack(anchor='w',padx=14)
    tabs=ttk.Notebook(root); tabs.pack(fill='both',expand=True,padx=14,pady=10)
    ledger=tk.Frame(tabs,bg=BG); schedule=tk.Frame(tabs,bg=BG); report=tk.Frame(tabs,bg=BG)
    tabs.add(ledger,text='Upload log'); tabs.add(schedule,text='Upload schedule'); tabs.add(report,text='Timing results')
    form=tk.Frame(ledger,bg=BG); form.pack(fill='x',pady=6)
    def field(p,title,default,width):
        box=tk.Frame(p,bg=BG); box.pack(side='left',padx=5,pady=3)
        label(box,title).pack(anchor='w'); var=tk.StringVar(value=default); tk.Entry(box,textvariable=var,width=width,bg=PANEL,fg=TEXT,insertbackground=TEXT).pack(); return var
    name=field(form,'Unique video label','',24); pub=field(form,'Published (ISO + offset)',datetime.now(UK).isoformat(timespec='minutes'),28); duration=field(form,'Seconds','10',7)
    def action(fn):
        try: fn(); refresh()
        except (ValueError,sqlite3.Error) as exc: messagebox.showerror('Timing Lab',str(exc),parent=root)
    button(form,'ADD UPLOAD',lambda:action(lambda:store.add(name.get(),pub.get(),int(duration.get())))).pack(side='left',padx=6,pady=(17,0))
    def table(p,columns):
        frame=tk.Frame(p,bg=BG); frame.pack(fill='both',expand=True,pady=6)
        tree=ttk.Treeview(frame,columns=[x[0] for x in columns],show='headings',selectmode='browse'); scroll=ttk.Scrollbar(frame,orient='vertical',command=tree.yview); tree.configure(yscrollcommand=scroll.set); scroll.pack(side='right',fill='y'); tree.pack(side='left',fill='both',expand=True)
        for k,title,w in columns: tree.heading(k,text=title); tree.column(k,width=w,minwidth=45)
        return tree
    log=table(ledger,[('label','Video',200),('pub','Published UK',170),('due','24h observation due UK',180),('sec','Seconds',65),('views','24h views',90)])
    obs=tk.Frame(ledger,bg=BG); obs.pack(fill='x',pady=5)
    observed=field(obs,'Observed at (ISO + offset)',datetime.now(UK).isoformat(timespec='minutes'),28); views=field(obs,'24h views','',12)
    def selected():
        sel=log.selection()
        if not sel: raise ValueError('Select a saved upload.')
        return int(sel[0])
    button(obs,'SAVE OBSERVATION',lambda:action(lambda:store.record(selected(),observed.get(),int(views.get())))).pack(side='left',padx=5,pady=(17,0))
    def remove():
        row=selected()
        if messagebox.askyesno('Delete local entry','Remove this local entry only?',parent=root): store.delete(row)
    button(obs,'DELETE LOCAL ROW',lambda:action(remove)).pack(side='left',padx=5,pady=(17,0))
    label(ledger,'Record views as shown in Studio at 24h ± 30 minutes. Never enter a later lifetime total as a 24h result.',wraplength=700,justify='left').pack(anchor='w',pady=5)
    startbar=tk.Frame(schedule,bg=BG); startbar.pack(fill='x')
    start=field(startbar,'Start date (YYYY-MM-DD)',date.today().isoformat(),16)
    sched=table(schedule,[('date','UK date',180),('day','Day',150),('time','Planned upload time (UK)',180)])
    def fill_plan(week=False):
        start_day = date.fromisoformat(start.get())
        rows = pilot_week(start_day) if week else plan(start_day)
        sched.delete(*sched.get_children())
        for day,slot in rows: sched.insert('', 'end',values=(day.isoformat(),day.strftime('%A'),slot))
    button(startbar,'7-DAY SHORTS PILOT',lambda:action(lambda:fill_plan(True))).pack(side='left',pady=(17,0),padx=5)
    button(startbar,'30-DAY BALANCED PLAN',lambda:action(fill_plan)).pack(side='left',pady=(17,0),padx=5)
    label(schedule,'Pilot: 12:00 and 18:00 UK daily for seven days. Schedule manually in YouTube Studio; log 24h results separately.',wraplength=740,justify='left').pack(anchor='w',pady=4)
    label(report,'Exploratory comparison of your manually logged results; not a YouTube metric or a prediction.',wraplength=700,justify='left').pack(anchor='w',pady=8)
    results=table(report,[('slot','UK time',120),('n','Completed observations',160),('median','Median 24h views',160),('state','Evidence',210)])
    label(report,'No winner declared automatically. At least 8 observations per slot before a provisional comparison; content quality and distribution delays can dominate timing.',wraplength=700,justify='left').pack(anchor='w',pady=8)
    def refresh():
        log.delete(*log.get_children()); results.delete(*results.get_children())
        for i,title,published,sec,when,count in store.rows():
            dt=parse_time(published); fmt=lambda d:d.astimezone(UK).strftime('%d %b %H:%M %Z')
            log.insert('', 'end',iid=str(i),values=(title,fmt(dt),fmt(dt+timedelta(hours=24)),sec,'Pending' if count is None else count))
        for slot,n,median in store.summary():
            results.insert('', 'end',values=(slot,n,'—' if median is None else f'{median:g}','Small sample' if n<8 else 'Provisional only'))
    def closed(e):
        if e.widget is root: store.close()
    root.bind('<Destroy>',closed,add='+'); fill_plan(); refresh(); return root
