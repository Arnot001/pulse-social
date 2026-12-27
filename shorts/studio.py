import os
import tkinter as tk
from pathlib import Path
from queue import Queue, Empty
from threading import Thread
from tkinter import filedialog, messagebox, ttk

from PIL import ImageTk

from .brain import Library, STYLES, analyse, jokes
from .render import Project, export, frames

BG, PANEL, INK, PINK = "#070910", "#151f30", "#f8f9fc", "#ff0a8a"


def button(parent, text, action, primary=False):
    return tk.Button(parent, text=text, command=action, bg=PINK if primary else PANEL,
                     fg=INK, activebackground="#ff48ad", activeforeground=INK,
                     relief="flat", font=("Segoe UI", 10, "bold"), padx=10, pady=6)


def label(parent, text):
    return tk.Label(parent, text=text, bg=BG, fg="#b6c3da", font=("Segoe UI", 10))


def entry(parent, variable):
    return tk.Entry(parent, textvariable=variable, bg=PANEL, fg=INK,
                    insertbackground=INK, relief="flat", font=("Segoe UI", 11))


class Studio(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self.title("Pulse Social   /   Shorts Studio")
        self.geometry("980x660")
        self.minsize(830, 590)
        self.path = self.video = None
        self.fields = {k: tk.StringVar(self, value=v) for k, v in vars(Project()).items()}
        self.status = tk.StringVar(self, value="Choose a rights-cleared photo or open a saved project.")
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", padx=18, pady=12)
        tk.Label(bar, text="SHORTS  /  STUDIO", bg=BG, fg="#ff48ad",
                 font=("Segoe UI", 15, "bold")).pack(side="left")
        for text, action in [("Open", self.load), ("Save as", lambda: self.save(True)),
                             ("Save", self.save), ("Play last MP4", self.play), ("Export MP4", self.render)]:
            button(bar, text, action, text=="Export MP4").pack(side="left", padx=4)
        tk.Label(self, textvariable=self.status, anchor="w", bg=PANEL, fg=INK,
                 padx=15, pady=8).pack(side="bottom", fill="x")
        preview = tk.Frame(self, bg=BG)
        preview.pack(side="right", padx=16)
        self.screen = tk.Label(preview, text="9 : 16     /     1080 × 1920", bg=BG, fg=INK)
        self.screen.pack()
        controls = tk.Frame(preview, bg=BG)
        controls.pack(pady=5)
        for index, name in enumerate(("Setup", "Punchline")):
            button(controls, name, lambda i=index: self.preview(i)).pack(side="left", padx=4)
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=16, pady=8)
        self.editor = self.page("  Edit Short  ")
        self.row(self.editor, "photo", "Photo", "*.jpg *.jpeg *.png *.webp")
        for key, title in [("setup", "Setup"), ("punchline", "Punchline"), ("seconds", "Length (s)"),
                           ("reveal", "Reveal at (s)"), ("top", "Setup Y %"), ("bottom", "Punch Y %")]:
            self.row(self.editor, key, title)
        self.row(self.editor, "cutout", "Cutout", "*.png")
        self.row(self.editor, "audio", "Audio", "*.mp3 *.wav *.m4a *.aac")
        self.row(self.editor, "credit", "Rights / credit")
        label(self.editor, "Setup 15–38%    •    Punchline 60–75%    •    Length 2–60 s").pack()
        label(self.editor, "Check rights for every asset before export. Review and upload manually.").pack()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.busy = False
        self.writing_tools()

    def page(self, name):
        frame = tk.Frame(self.tabs, bg=BG, padx=12, pady=10)
        self.tabs.add(frame, text=name)
        return frame

    def row(self, parent, key, title, pattern=None):
        line = tk.Frame(parent, bg=BG)
        line.pack(fill="x", pady=3)
        var = self.fields[key]
        if pattern:
            def choose():
                path = filedialog.askopenfilename(parent=self, filetypes=[(title, pattern)])
                if path:
                    var.set(path)
            button(line, title, choose).pack(side="left")
            button(line, "×", lambda: var.set("")).pack(side="right")
        else:
            label(line, title).pack(side="left")
        entry(line, var).pack(fill="x", expand=True, padx=8, ipady=5)

    def project(self):
        data = {key: var.get() for key, var in self.fields.items()}
        for key in ("seconds", "top", "bottom"):
            data[key] = int(data[key])
        data["reveal"] = float(data["reveal"])
        return Project(**data)

    def preview(self, index=1):
        try:
            frame = frames(self.project())[index]
            self.screen.image = ImageTk.PhotoImage(frame.resize((234, 416)), master=self)
            self.screen.configure(image=self.screen.image)
            self.status.set("Setup preview" if not index else "After reveal • refresh with either preview button")
        except Exception as exc:
            self.status.set(str(exc))

    def save(self, new=False):
        try:
            path = None if new else self.path
            path = path or filedialog.asksaveasfilename(parent=self, defaultextension=".json",
                                                       filetypes=[("Shorts project", "*.json")])
            if path:
                self.project().save(path)
                self.path = path
                self.status.set(f"Saved {path}")
                return True
        except Exception as exc:
            self.status.set(str(exc))

    def load(self):
        path = filedialog.askopenfilename(parent=self, filetypes=[("Shorts project", "*.json")])
        if path:
            try:
                project = Project.load(path)
                for key, value in vars(project).items():
                    self.fields[key].set(value)
                self.path = path
                self.preview()
            except Exception as exc:
                self.status.set(str(exc))

    def run_task(self, work, done, message):
        if self.busy:
            return self.status.set("Wait for the current task to finish.")
        self.busy = True
        self.status.set(message)
        results = Queue()

        def worker():
            try:
                results.put(work())
            except Exception as exc:
                results.put(exc)

        def poll():
            try:
                result = results.get_nowait()
            except Empty:
                return self.after(120, poll)
            self.busy = False
            if isinstance(result, Exception):
                self.status.set(str(result))
            else:
                done(result)

        Thread(target=worker, daemon=True).start()
        self.after(120, poll)

    def render(self):
        if self.busy or not self.save():
            return
        project = Project.load(self.path)
        target = filedialog.asksaveasfilename(parent=self, defaultextension=".mp4",
                                              filetypes=[("Video", "*.mp4")])
        if target:
            def complete(path):
                self.video = path
                self.status.set(f"Ready for manual review • {path}")
            self.run_task(lambda: export(project, target), complete, "Rendering 1080 × 1920…")

    def play(self):
        if self.video:
            try:
                os.startfile(self.video)
            except OSError as exc:
                self.status.set(str(exc))
        else:
            self.status.set("Export a video first.")

    def close(self):
        if self.busy:
            return self.status.set("Wait for the current task to finish.")
        if messagebox.askyesno("Close Studio", "Close without saving further changes?", parent=self):
            self.destroy()

    def writing_tools(self):
        self.library = None
        self.choices = []
        page = self.page("  Joke writer  ")
        self.row(page, "topic", "Keyword")
        ttk.Combobox(page, textvariable=self.fields["style"], values=STYLES,
                     state="readonly").pack(fill="x", pady=6)
        button(page, "Generate / regenerate three", self.generate, True).pack(anchor="w")
        self.options = tk.Frame(page, bg=BG)
        self.options.pack(fill="both", expand=True)
        label(page, "Select a draft to edit both lines in Edit Short. Check originality before use.").pack()

        page = self.page("  Comedy Brain  ")
        self.saved = ttk.Combobox(page, state="readonly")
        self.saved.pack(fill="x")
        self.saved.bind("<<ComboboxSelected>>", self.select_study)
        self.notes = []
        for title in ("Describe a meme", "Humour classification", "Reusable structure", "Why it works"):
            label(page, title).pack(anchor="w")
            area = tk.Text(page, height=3, wrap="word", bg=PANEL, fg=INK, insertbackground=INK,
                           font=("Segoe UI", 10), width=30, relief="flat")
            area.pack(fill="both", expand=True)
            self.notes.append(area)
        line = tk.Frame(page, bg=BG)
        line.pack(fill="x", pady=5)
        button(line, "Analyse locally", self.study).pack(side="left")
        label(line, "Rating").pack(side="left", padx=5)
        self.rating = tk.StringVar(self, "3")
        ttk.Combobox(line, textvariable=self.rating, values=(1,2,3,4,5), width=3,
                     state="readonly").pack(side="left")
        button(line, "Save study", self.save_study, True).pack(side="right")
        label(page, "4–5 stars feeds the structure into new drafts. Same description updates the study.").pack()
        try:
            self.library = Library()
            self.refresh()
        except Exception as exc:
            self.status.set(f"Library unavailable • {exc}")

    def refresh(self):
        self.records = self.library.studies()
        self.saved.configure(values=[f"{r[4]}/5   {r[0][:65]}" for r in self.records])
        self.saved.set("Choose a saved study")

    def fill_notes(self, areas, values):
        for area, value in zip(areas, values):
            area.delete("1.0", "end")
            area.insert("1.0", value)

    def select_study(self, event):
        record = self.records[self.saved.current()]
        self.fill_notes(self.notes, record)
        self.rating.set(record[-1])

    def save_study(self):
        try:
            self.library.save(*(area.get("1.0", "end-1c") for area in self.notes), self.rating.get())
            self.refresh()
            self.status.set("Study saved locally.")
        except Exception as exc:
            self.status.set(str(exc))

    def study(self):
        description = self.notes[0].get("1.0", "end-1c")
        def ready(result):
            if description != self.notes[0].get("1.0", "end-1c"):
                return self.status.set("Description changed. Analyse again.")
            self.fill_notes(self.notes[1:], result)
            self.status.set("Review the analysis and rate it before saving.")
        self.run_task(lambda: analyse(description), ready, "Analysing with local Ollama…")

    def generate(self):
        topic, style, seconds = (self.fields[k].get() for k in ("topic", "style", "seconds"))
        previous = [line for _, line in self.choices]
        def work():
            patterns = self.library.patterns() if self.library else []
            return jokes(topic, style, seconds, patterns, previous)
        def ready(result):
            self.choices = result
            for widget in self.options.winfo_children():
                widget.destroy()
            for pair in result:
                choice = button(self.options, "\n".join(pair), lambda p=pair: self.use(p))
                choice.configure(wraplength=390, anchor="w", justify="left")
                choice.pack(fill="x", pady=4)
            self.status.set("Choose one draft to edit.")
        self.run_task(work, ready, "Writing with local Ollama…")

    def use(self, pair):
        self.fields["setup"].set(pair[0])
        self.fields["punchline"].set(pair[1])
        self.tabs.select(self.editor)
        self.preview()
