"""Full productions share the Studio task queue, but own their edits and review history."""

import os
import json
import shutil
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from queue import SimpleQueue
from threading import Event
from pathlib import Path

from PIL import Image, ImageTk
from . import production as prod, director as dr, soundtrack, timeline
from .stock_media import detail_warning
from .studio import BG, INK, PANEL, PINK, label, button, entry, STYLES


def row(parent):
    r = tk.Frame(parent, bg=BG)
    r.pack(fill="x", pady=3)
    return r


def action(parent, name, fn, primary=False):
    b = button(parent, name, fn, primary)
    b.configure(padx=7, pady=4)
    b.pack(side="left", padx=2)
    return b


def field(parent, title, value="", choices=None):
    r = row(parent)
    label(r, title).pack(side="left")
    v = tk.StringVar(parent, value)
    w = (
        ttk.Combobox(r, textvariable=v, values=choices, state="readonly", width=12)
        if choices
        else entry(r, v)
    )
    w.pack(fill="x", expand=True, padx=5, ipady=2)
    return v


def check(parent, name, value):
    v = tk.BooleanVar(parent, value)
    tk.Checkbutton(
        parent,
        text=name,
        variable=v,
        bg=BG,
        fg=INK,
        selectcolor=PANEL,
        activebackground=BG,
        activeforeground=PINK,
    ).pack(side="left")
    return v


def dialog(parent, name):
    win = tk.Toplevel(parent, bg=BG, padx=14, pady=12)
    win.title(name)
    win.transient(parent)
    win.grab_set()
    win.minsize(500, 180)
    return win


def guard(win, fn):
    try:
        fn()
    except Exception as exc:
        messagebox.showerror("Shorts Studio", str(exc), parent=win)


def scroll(parent):
    c = tk.Canvas(parent, bg=BG, highlightthickness=0, width=300)
    bar = ttk.Scrollbar(parent, command=c.yview)
    bar.pack(side="right", fill="y")
    c.pack(fill="both", expand=True)
    c.configure(yscrollcommand=bar.set)
    frame = tk.Frame(c, bg=BG)
    content = c.create_window(0, 0, window=frame, anchor="nw")
    c.bind("<Configure>", lambda e: c.itemconfigure(content, width=e.width))
    frame.bind("<Configure>", lambda e: c.configure(scrollregion=c.bbox("all")))
    return frame


class Generator:
    def __init__(self, studio, page):
        self.studio = studio
        self.home = Path(getattr(studio.library, "folder", dr.DEFAULT))
        self.stop = Event()
        left = tk.Frame(page, bg=BG, width=330)
        left.pack(side="left", fill="y", padx=(0, 12))
        left.pack_propagate(False)
        form = scroll(left)
        self.channel = field(form, "Channel", dr.CHANNELS[0], dr.CHANNELS)
        self.stats = button(form, "Channel stats", self.edit_stats)
        self.stats.pack(fill="x")
        label(form, "Keyword or instruction").pack(anchor="w")
        self.brief = tk.StringVar(page)
        entry(form, self.brief).pack(fill="x", ipady=5)
        self.style = field(
            form,
            "Style",
            STYLES[0],
            list(STYLES) + ["Surreal nonsense", "Visual irony", "Absurdity"],
        )
        self.seconds = field(form, "Seconds", 8, dr.DURATIONS)
        self.mode = field(form, "Visual", "auto", prod.MODES)
        self.flags = {}
        for pair in [
            [
                ("audio", "Audio", True),
                ("voice", "Voiceover", False),
                ("brain", "Brain", True),
            ],
            [
                ("random", "Random concept", False),
                ("brand", "Brand", True),
                ("outro", "Outro", True),
            ],
        ]:
            line = row(form)
            for k, title, val in pair:
                self.flags[k] = check(line, title, val)
        from . import media_settings

        self.flags["pixabay"] = check(
            row(form), "Use Pixabay online", bool(media_settings.key())
        )
        if os.getenv("PEXELS_API_KEY"):
            self.flags["pexels"] = check(
                row(form), "Use Pexels online", bool(media_settings.key())
            )
        button(form, "Generate Full Meme", lambda: self.generate(1), True).pack(
            fill="x", pady=4
        )
        r = row(form)
        action(r, "Generate 5 Memes", lambda: self.generate(5))
        action(r, "Cancel", self.cancel)
        action(r, "Library", self.library)
        label(form, "Preview first. Publishing is always manual.").pack(anchor="w")
        right = tk.Frame(page, bg=BG)
        right.pack(fill="both", expand=True)
        r = row(right)
        tk.Label(
            r, bg=BG, fg=PINK, font=("Segoe UI", 13, "bold"), text="PROJECTS"
        ).pack(side="left", padx=4)
        action(r, "Refresh", self.refresh)

        def changed(enabled):
            self.flags["pixabay"].set(enabled)
            if enabled and "pexels" in self.flags:
                self.flags["pexels"].set(True)

        action(
            r, "Media settings", lambda: media_settings.settings(self.studio, changed)
        )
        self.cards = scroll(right)
        self.channel.trace_add("write", lambda *_: self.refresh())
        self.refresh()

    def cancel(self):
        self.stop.set()
        self.studio.status.set("Stopping after the current local request…")

    def library(self):
        win = dialog(self.studio, "Cleared media library")
        kind = field(
            win,
            "Add as",
            "photo",
            ("photo", "video", "overlay", "music", "effect", "voice"),
        )
        name = field(win, "Description / mood")
        rights = field(win, "Source and permission")
        label(
            win, "Only register media cleared for your channel. Keep the original file."
        ).pack()

        def add():
            path = filedialog.askopenfilename(parent=win)
            if path:
                dr.register(self.home, path, kind.get(), name.get(), rights.get())
                win.destroy()

        action(row(win), "Choose file and register", lambda: guard(win, add), True)
        listing = tk.Listbox(win, bg=PANEL, fg=INK, width=70)
        listing.pack(fill="x")
        for item in dr.inventory(self.home):
            listing.insert(
                "end", item["kind"] + "  •  " + item["label"] + "  /  " + item["rights"]
            )

    def edit_stats(self):
        ch = self.channel.get()
        win = dialog(self.studio, ch + "  /  Manual statistics")
        values = {
            k: field(win, k.title(), v)
            for k, v in prod.statistics(self.home, ch).items()
        }

        def save():
            data = {k: int(v.get()) for k, v in values.items()}
            if min(data.values()) < 0:
                raise ValueError("Use non-negative counts.")
            dr.save(dr.root(self.home, ch) / "stats.json", data)
            win.destroy()
            self.refresh()

        action(row(win), "Save counts", lambda: guard(win, save), True)

    def provider_flags(self):
        return {
            k: self.flags[k].get() if k in self.flags else False
            for k in ("pixabay", "pexels")
        }

    def generate(self, n, opts=None):
        if "production" in self.studio.tasks:
            return self.studio.status.set("Finish or cancel the current job first.")
        if opts is None:
            flags = {k: v.get() for k, v in self.flags.items()}
            brief = "" if flags["random"] else self.brief.get().strip()
            if not brief and not flags["random"]:
                return self.studio.status.set(
                    "Enter a keyword or choose Random concept."
                )
            opts = prod.options(
                self.channel.get(),
                brief,
                int(self.seconds.get()),
                self.mode.get(),
                style=self.style.get(),
                **flags,
            )
        opts = dict(opts, **self.provider_flags())
        self.stop = Event()
        q = SimpleQueue()

        def progress():
            if "production" not in self.studio.tasks:
                return
            while not q.empty():
                index, state = q.get()
                self.studio.status.set(f"{opts['channel']}    {index} / {n}    {state}")
                if state in ("Ready", "Failed", "Missing visual"):
                    self.refresh()
            if "production" in self.studio.tasks:
                self.studio.after(300, progress)

        def done(results):
            self.refresh()
            ready = [f for f, state in results if state == "Ready"]
            self.studio.status.set(
                f"{opts['channel']}    {len(ready)} of {n} ready    •    "
                + ("Stopped" if self.stop.is_set() else "Review before exporting")
            )
            if ready and not self.stop.is_set():
                self.play(ready[0])

        self.studio.run_task(
            lambda: prod.batch(
                self.home, opts, n, self.stop, lambda i, s, f: q.put((i, s))
            ),
            done,
            "Starting local Qwen…",
            "production",
        )
        self.studio.after(300, progress)

    def play(self, f):
        guard(self.studio, lambda: os.startfile(str(f / "preview.mp4")))

    def refresh(self):
        for w in self.cards.winfo_children():
            w.destroy()
        channel = self.channel.get()
        stats = prod.statistics(self.home, channel)
        self.stats.configure(
            text=f"{stats['subscribers']:,} / 1,000 subscribers   •   Update stats"
        )
        paths = sorted(
            (f for f in dr.root(self.home, channel).glob("*") if f.is_dir()),
            key=lambda f: f.stat().st_mtime,
            reverse=True,
        )
        for f in paths:
            try:
                if (f / "project.json").exists():
                    self.card(f, prod.load(f))
                elif (f / "failure.json").exists():
                    self.card(f, json.loads(dr.read(f / "failure.json")))
            except (ValueError, KeyError, OSError):
                label(self.cards, "Cannot open " + f.name).pack()
        if not self.cards.winfo_children():
            label(self.cards, "No drafts yet. Try cat, coffee, rocket or bear.").pack(
                pady=40
            )
        self.cards.master.yview_moveto(0)

    def card(self, f, p):
        o = p["options"]
        ready = p["status"] == "Ready"
        review = prod.review(f, p)
        box = row(self.cards)
        box.configure(highlightthickness=1, highlightbackground=PANEL, pady=5)
        if ready:
            with Image.open(f / "thumb.jpg") as im:
                photo = ImageTk.PhotoImage(im.resize((81, 144)))
            thumb = tk.Label(box, image=photo, bg=BG, cursor="hand2")
            thumb.image = photo
            thumb.pack(side="left", padx=5)
            thumb.bind("<Button-1>", lambda _: self.play(f))
        text = tk.Frame(box, bg=BG)
        text.pack(fill="both", expand=True)
        title = p.get("direction", {}).get("title", o["brief"])
        tk.Label(
            text,
            text=title,
            fg=INK,
            bg=BG,
            font=("Segoe UI", 11, "bold"),
            wraplength=315,
            justify="left",
        ).pack(anchor="w")
        score = review.get("scores", {}).get("Comedy", "–")
        label(text, f"{o['channel']}   •   {o['seconds']}s   •   {p['status']}").pack(
            anchor="w"
        )
        label(text, f"Comedy {score}/5    {review.get('decision','Unreviewed')}").pack(
            anchor="w"
        )
        for scene in p.get("scenes", []):
            shot = scene["asset"]
            if shot.get("provider"):
                credit = label(
                    text,
                    shot["provider"]
                    + " • "
                    + shot["creator"]
                    + " • "
                    + shot["label"][:32],
                )
                credit.configure(wraplength=315, justify="left")
                credit.pack(anchor="w")
        detail = detail_warning(p)
        for msg in (
            ([detail] if detail else [])
            + p.get("warnings", [])
            + ([p["error"]] if p.get("error") else [])
        ):
            tk.Label(
                text, text=msg, fg="#ffbd80", bg=BG, wraplength=300, justify="left"
            ).pack(anchor="w")
        r = row(text)
        if ready:
            action(r, "Play", lambda: self.play(f), True)
        if "direction" in p:
            action(r, "Edit", lambda: self.edit(f))
        if ready:
            action(r, "Export MP4", lambda: guard(self.studio, lambda: self.export(f)))
            action(r, "Rate", lambda: self.rate(f))
        r = row(text)
        action(r, "Regenerate all", lambda: self.generate(1, o))
        action(r, "Files", lambda: os.startfile(str(f)))

    def export(self, f):
        file = filedialog.asksaveasfilename(
            parent=self.studio, defaultextension=".mp4", filetypes=[("MP4", "*.mp4")]
        )
        if not file:
            return
        target = Path(file)
        notes = target.with_suffix(".youtube.txt")
        if notes.exists() and not messagebox.askyesno(
            "Export", "Replace existing YouTube notes?", parent=self.studio
        ):
            return
        shutil.copyfile(f / "preview.mp4", target)
        shutil.copyfile(f / "YouTube.txt", notes)
        self.studio.status.set("Saved MP4 and YouTube notes to " + str(target.parent))

    def rate(self, f):
        p = prod.load(f)
        win = dialog(self.studio, "Human review  /  " + p["options"]["channel"])
        last = prod.review(f, p)
        scores = {
            k: field(win, k, last.get("scores", {}).get(k, ""), ["", 1, 2, 3, 4, 5])
            for k in prod.RATINGS
        }
        note = field(win, "Written feedback", last.get("note", ""))
        fun = (
            check(
                row(win),
                "Terrible but entertaining",
                last.get("entertaining_failure", False),
            )
            if p["options"]["channel"] == dr.CHANNELS[1]
            else None
        )

        def save(decision):
            prod.rate(
                f,
                p,
                {k: int(v.get()) for k, v in scores.items() if v.get()},
                decision,
                note.get(),
                bool(fun and fun.get()),
            )
            win.destroy()
            self.refresh()

        r = row(win)
        for decision in prod.DECISIONS:
            action(
                r,
                decision,
                lambda x=decision: guard(win, lambda: save(x)),
                decision == "Approve",
            )

    def edit(self, f):
        if "production" in self.studio.tasks:
            return self.studio.status.set("Finish the current job before editing.")
        Editor(self, f)


class Editor:
    def __init__(self, g, f):
        self.g = g
        self.folder = f
        self.p = p = prod.load(f)
        self.win = win = dialog(
            g.studio, p["options"]["channel"] + "   /   Edit project"
        )
        win.geometry("760x550")
        self.tabs = ttk.Notebook(win)
        self.tabs.pack(fill="both", expand=True)
        self.changes = []
        d = p["direction"]
        o = p["options"]
        page = self.page("Captions")
        self.bind(page, d, "setup")
        self.bind(page, d, "punchline")
        self.seconds = field(page, "Seconds", o["seconds"], dr.DURATIONS)
        self.reveal = field(page, "Reveal at (s)", d["reveal"])
        self.bind(page, d, "top", float, title="Setup height (15–25%)")
        self.bind(page, d, "bottom", float, title="Punchline height (68–76%)")
        r = row(page)
        for k in ("brand", "outro", "audio", "voice"):
            self.changes.append(
                (o, k, check(r, "Voiceover" if k == "voice" else k.title(), o[k]), bool)
            )
        self.bind(page, d, "voice", title="Local speech")
        label(page, "Changing the speech line rebuilds voiceover if enabled.").pack(
            anchor="w"
        )
        for value in [d["mechanism"], d["interpretation"]]:
            label(page, value).pack(anchor="w")
        self.items = dr.inventory(g.home)
        self.scenes = self.page("Scenes")
        label(self.scenes, "Requested shot  •  " + d["scene"]).pack(anchor="w")
        self.scene_rows = []
        for scene in p["scenes"]:
            self.scene(scene)
        self.add = button(self.scenes, "+ Add scene", self.add_scene)
        self.add.pack(anchor="w")
        self.overlay = self.pick(
            self.scenes, ("overlay",), p.get("overlay"), "Reveal overlay"
        )
        for k in ("music", "effect", "voice"):
            self.track(k, self.page(k.title()))
        page = self.page("YouTube")
        for k in dr.YT:
            self.bind(page, d, k)
        self.bind(page, p, "disclosure")
        guidance = label(page, prod.DISCLOSURE)
        guidance.configure(wraplength=620, justify="left")
        guidance.pack(anchor="w")
        r = row(win)
        action(r, "Save & preview", lambda: guard(win, self.save), True)
        label(r, "Regenerate only").pack(side="left", padx=8)
        for k in ("caption", "visual", "audio"):
            action(r, k.title(), lambda part=k: guard(win, lambda: self.save(part)))

    def page(self, title):
        box = tk.Frame(self.tabs, bg=BG, padx=6, pady=6)
        self.tabs.add(box, text=title)
        return scroll(box)

    def bind(self, page, data, k, cast=str, choices=None, title=None):
        self.changes.append(
            (
                data,
                k,
                field(page, title or k.replace("_", " ").title(), data[k], choices),
                cast,
            )
        )

    def pick(self, page, kinds, current, title):
        choices = {"Remove": None}
        if current:
            choices["Current • " + current["label"]] = current
        for i, a in enumerate(self.items):
            if a["kind"] in kinds:
                choices[f"{i+1} • {a['label']}"] = a
        choice = field(page, title, list(choices)[bool(current)], list(choices))

        def resolve():
            item = choices[choice.get()]
            if item and item is not current:
                return prod.import_asset(self.folder, item)
            return item

        return resolve

    def add_scene(self):
        self.add.pack_forget()
        self.scene(
            dict(
                start=float(self.reveal.get()) if self.scene_rows else 0,
                trim=0,
                freeze=1,
                motion="still",
                transition="cut",
            )
        )
        self.add.pack(anchor="w")

    def scene(self, s):
        page = self.scenes
        self.scene_rows.append(
            (s, self.pick(page, ("photo", "video"), s.get("asset"), "Visual"))
        )
        for k in ("start", "trim", "freeze"):
            self.bind(page, s, k, float, title=k.title() + " (s)")
        self.bind(page, s, "motion", choices=dr.MOTION)
        self.bind(page, s, "transition", choices=["cut", "fade"])

    def track(self, k, page):
        t = self.p["tracks"].get(k)
        if not t:
            label(
                page,
                "No track. Enable audio and voice as needed, then regenerate audio.",
            ).pack()
            return
        resolve = self.pick(page, (k,), t["asset"], "Source")

        def preview():
            item = resolve()
            if item:
                file = timeline.local(self.folder, item["path"])
                if file.suffix.lower() not in (
                    ".wav",
                    ".mp3",
                    ".m4a",
                    ".ogg",
                    ".aac",
                    ".flac",
                ):
                    raise ValueError("Choose a playable audio file")
                os.startfile(str(file))

        action(row(page), "Listen to source", lambda: guard(self.win, preview))
        self.changes.append((t, "mute", check(row(page), "Mute", t["mute"]), bool))
        for name in ("gain", "start", "trim", "length", "fade_in", "fade_out"):
            self.bind(
                page,
                t,
                name,
                float,
                title=(
                    "Gain (0–3)"
                    if name == "gain"
                    else name.replace("_", " ").title() + " (s)"
                ),
            )
        self.changes.append((t, "asset", None, lambda _: resolve()))

    def save(self, part=None):
        p = self.p
        o = p["options"]
        d = p["direction"]
        old = (d["voice"], o["voice"], o["audio"])
        updates = [
            (data, k, cast(var.get() if var else None))
            for data, k, var, cast in self.changes
        ]
        seconds = int(self.seconds.get())
        raw = float(self.reveal.get())
        if raw == d["reveal"] and seconds != o["seconds"]:
            raw = round(raw * seconds / o["seconds"], 2)
        reveal = timeline.bounded(raw, 0.5, seconds - 0.5)
        for data, k, val in updates:
            data[k] = val
        p["overlay"] = self.overlay()
        p["scenes"] = []
        for scene, resolve in self.scene_rows:
            asset = resolve()
            if asset:
                p["scenes"].append(dict(scene, asset=asset))
        p["tracks"] = {k: t for k, t in p["tracks"].items() if t["asset"]}
        prod.sync_timing(p, seconds, reveal)
        if p["scenes"]:
            p["warnings"] = [
                w for w in p["warnings"] if not w.startswith("Missing required")
            ]
        g = self.g
        if part == "visual":
            o.update(g.provider_flags())
        g.stop = Event()
        self.win.destroy()

        def work():
            try:
                if o["audio"] and part != "audio" and not old[2] and not p["tracks"]:
                    soundtrack.build(self.folder, p, g.home)
                elif old[:2] != (d["voice"], o["voice"]) and part != "audio":
                    soundtrack.build(self.folder, p, g.home, "voice")
                if part:
                    prod.partial(self.folder, p, g.home, part)
                if g.stop.is_set():
                    raise InterruptedError("Cancelled")
                prod.finish(self.folder, p, g.stop)
            except Exception as exc:
                return str(exc)
            return p["status"]

        def done(msg):
            g.refresh()
            g.studio.status.set(msg)
            if msg == "Ready":
                g.play(self.folder)

        g.studio.run_task(
            work, done, "Saving project and rebuilding preview…", "production"
        )
