"""Native human-only marking for Comedy School 002."""

import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText

from . import school_two as course
from .studio import BG, PANEL, INK, PINK, button


class Review(tk.Toplevel):
    def __init__(self, parent, run=None):
        super().__init__(parent)
        self.run = run or course.school.RUNS / "school-002"
        self.title("Pulse Social  /  Comedy School 002")
        self.geometry("950x695")
        self.minsize(790, 580)
        self.configure(bg=BG)
        nav = tk.Frame(self, bg=BG)
        nav.pack(fill="x", padx=18, pady=14)
        tk.Label(
            nav,
            text="COMEDY SCHOOL   /   002",
            font=("Segoe UI", 14, "bold"),
            fg=PINK,
            bg=BG,
        ).pack(side="left")
        for text, mode in [
            ("Blind exam", "exam"),
            ("Workshop", "workshops"),
            ("Examples", "contexts"),
            ("Brevity", "brevity"),
            ("Results", "results"),
        ]:
            button(nav, text, lambda m=mode: self.open(m)).pack(side="left", padx=5)
        self.status = tk.StringVar(self)
        tk.Label(
            self,
            textvariable=self.status,
            bg=PANEL,
            fg=INK,
            anchor="w",
            padx=16,
            pady=8,
        ).pack(side="bottom", fill="x")
        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill="both", expand=True, padx=18, pady=6)
        self.open("exam")

    def open(self, mode):
        self.mode = mode
        self.index = 0
        if mode == "results":
            self.items = []
        elif mode in ("exam", "contexts", "brevity"):
            self.items = [
                (p.parent, i)
                for p in sorted(self.run.glob(mode + "/*/blind.json"))
                for i in range(len(course.school.read(p)["lines"]))
            ]
        else:
            self.items = [
                (p.parent, None)
                for p in sorted(self.run.glob("workshops/*/submission.json"))
            ]
        for i, (folder, slot) in enumerate(self.items):
            if slot not in course.reviews(folder):
                self.index = i
                break
        self.show()

    def show(self):
        for w in self.body.winfo_children():
            w.destroy()

        def title(text, size=11):
            tk.Label(
                self.body,
                text=text,
                font=("Segoe UI", size, "bold"),
                bg=BG,
                fg=INK,
                wraplength=740,
                justify="left",
                anchor="w",
            ).pack(fill="x", pady=3)

        def view(text):
            box = ScrolledText(
                self.body,
                wrap="word",
                height=5,
                bg=PANEL,
                fg=INK,
                padx=14,
                pady=9,
                font=("Segoe UI", 11),
                relief="flat",
            )
            box.pack(fill="both", expand=True, pady=6)
            box.insert("1.0", text)
            box.configure(state="disabled")

        self.status.set(
            "Human review only. Saving a revision keeps all earlier scores and reasons."
        )
        if self.mode == "results":
            title("Human results", 15)
            view(
                course.summary(self.run)
                + "\n\n"
                + course.context_summary(self.run)
                + "\n\n"
                + course.brevity_summary(self.run)
            )
            self.status.set(
                "Workshops approved"
                if course.approved(self.run)
                else "Course progression locked pending human approval."
            )
            return
        if not self.items:
            title("No submissions yet. Reopen this tab after generation.")
            return
        folder, slot = self.items[self.index]
        past = course.reviews(folder).get(slot, {})
        title(
            f"{self.index+1} of {len(self.items)}    /    "
            + ("Saved" if past else "Unmarked")
        )
        row = tk.Frame(self.body, bg=BG)
        row.pack(side="bottom", fill="x", pady=6)
        button(row, "Previous", lambda: self.move(-1)).pack(side="left")
        button(row, "Skip", lambda: self.move(1)).pack(side="left", padx=6)
        button(row, "Save and continue", self.save, True).pack(side="right")
        self.note = tk.Text(
            self.body,
            height=2,
            bg=PANEL,
            fg=INK,
            insertbackground=INK,
            font=("Segoe UI", 11),
            wrap="word",
        )
        self.note.insert("1.0", past.get("note", ""))
        self.note.pack(side="bottom", fill="x")
        tk.Label(self.body, text="Your reason", fg=INK, bg=BG).pack(
            side="bottom", anchor="w"
        )
        self.choice = tk.StringVar(self)
        if self.mode in ("exam", "contexts", "brevity"):
            sample = course.school.read(folder / "blind.json")
            title(f"Scene {folder.name}   /   Caption {slot+1}", 12)
            title(sample["lines"][slot], 14)
            grid = tk.Frame(self.body, bg=BG)
            grid.pack(side="bottom", fill="x", pady=6)
            self.scores = {}
            for i, (name, limit) in enumerate(course.RUBRIC.items()):
                grid.columnconfigure(i, weight=1)
                tk.Label(grid, text=f"{name}\n/ {limit}", fg=INK, bg=BG).grid(
                    row=0, column=i
                )
                value = tk.StringVar(self, str(past.get("scores", {}).get(name, "")))
                self.scores[name] = value
                ttk.Entry(grid, width=6, textvariable=value).grid(
                    row=1, column=i, pady=4
                )
            self.choice.set(
                {None: "Undecided", True: "Yes", False: "No"}[past.get("publish")]
            )
            tk.Label(grid, text="Publish?", fg=INK, bg=BG).grid(row=0, column=5)
            ttk.Combobox(
                grid,
                textvariable=self.choice,
                state="readonly",
                width=11,
                values=("Undecided", "Yes", "No"),
            ).grid(row=1, column=5)
            view("\n".join(k.title() + "   " + v for k, v in sample["media"].items()))
        else:
            brief = course.school.read(folder / "brief.json")
            sample = course.latest_submission(folder)
            title(brief["mechanism"], 14)
            self.choice.set(past.get("decision", "Choose a decision"))
            ttk.Combobox(
                self.body,
                textvariable=self.choice,
                values=("Revise", "Approve"),
                state="readonly",
            ).pack(side="bottom", anchor="w", pady=5)
            lines = [course.RULES[brief["mechanism"]], "", "ORIGINAL STUDY"]
            lines.extend(
                k.title() + "   " + brief["source"][k]
                for k in (
                    "caption",
                    *course.CUES,
                    "expectation",
                    "payoff",
                    "explanation",
                )
            )
            lines.extend(
                [
                    "Weak alternative   " + brief["weak"],
                    "Negative example   " + brief["negative"],
                    brief["fault"],
                    "",
                    "QWEN SUBMISSION   •   Check the interpretation against the study above.",
                ]
            )
            for section, values in sample.items():
                if isinstance(values, dict):
                    lines.extend(["", section.replace("_", " ").upper()])
                    number = 0
                    for k, v in values.items():
                        label = k.replace("_", " ").title()
                        if (
                            section == "new_exercise"
                            and k not in ("shot", "number", "critique", "rewrite")
                            and not k.startswith("line")
                        ):
                            number += 1
                            label = f"Line {number} · {label}"
                        elif k == "number":
                            label = "Weakest draft identified by Qwen"
                        lines.append(f"{label}   {v}")
            lines.extend(["", "Technical notes   " + str(sample.get("flags", []))])
            view("\n".join(lines))

    def move(self, step):
        self.index = (self.index + step) % len(self.items)
        self.show()

    def save(self):
        folder, slot = self.items[self.index]
        note = self.note.get("1.0", "end-1c")
        try:
            if slot is None:
                course.submit_review(folder, dict(decision=self.choice.get()), note)
            else:
                if any(not v.get().strip().isdecimal() for v in self.scores.values()):
                    raise ValueError("Enter all five scores. No score is preselected.")
                scores = {k: int(v.get()) for k, v in self.scores.items()}
                course.submit_review(
                    folder,
                    dict(slot=slot, scores=scores),
                    note,
                    {"Undecided": None, "Yes": True, "No": False}[self.choice.get()],
                )
        except (OSError, ValueError) as exc:
            messagebox.showerror("Review", str(exc), parent=self)
            return
        self.move(1)
        self.status.set("Saved locally. Previous scores and reasons retained.")


if __name__ == "__main__":
    root = tk.Tk()
    root.withdraw()
    app = Review(root)
    app.protocol("WM_DELETE_WINDOW", root.destroy)
    root.mainloop()
