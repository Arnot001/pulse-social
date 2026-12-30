import os
import json
from .brain import CONCEPT_FIELDS, concept, study_lesson
from pathlib import Path
import tkinter as tk
import webbrowser
from urllib.parse import quote
from .assets import catalog, metadata, remember
from queue import Queue, Empty
from threading import Thread
from tkinter import filedialog, messagebox, ttk

from PIL import ImageTk

from .brain import FEEDBACK, Library, STYLES, inspect_meme, thumbnail, jokes
from .render import Project, export, frames

BG, PANEL, INK, PINK = "#070910", "#151f30", "#f8f9fc", "#ff0a8a"


def button(parent, text, action, primary=False):
    return tk.Button(
        parent,
        text=text,
        command=action,
        bg=PINK if primary else PANEL,
        fg=INK,
        activebackground="#ff48ad",
        activeforeground=INK,
        relief="flat",
        font=("Segoe UI", 10, "bold"),
        padx=10,
        pady=6,
    )


def label(parent, text):
    return tk.Label(parent, text=text, bg=BG, fg="#b6c3da", font=("Segoe UI", 10))


def entry(parent, variable):
    return tk.Entry(
        parent,
        textvariable=variable,
        bg=PANEL,
        fg=INK,
        insertbackground=INK,
        relief="flat",
        font=("Segoe UI", 11),
    )


class Studio(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self.title("Pulse Social   /   Shorts Studio")
        self.geometry(f"980x{min(660, max(590, self.winfo_screenheight()-110))}")
        self.minsize(830, 590)
        self.path = self.video = None
        self.fields = {
            k: tk.StringVar(self, value=v) for k, v in vars(Project()).items()
        }
        self.status = tk.StringVar(
            self, value="Choose a rights-cleared photo or open a saved project."
        )
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill="x", padx=18, pady=12)
        tk.Label(
            bar,
            text="SHORTS  /  STUDIO",
            bg=BG,
            fg="#ff48ad",
            font=("Segoe UI", 15, "bold"),
        ).pack(side="left")
        for text, action in [
            ("Open", self.load),
            ("Save as", lambda: self.save(True)),
            ("Save", self.save),
            ("Play last MP4", self.play),
            ("Export MP4", self.render),
        ]:
            button(bar, text, action, text == "Export MP4").pack(side="left", padx=4)
        tk.Label(
            self,
            textvariable=self.status,
            anchor="w",
            bg=PANEL,
            fg=INK,
            padx=15,
            pady=8,
        ).pack(side="bottom", fill="x")
        self.preview_box = preview = tk.Frame(self, bg=BG)
        preview.pack(side="right", padx=16)
        self.screen = tk.Label(
            preview, text="9 : 16     /     1080 × 1920", bg=BG, fg=INK
        )
        self.screen.pack()
        controls = tk.Frame(preview, bg=BG)
        controls.pack(pady=5)
        for index, name in enumerate(("Setup", "Punchline")):
            button(controls, name, lambda i=index: self.preview(i)).pack(
                side="left", padx=4
            )
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=16, pady=8)
        self.editor = self.page("  Edit Short  ")
        self.row(self.editor, "photo", "Photo", "*.jpg *.jpeg *.png *.webp")
        for key, title in [
            ("setup", "Setup"),
            ("punchline", "Punchline (optional)"),
            ("seconds", "Length (s)"),
            ("reveal", "Reveal at (s)"),
            ("top", "Setup Y %"),
            ("bottom", "Punch Y %"),
        ]:
            self.row(self.editor, key, title)
        self.row(self.editor, "cutout", "Cutout", "*.png")
        self.row(self.editor, "audio", "Audio", "*.mp3 *.wav *.m4a *.aac")
        self.row(self.editor, "credit", "Rights / credit")
        label(
            self.editor,
            "Setup 15–38%    •    Punchline 60–75%    •    Length 2–60 s",
        ).pack()
        label(
            self.editor,
            "Check rights for every asset before export. Review and upload manually.",
        ).pack()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.tasks = set()
        self.preview_timer = None
        for key in (
            "photo",
            "setup",
            "punchline",
            "top",
            "bottom",
            "cutout",
            "seconds",
            "reveal",
        ):
            self.fields[key].trace_add("write", self.schedule_preview)
        self.writing_tools()
        self.media_tools()
        from .full_ui import Generator

        self.manual_bar = bar
        self.full_page = self.page("  Full Meme Generator  ")
        self.generator = Generator(self, self.full_page)
        self.tabs.insert(0, self.full_page)
        self.tabs.select(self.full_page)

    def page(self, name):
        frame = tk.Frame(self.tabs, bg=BG, padx=12, pady=10)
        self.tabs.add(frame, text=name)
        return frame

    def row(self, parent, key, title, pattern=None):
        line = tk.Frame(parent, bg=BG)
        line.pack(fill="x", pady=1)
        var = self.fields[key]
        if pattern:

            def choose():
                path = filedialog.askopenfilename(
                    parent=self, filetypes=[(title, pattern)]
                )
                if path:
                    var.set(path)

            button(line, title, choose).pack(side="left")
            button(line, "×", lambda: var.set("")).pack(side="right")
        else:
            label(line, title).pack(side="left")
        entry(line, var).pack(fill="x", expand=True, padx=8, ipady=3)

    def project(self):
        data = {key: var.get() for key, var in self.fields.items()}
        for key in ("seconds", "top", "bottom"):
            data[key] = int(data[key])
        data["reveal"] = float(data["reveal"])
        data["metadata"] = self.copy_area.get("1.0", "end-1c")
        return Project(**data)

    def schedule_preview(self, *args):
        if self.preview_timer:
            self.after_cancel(self.preview_timer)
        self.preview_timer = None
        if all(self.fields[k].get() for k in ("photo", "setup")):
            self.preview_timer = self.after(400, self.preview)
        else:
            self.screen.configure(image="")
            self.screen.image = None

    def preview(self, index=1):
        if self.preview_timer:
            self.after_cancel(self.preview_timer)
            self.preview_timer = None
        try:
            frame = frames(self.project())[index]
            self.screen.image = ImageTk.PhotoImage(
                frame.resize((234, 416)), master=self
            )
            self.screen.configure(image=self.screen.image)
            if not self.tasks:
                self.status.set(
                    "Setup preview" if not index else "After reveal • 1080 × 1920"
                )
        except Exception as exc:
            self.status.set(str(exc))

    def save(self, new=False):
        try:
            path = None if new else self.path
            path = path or filedialog.asksaveasfilename(
                parent=self,
                defaultextension=".json",
                filetypes=[("Shorts project", "*.json")],
            )
            if path:
                self.project().save(path)
                self.path = path
                self.status.set(f"Saved {path}")
                return True
        except Exception as exc:
            self.status.set(str(exc))

    def load(self):
        path = filedialog.askopenfilename(
            parent=self, filetypes=[("Shorts project", "*.json")]
        )
        if path:
            try:
                project = Project.load(path)
                for key, value in vars(project).items():
                    self.fields[key].set(value)
                self.path = path
                self.fill_notes([self.copy_area], [project.metadata])
                self.preview()
            except Exception as exc:
                self.status.set(str(exc))

    def run_task(self, work, done, message, kind="ai"):
        if kind in self.tasks:
            return self.status.set("Wait for the current task to finish.")
        self.tasks.add(kind)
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
            self.tasks.discard(kind)
            if isinstance(result, Exception):
                self.status.set(str(result))
            else:
                done(result)

        Thread(target=worker, daemon=True).start()
        self.after(120, poll)

    def render(self):
        if "export" in self.tasks or not self.save():
            return
        project = Project.load(self.path)
        target = filedialog.asksaveasfilename(
            parent=self, defaultextension=".mp4", filetypes=[("Video", "*.mp4")]
        )
        if target:

            def complete(path):
                self.video = path
                self.status.set(f"Ready for manual review • {path}")

            self.run_task(
                lambda: export(project, target),
                complete,
                "Rendering 1080 × 1920…",
                "export",
            )

    def play(self):
        if self.video:
            try:
                os.startfile(self.video)
            except OSError as exc:
                self.status.set(str(exc))
        else:
            self.status.set("Export a video first.")

    def close(self):
        if "export" in self.tasks or "production" in self.tasks:
            return self.status.set("Wait for the current task to finish.")
        if messagebox.askyesno(
            "Close Studio", "Close without saving further changes?", parent=self
        ):
            self.destroy()

    def writing_tools(self):
        self.library = None
        self.choices = []
        self.lab_page = page = self.page("  Joke Lab  ")
        self.row(page, "topic", "Keyword")
        ttk.Combobox(
            page, textvariable=self.fields["style"], values=STYLES, state="readonly"
        ).pack(fill="x", pady=6)
        tools = tk.Frame(page, bg=BG)
        tools.pack(fill="x")
        button(tools, "Generate / regenerate", self.generate, True).pack(side="left")
        self.use_brain = tk.BooleanVar(self, True)
        tk.Checkbutton(
            tools,
            text="Brain",
            variable=self.use_brain,
            bg=BG,
            fg=INK,
            selectcolor=PANEL,
        ).pack(side="left")
        self.quality_writer = tk.BooleanVar(self, False)
        tk.Checkbutton(
            tools,
            text="Quality trial",
            variable=self.quality_writer,
            bg=BG,
            fg=INK,
            selectcolor=PANEL,
        ).pack(side="left")
        button(tools, "Blind test", self.blind).pack(side="right")
        reference_line = tk.Frame(page, bg=BG)
        reference_line.pack(fill="x", pady=3)
        self.reference_assist = tk.BooleanVar(self, False)
        tk.Checkbutton(reference_line, text="Reference assist", variable=self.reference_assist,
                       bg=BG, fg=INK, selectcolor=PANEL).pack(side="left")
        button(reference_line, "Meme concept", self.concept_editor, True).pack(side="right")
        caption_tools = tk.Frame(page,bg=BG)
        caption_tools.pack(fill="x",pady=2)
        button(caption_tools,"5 visual captions",lambda:self.generate(single=True),True).pack(side="left")
        button(caption_tools,"Lesson 002",self.show_caption_lesson).pack(side="left",padx=4)
        button(caption_tools, "Visual only · 003",
               lambda: self.generate(independent=True), True).pack(side="left")
        self.association_notes = button(caption_tools, "Ideas", self.show_associations)
        self.association_notes.configure(state="disabled")
        self.association_notes.pack(side="left", padx=4)
        self.media_description = tk.StringVar(self)
        label(reference_line, "Media cues / dialogue").pack(side="left", padx=4)
        entry(reference_line, self.media_description).pack(side="left", fill="x", expand=True, ipady=3)
        scroll = ttk.Scrollbar(page, orient="vertical")
        canvas = tk.Canvas(
            page, bg=BG, highlightthickness=0, yscrollcommand=scroll.set, height=160
        )
        scroll.configure(command=canvas.yview)
        scroll.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True)
        self.options = tk.Frame(canvas, bg=BG)
        container = canvas.create_window(0, 0, window=self.options, anchor="nw")
        canvas.bind(
            "<Configure>", lambda e: canvas.itemconfigure(container, width=e.width)
        )
        self.options.bind(
            "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        label(
            page,
            "Select a draft to edit both lines in Edit Short. Check originality before use.",
        ).pack()

        page = self.page("  Comedy Brain  ")
        self.brain_page = page
        self.reference = tk.Frame(self, bg=BG, width=246)
        self.reference.pack_propagate(False)
        label(self.reference, "STUDY ONLY").pack(pady=8)
        self.picture = tk.Label(
            self.reference, bg=BG, fg=INK, text="Import a meme or describe it."
        )
        self.picture.pack(expand=True)
        label(self.reference, "No vision? Describe it and use text.").pack(pady=8)
        self.tabs.bind("<<NotebookTabChanged>>", self.switch_view)
        self.current = {}
        bar = tk.Frame(page, bg=BG)
        bar.pack(fill="x")
        button(bar, "Import image", self.import_reference, True).pack(side="left")
        button(bar, "New", lambda: self.open_record({})).pack(side="left")
        button(bar, "Folder", self.import_folder).pack(side="left")
        self.query = tk.StringVar(self)
        entry(bar, self.query).pack(side="right", fill="x", expand=True, ipady=4)
        label(bar, "Search").pack(side="left")
        self.query.trace_add(
            "write", lambda *args: self.refresh() if self.library else None
        )
        self.saved = ttk.Combobox(page, state="readonly")
        self.saved.pack(fill="x", pady=3)
        actions = tk.Frame(page, bg=BG)
        actions.pack(fill="x")
        button(actions, "Established references (study only)", self.show_educational_references).pack(side="left")
        button(actions, "Study lesson", self.analyse_lesson).pack(side="right")
        button(actions, "School 002", self.school_review, True).pack(side="left", padx=4)
        self.saved.bind(
            "<<ComboboxSelected>>",
            lambda e: self.open_record(self.records[self.saved.current()]),
        )
        line = tk.Frame(page, bg=BG)
        line.pack(side="bottom", fill="x", pady=4)
        button(line, "Analyse image", self.study).pack(side="left")
        button(line, "Use text", lambda: self.study(True)).pack(side="left")
        label(line, "Stars").pack(side="left")
        self.rating = tk.StringVar(self, "3")
        ttk.Combobox(
            line,
            textvariable=self.rating,
            values=(1, 2, 3, 4, 5),
            width=3,
            state="readonly",
        ).pack(side="left")
        button(line, "Save study", self.save_study, True).pack(side="right")
        self.notes = {}
        self.sections = ttk.Notebook(page)
        self.sections.pack(fill="both", expand=True, pady=4)
        groups = {
            "Meme": {
                "description": "Scene / manual description",
                "caption": "Caption • correct any reading errors",
            },
            "Analysis": {
                "classification": "Genre",
                "structure": "Comedic mechanism",
                "visual": "Visual contribution",
                "explanation": "Why it works",
            },
        }
        groups.update(
            {
                "Beats": {
                    "setup": "Setup",
                    "expectation": "Expectation",
                    "reversal": "Punchline / reversal",
                },
                "Context": {
                    "audience": "Audience",
                    "context": "Cultural context",
                    "feedback": "Your feedback",
                },
                "Delivery": {
                    "dialogue": "Spoken dialogue / voiceover",
                    "expression": "Facial expressions and reactions",
                    "timing": "Timing and delivery",
                },
                "Lesson": {
                    "implied": "Unspoken meaning",
                    "avoid": "What would ruin it",
                    "lesson": "Reusable creative lesson",
                },
                "Source": {
                    "source": "Original file or source",
                    "url": "Source URL",
                    "rights": "Rights • study only unless cleared",
                    "metrics": "Documented popularity only • include date and source",
                },
            }
        )
        for name, group in groups.items():
            section = tk.Frame(self.sections, bg=BG)
            self.sections.add(section, text=name)
            for key, title in group.items():
                label(section, title).pack(anchor="w")
                area = tk.Text(
                    section,
                    height=1 if key == "classification" else 2,
                    wrap="word",
                    bg=PANEL,
                    fg=INK,
                    insertbackground=INK,
                    font=("Segoe UI", 10),
                    width=28,
                    relief="flat",
                )
                area.pack(fill="both", expand=True)
                self.notes[key] = area
        try:
            self.library = Library()
            self.refresh()
        except Exception as exc:
            self.status.set(f"Library unavailable • {exc}")

    def show_educational_references(self):
        window = getattr(self, "educational_window", None)
        if window and window.winfo_exists():
            window.lift()
            return
        self.educational_window = window = tk.Toplevel(self, bg=BG)
        window.title("Comedy Brain | Educational references (not rated)")
        window.geometry("740x520")
        query = tk.StringVar(window)
        label(window, "Search established studies by mechanism, subject or media cue").pack(anchor="w", padx=12)
        entry(window, query).pack(fill="x", padx=12, pady=3)
        selector = ttk.Combobox(window, state="readonly")
        selector.pack(fill="x", padx=12, pady=5)
        viewer = tk.Text(window, wrap="word", bg=PANEL, fg=INK, font=("Segoe UI", 11))
        bar = ttk.Scrollbar(window,command=viewer.yview)
        bar.pack(side="right",fill="y")
        viewer.configure(yscrollcommand=bar.set)
        viewer.pack(fill="both", expand=True, padx=12, pady=8)
        rows = []

        def show(event=None):
            index = selector.current()
            viewer.configure(state="normal")
            viewer.delete("1.0", "end")
            if 0 <= index < len(rows):
                row = rows[index]
                for key in ("title", "caption", "visual", "dialogue", "expression", "context", "expectation", "payoff", "implied", "timing",
                            "explanation", "mechanisms", "lesson", "avoid", "original_example", "audio", "media_type", "observation_notes", "source", "rights", "student_provenance", "student_correction", "student_rule", "student_critique", "student_rewrite"):
                    if key in row:
                        value = row[key]
                        viewer.insert("end", f"{key.title()}: " + (", ".join(value) if isinstance(value, list) else str(value)) + "\n\n")
            viewer.configure(state="disabled")

        def refresh(*args):
            rows[:] = self.library.reference_records(query.get())
            selector.configure(values=[f"{r['id']} | {r['title']}" for r in rows])
            if rows:
                selector.current(0)
            else:
                selector.set("No matching references")
            show()
        selector.bind("<<ComboboxSelected>>", show)
        query.trace_add("write", refresh)
        refresh()

    def switch_view(self, event=None):
        self.preview_box.pack_forget()
        self.reference.pack_forget()
        if hasattr(self, "full_page"):
            if self.tabs.select() == str(self.full_page):
                self.manual_bar.pack_forget()
                self.status.set("Generate a local draft or choose one from this channel.")
                return
            if not self.manual_bar.winfo_manager():
                self.manual_bar.pack(fill="x", padx=18, pady=12, before=self.tabs)
        box = (
            self.reference
            if self.tabs.select() == str(self.brain_page)
            else self.preview_box
        )
        box.pack(
            side="right",
            padx=12,
            before=self.tabs,
            fill="y" if box == self.reference else "none",
        )

    def refresh(self):
        self.records = self.library.records(self.query.get().strip())
        self.saved.configure(
            values=[
                f"{r['rating']}/5   {r['description'][:55] or Path(r['source']).name}"
                for r in self.records
            ]
        )
        self.saved.set(f"{len(self.records)} studies • choose to open")

    def fill_notes(self, areas, values):
        for area, value in zip(areas, values):
            area.delete("1.0", "end")
            area.insert("1.0", value)

    def values(self):
        return {k: a.get("1.0", "end-1c") for k, a in self.notes.items()}

    def import_folder(self):
        folder = filedialog.askdirectory(parent=self)
        if folder:

            def ready(result):
                count, duplicates, errors = result
                self.query.set("")
                self.status.set(
                    f"Imported {count} • {duplicates} duplicates • {len(errors)} unreadable"
                )

            self.run_task(
                lambda: self.library.import_folder(folder),
                ready,
                "Importing folder locally…",
                "import",
            )

    def import_reference(self):
        path = filedialog.askopenfilename(
            parent=self, filetypes=[("Meme", "*.png *.jpg *.jpeg *.webp")]
        )
        if not path:
            return

        def ready(identity):
            self.query.set("")
            self.open_record(next(r for r in self.records if r["id"] == identity))
            self.status.set(
                "Reference ready. Analyse image or describe it and choose Use text."
            )

        self.run_task(
            lambda: self.library.import_image(path),
            ready,
            "Importing study…",
            "import",
        )

    def open_record(self, record):
        self.current = record
        self.fill_notes(self.notes.values(), [record.get(k, "") for k in self.notes])
        self.rating.set(record.get("rating", 3))
        self.sections.select(0)
        self.picture.configure(image="", text="Import a meme or describe it.")
        self.picture.image = None
        if not record:
            self.saved.set("New study")
        else:
            self.saved.set(
                record.get("description", "")[:55]
                or Path(record.get("source", "")).name
            )
        if record.get("image"):

            def ready(image):
                if self.current is record:
                    self.picture.image = ImageTk.PhotoImage(image, master=self)
                    self.picture.configure(image=self.picture.image)

            self.run_task(
                lambda: thumbnail(record["image"], (238, 332)),
                ready,
                "Loading reference…",
                ("preview", id(record)),
            )

    def save_study(self):
        try:
            data = self.values()
            identity = self.library.update(
                data, self.rating.get(), self.current.get("id")
            )
            self.current.update(data, id=identity)
            self.refresh()
            self.status.set("Study saved locally.")
        except Exception as exc:
            self.status.set(str(exc))

    def study(self, manual=False):
        record = self.current
        before = self.values()

        def ready(result):
            if record is not self.current or before != self.values():
                return self.status.set("Study changed. Analyse again.")
            values, model = result
            self.fill_notes([self.notes[k] for k in values], values.values())
            self.sections.select(1)
            self.status.set(f"{model} • Review the caption and analysis, then save.")

        self.run_task(
            lambda: inspect_meme(
                record.get("image", ""),
                before["description"],
                before["caption"],
                manual,
            ),
            ready,
            "Analysing locally…",
        )

    def analyse_lesson(self):
        before = self.values()
        record = self.current

        def ready(result):
            if record is not self.current or before != self.values():
                return self.status.set("Study changed. Analyse again.")
            for key, value in result.items():
                if not before[key].strip():
                    self.fill_notes([self.notes[key]], [value])
            self.sections.select(5)
            self.status.set(
                "Review the suggested lesson before saving. Existing notes were kept."
            )

        self.run_task(
            lambda: study_lesson(before),
            ready,
            "Studying how the reveal works locally...",
        )

    def concept_editor(self):
        existing = getattr(self, "concept_window", None)
        if existing and existing.winfo_exists():
            existing.lift()
            return
        self.concept_window = win = tk.Toplevel(self, bg=BG)
        win.title("Meme concept | Reference assist")
        win.geometry("740x620")
        win.minsize(650, 520)
        bar = tk.Frame(win, bg=BG)
        bar.pack(fill="x", side="bottom", padx=10, pady=6)
        status = tk.StringVar(
            win, "Uses the topic, style, duration and optional media cues in Joke Lab."
        )
        tk.Label(win, textvariable=status, bg=PANEL, fg=INK, wraplength=620).pack(
            side="bottom", fill="x"
        )
        use_lesson = tk.BooleanVar(win, False)
        tk.Checkbutton(
            win,
            text="Use the current Comedy Brain lesson and caution instead of automatic selection",
            variable=use_lesson,
            bg=BG,
            fg=INK,
            selectcolor=PANEL,
        ).pack(anchor="w", padx=10)
        fields = {}
        for k, title in CONCEPT_FIELDS.items():
            label(win, title).pack(anchor="w", padx=12)
            area = tk.Text(
                win,
                wrap="word",
                bg=PANEL,
                fg=INK,
                insertbackground=INK,
                font=("Segoe UI", 11),
                width=35,
                height=2,
                relief="flat",
            )
            area.pack(fill="both", expand=True, padx=12, pady=(0, 4))
            fields[k] = area

        def current():
            return {k: a.get("1.0", "end-1c") for k, a in fields.items()}

        def display(data):
            self.fill_notes(fields.values(), [data[k] for k in fields])

        def write():
            from .lab import save

            path = filedialog.asksaveasfilename(
                parent=win,
                defaultextension=".concept.json",
                filetypes=[("Meme concept", "*.json")],
            )
            if path:
                try:
                    save(Path(path), dict(concept=current()))
                    status.set("Concept saved locally.")
                except OSError as exc:
                    status.set(str(exc))

        def read():
            path = filedialog.askopenfilename(
                parent=win, filetypes=[("Meme concept", "*.json")]
            )
            if path:
                try:
                    display(
                        json.loads(Path(path).read_text(encoding="utf8"))["concept"]
                    )
                    status.set("Edit any field or copy the caption.")
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    status.set(str(exc))

        def generate():
            if "ai" in self.tasks:
                status.set("Wait for the current local job to finish.")
                return
            inputs = [self.fields[k].get() for k in ("topic", "style", "seconds")]
            media = self.media_description.get()
            before = current()
            selected = None
            if use_lesson.get():
                study = self.values()
                selected = {k: study[k] for k in ("lesson", "avoid")}
                if not selected["lesson"].strip():
                    return status.set("Enter a lesson in Comedy Brain first.")
                from .brain import similar

                if any(
                    similar(value, study[k])
                    for value in selected.values()
                    for k in ("caption", "reversal", "dialogue", "description")
                ):
                    return status.set(
                        "Rewrite the lesson as a general technique without the example."
                    )

            def work():
                try:
                    return (
                        concept(
                            *inputs,
                            media,
                            library=self.library,
                            previous=before["caption"],
                            selected=selected,
                        ),
                        None,
                    )
                except Exception as exc:
                    return None, str(exc)

            def ready(result):
                if not win.winfo_exists():
                    return
                data, error = result
                if error:
                    status.set(error)
                elif current() != before:
                    status.set("Edits preserved. Generate again when ready.")
                else:
                    display(data)
                    status.set(
                        "Review the timing and implied meaning. Only the caption is copied."
                    )
                self.status.set(status.get())

            status.set("Writing with local Qwen...")
            self.run_task(work,ready,status.get())

        def copy():
            self.clipboard_clear()
            self.clipboard_append(current()["caption"])
            status.set("Caption copied. Production notes remain private.")
        for name,action in [("Generate / retry",generate),("Open",read),("Save as",write),("Copy caption",copy)]:
            button(bar,name,action,action==generate).pack(side="left",padx=4)

    def show_caption_lesson(self):
        from .visual_captions import LESSON
        messagebox.showinfo("Comedy Brain | Educational material", LESSON, parent=self)

    def school_review(self):
        from .school_review import Review
        return Review(self)

    def show_associations(self):
        ideas = self.last_associations["associations"]
        notes = [self.last_associations["visual"], ideas["reaction"], ideas["implication"]]
        for i in range(1, 6):
            notes.append(f"{chr(64+i)}  {ideas[f'event{i}']}\n{ideas[f'link{i}']}")
        messagebox.showinfo("Lesson 003 | Qwen associations", "\n\n".join(notes), parent=self)

    def generate(self, single=False, independent=False):
        topic, style, seconds = (
            self.fields[k].get() for k in ("topic", "style", "seconds")
        )
        previous = [line or setup for setup, line in self.choices]
        enabled = self.use_brain.get()
        quality = self.quality_writer.get()
        assisted = self.reference_assist.get()
        media = self.media_description.get().strip()
        audit = {}
        if independent:
            single = True
            topic, style = media, "Visual association"

        def work():
            if independent:
                from .association import generate
                lines = generate(media, previous=previous, audit=audit,
                                 blocked=self.library.blocked() if self.library else (),
                                 reference_lessons=self.library.reference_lessons(topic, style, media)
                                 if self.library and assisted else ())
                return [(line, "") for line in lines]
            if single:
                from .visual_captions import generate
                lines = generate(media,style,None,topic=topic,previous=previous,
                                 guidance=self.library.guidance(topic, style) if self.library and enabled else "",
                                 blocked=self.library.blocked() if self.library else (),
                                 rows=self.library.reference_lessons(topic, style, media)
                                 if self.library and assisted else None)
                return [(line,"") for line in lines]
            patterns = (
                self.library.patterns(topic, style)
                if self.library and enabled and not (quality or assisted)
                else []
            )
            return jokes(
                topic,
                style,
                seconds,
                patterns,
                previous,
                self.library.guidance(topic, style) if self.library and enabled else "",
                self.library.blocked() if self.library else (),
                **({"quality": True} if quality or assisted else {}),
                **({"media_context": media} if media else {}),
                **({"reference_lessons": self.library.reference_lessons(topic, style, media)}
                   if self.library and assisted else {}),
            )

        def ready(result):
            self.last_associations = audit
            self.association_notes.configure(state="normal" if independent else "disabled")
            self.choices = result
            self.options.master.yview_moveto(0)
            for widget in self.options.winfo_children():
                widget.destroy()
            for i, pair in enumerate(result):
                line = tk.Frame(self.options, bg=BG)
                line.pack(fill="both", expand=True, pady=2)
                vote = ttk.Combobox(
                    line, values=tuple(FEEDBACK), state="readonly", width=17
                )
                vote.set("Rate draft")
                vote.pack(side="right")

                def rated(event, pair=pair, index=i):
                    if self.library:
                        self.library.rate(
                            topic,
                            style,
                            ("",pair[0]) if single else pair,
                            None if quality or assisted or single else index,
                            event.widget.get(),
                        )
                        self.status.set("Feedback saved for future drafts.")

                vote.bind("<<ComboboxSelected>>", rated)
                choice = button(line, "\n".join(filter(None,pair)), lambda p=pair: self.use(p))
                choice.configure(wraplength=325, anchor="w", justify="left")
                choice.pack(fill="both", expand=True)
            self.status.set("Choose one draft to edit.")

        self.run_task(work, ready, "Writing with local Ollama…")

    def blind(self, folder=None):
        from .lab import (
            BATCH_SIZE,
            QUALITY_EXPERIMENT,
            QUALITY_TOPICS,
            REFERENCE_EXPERIMENT,
            REFERENCE_FULL,
            SCHOOL_EXPERIMENT,
            comparisons,
            record_vote,
            review_entries,
            review_summary,
        )

        existing = getattr(self, "blind_window", None)
        if existing and existing.winfo_exists():
            existing.deiconify()
            existing.lift()
            return
        folder = folder or filedialog.askdirectory(
            parent=self, title="Choose a comparison folder"
        )
        if not folder:
            return
        try:
            rows = list(comparisons(folder))
        except (ValueError, OSError, KeyError) as exc:
            return self.status.set(str(exc))
        if not rows:
            return self.status.set("No complete comparison pairs in this folder.")
        self.blind_window = window = tk.Toplevel(self, bg=BG)
        window.title("Pulse Social | Blind Comedy Testing Lab")
        window.geometry("860x540")
        window.minsize(700, 420)
        title = label(window, "")
        title.pack(pady=12)
        media_label = label(window, "")
        media_label.configure(wraplength=680, justify="left")
        if rows[0][1].get("experiment") in (REFERENCE_EXPERIMENT, REFERENCE_FULL, SCHOOL_EXPERIMENT):
            media_label.pack(fill="x", padx=12)
        source_control = None
        controls = tk.Frame(window, bg=BG)
        controls.pack(side="bottom", pady=(4, 14))
        label(
            window,
            "Choose a preference to save your marks and reason. Preference alone is not approval.",
        ).pack(side="bottom")
        feedback = tk.Frame(window, bg=BG)
        feedback.pack(side="bottom", fill="x", padx=14, pady=8)
        note = tk.StringVar(window)
        label(feedback, "Reason (optional)").pack(side="left", padx=4)
        entry(feedback, note).pack(side="left", expand=True, fill="x", ipady=6)
        publishable = [tk.BooleanVar(window, False) for _ in range(2)]
        panels = []
        for side, var in zip(("left", "right"), publishable):
            panel = tk.Frame(window, bg=PANEL)
            panel.pack(side="left", fill="both", expand=True, padx=9)
            panels.append(panel)
            tk.Checkbutton(
                panel,
                text=f"Would publish {side}",
                variable=var,
                bg=BG,
                fg=INK,
                selectcolor=PANEL,
                font=("Segoe UI", 11, "bold"),
                activebackground=BG,
                activeforeground=INK,
            ).pack(side="bottom", fill="x", ipady=6)

        def close_review():
            if note.get() or any(v.get() for v in publishable):
                if not messagebox.askyesno(
                    "Unsaved review",
                    "Discard this unsaved review? Choose a preference to save it instead.",
                    parent=window,
                ):
                    return
            window.destroy()

        window.protocol("WM_DELETE_WINDOW", close_review)
        cards = []
        for panel in panels:
            card = tk.Text(
                panel,
                wrap="word",
                bg=PANEL,
                fg=INK,
                font=("Segoe UI", 13),
                width=28,
                height=6,
                padx=18,
                pady=18,
                relief="flat",
            )
            card.pack(fill="both", expand=True)
            cards.append(card)
        session_reviewed = 0

        def show():
            nonlocal source_control
            remaining = [p for p in review_entries(rows) if p[-1] is None]
            stats = review_summary(rows)
            if not remaining:
                expected = len(QUALITY_TOPICS) if rows[0][1].get("experiment") == QUALITY_EXPERIMENT else 0
                if rows[0][1].get("experiment") == REFERENCE_EXPERIMENT:
                    from .reference_trial import TOPICS
                    expected = len(TOPICS)
                if rows[0][1].get("experiment") == REFERENCE_FULL:
                    from .reference_trial import SCENES
                    expected = len(SCENES)
                if rows[0][1].get("experiment") == SCHOOL_EXPERIMENT:
                    expected = rows[0][1].get("expected_pairs", 0)
                if len(rows) < expected:
                    self.status.set("Saved all available reviews. Reopen Blind test when generation finishes.")
                    window.destroy()
                    return
                self.status.set(
                    f"Preferences: candidate {stats['candidate']} / baseline {stats['baseline']} "
                    f"/ tied {stats['ties']} / neither {stats['neither']}. "
                    f"Publishable marks: {stats['candidate_publishable']} vs {stats['baseline_publishable']}."
                )
                window.destroy()
                return
            if session_reviewed >= BATCH_SIZE:
                self.status.set(
                    f"Saved {session_reviewed} reviews. {len(remaining)} left. "
                    "Open Blind test again for the next batch."
                )
                window.destroy()
                return
            path, row, index, _ = remaining[0]
            if row.get("experiment") in (REFERENCE_EXPERIMENT, REFERENCE_FULL, SCHOOL_EXPERIMENT):
                media_label.configure(text=row.get("media", "") + ("\n" + row.get("media_source", "") if row.get("media_source") else ""))
                if source_control:
                    source_control.destroy()
                source = (path.parent / row.get("media_file", "")).resolve()
                if source.is_relative_to(path.parent.resolve()) and source.is_file() and source.suffix.lower() == ".gif":
                    source_control = button(window, "View source clip", lambda: os.startfile(str(source)))
                    source_control.pack(after=media_label, pady=2)
            title.configure(
                text=f"{row['topic']} | {row['style']} | "
                f"Batch {session_reviewed+1}/{min(BATCH_SIZE, session_reviewed+len(remaining))} "
                f"| {len(remaining)} left"
            )
            for var in publishable:
                var.set(False)
            note.set("")
            for card, choices in zip(cards, row["sets"]):
                card.configure(state="normal")
                self.fill_notes([card], ["\n\n".join(choices[index])])
                card.configure(state="disabled")

            def vote(value):
                nonlocal session_reviewed
                try:
                    record_vote(
                        path,
                        row,
                        index,
                        value,
                        self.library,
                        publishable=[
                            i for i, var in enumerate(publishable) if var.get()
                        ],
                        note=note.get(),
                    )
                except (OSError, ValueError) as exc:
                    messagebox.showerror("Review not saved", str(exc), parent=window)
                    return
                session_reviewed += 1
                show()

            for w in controls.winfo_children():
                w.destroy()
            for text, value in [
                ("Prefer left", 0),
                ("Tie", "tie"),
                ("Neither works", "neither"),
                ("Prefer right", 1),
            ]:
                button(controls, text, lambda v=value: vote(v)).pack(
                    side="left", padx=5
                )

        show()

    def use(self, pair):
        self.fields["setup"].set(pair[0])
        self.fields["punchline"].set(pair[1])
        if self.fields["photo"].get():
            self.tabs.select(self.editor)
            self.preview()
        else:
            self.tabs.select(self.media_page)
            self.status.set(
                "Draft selected. Choose a photo or return to Edit Short for manual changes."
            )

    def media_tools(self):
        self.media_page = page = self.page("  Media  ")
        label(
            page,
            "Search Pexels in your browser. Check the photo licence and download manually.",
        ).pack()
        self.row(page, "topic", "Search")
        self.row(page, "photo", "Local photo", "*.jpg *.jpeg *.png *.webp")
        button(page, "Assemble and preview", self.assemble, True).pack()
        button(
            page,
            "Find stock photos",
            lambda: webbrowser.open(
                "https://www.pexels.com/search/"
                + quote(self.fields["topic"].get(), safe="")
                + "/"
            ),
        ).pack()
        label(
            page,
            "Choose a local file in Edit Short, then record its source and usage rights.",
        ).pack(pady=6)
        self.row(page, "credit", "Rights / credit")
        line = tk.Frame(page, bg=BG)
        line.pack(pady=6)
        for key, title in [("photo", "Keep photo"), ("cutout", "Keep cutout")]:
            button(line, title, lambda k=key: self.keep(k)).pack(side="left", padx=5)
        self.shelf = tk.Listbox(
            page,
            bg=PANEL,
            fg=INK,
            selectbackground=PINK,
            relief="flat",
            font=("Segoe UI", 10),
            height=5,
            exportselection=False,
        )
        self.shelf.pack(fill="both", expand=True)
        button(page, "Use selected asset", self.reuse, True).pack(pady=5)
        self.reload_assets()
        page = self.page("  YouTube  ")
        label(
            page,
            "Title, description, hashtags and tags • editable draft for manual upload",
        ).pack()
        self.copy_area = tk.Text(
            page,
            bg=PANEL,
            fg=INK,
            font=("Segoe UI", 11),
            wrap="word",
            insertbackground=INK,
            height=8,
            width=35,
            relief="flat",
        )
        self.copy_area.pack(fill="both", expand=True, pady=8)
        button(page, "Generate from current joke", self.draft, True).pack(side="left")
        button(page, "Copy draft", self.copy_draft).pack(side="right")

    def assemble(self):
        self.tabs.select(self.editor)
        self.preview()

    def draft(self):
        try:
            self.fill_notes([self.copy_area], [metadata(self.project())])
            self.status.set("Review and add any required credits before uploading.")
        except ValueError as exc:
            self.status.set(str(exc))

    def copy_draft(self):
        self.clipboard_clear()
        self.clipboard_append(self.copy_area.get("1.0", "end-1c"))
        self.status.set("Draft copied.")

    def reload_assets(self):
        self.shelf.delete(0, "end")
        self.assets = list(catalog(self.library.folder)) if self.library else []
        for item in self.assets:
            kind = "Photo" if item.photo else "Cutout"
            self.shelf.insert("end", f"{kind}   /   {item.topic}   •   {item.credit}")

    def keep(self, kind):
        try:
            remember(
                self.library.folder,
                kind,
                self.fields[kind].get(),
                self.fields["credit"].get(),
            )
            self.reload_assets()
            self.status.set("Saved a reusable copy in your local library.")
        except Exception as exc:
            self.status.set(str(exc))

    def reuse(self):
        if self.shelf.curselection():
            item = self.assets[self.shelf.curselection()[0]]
            self.fields["photo" if item.photo else "cutout"].set(
                item.photo or item.cutout
            )
            credit = self.fields["credit"]
            if item.credit not in credit.get():
                credit.set(" | ".join(filter(None, (credit.get(), item.credit))))
            self.tabs.select(self.editor)
            self.preview()
