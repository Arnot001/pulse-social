"""Per-user Windows credentials. Never pass secrets to project or model data."""

import os
import tkinter as tk

TARGET = "Pulse Social/Shorts Studio/Pixabay"


def key():
    try:
        import win32cred

        blob = win32cred.CredRead(TARGET, win32cred.CRED_TYPE_GENERIC, 0)[
            "CredentialBlob"
        ]
        return blob.decode("utf-16-le") if isinstance(blob, bytes) else blob
    except Exception:
        return ""


def store(value):
    import win32cred

    if not value:
        if key():
            win32cred.CredDelete(TARGET, win32cred.CRED_TYPE_GENERIC, 0)
        return
    win32cred.CredWrite(
        dict(
            Type=win32cred.CRED_TYPE_GENERIC,
            TargetName=TARGET,
            UserName="Pixabay",
            CredentialBlob=value,
            Persist=win32cred.CRED_PERSIST_LOCAL_MACHINE,
        ),
        0,
    )


def settings(parent, on_change=lambda enabled: None):
    from .studio import label, button, BG, PANEL, INK
    from .full_ui import dialog

    win = dialog(parent, "Shorts Studio  /  Media settings")
    label(win, "Pixabay API key   •   Stored in Windows Credential Manager").pack(
        anchor="w"
    )
    box = tk.Entry(
        win,
        show="*",
        exportselection=False,
        bg=PANEL,
        fg=INK,
        insertbackground=INK,
        font=("Segoe UI", 12),
    )
    box.pack(fill="x", ipady=5, pady=6)
    status = label(
        win,
        (
            "Key saved. Enter a new key to replace it."
            if key()
            else "Paste your Pixabay key here and choose Save key."
        ),
    )
    status.pack(anchor="w")
    label(
        win,
        "Pexels   •   "
        + ("Configured" if os.getenv("PEXELS_API_KEY") else "No environment key"),
    ).pack(anchor="w")
    label(
        win,
        "Enabled providers receive visual search terms only. Publication stays manual.",
    ).pack(anchor="w")

    def save(clear=False):
        value = "" if clear else box.get().strip()
        if not clear and (
            not value or not value.isascii() or not value.isprintable() or " " in value
        ):
            status.config(text="Enter a valid API key.")
            return
        box.delete(0, "end")
        try:
            store(value)
            if key() != value:
                raise ValueError()
        except Exception:
            status.config(text="Windows could not save the credential.")
            return
        on_change(bool(value))
        status.config(
            text=(
                "Saved securely. You can close this window."
                if value
                else "Key removed."
            )
        )

    button(win, "Save key", save, True).pack(side="left", pady=8)
    button(win, "Remove key", lambda: save(True)).pack(side="left", padx=8)
    button(win, "Close", win.destroy).pack(side="right")
    win.after(250, box.focus_set)
    return win
