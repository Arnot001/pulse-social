"""Offline speech, short original instrumental beds and effects. Never fetch audio."""

import wave
from uuid import uuid4


def synthesize(text, path):
    import pythoncom
    from win32com.client import Dispatch

    pythoncom.CoInitialize()
    try:
        speaker = Dispatch("SAPI.SpVoice")
        for voice in speaker.GetVoices():
            if "Great Britain" in voice.GetDescription():
                speaker.Voice = voice
                break
        speaker.Rate = 1
        stream = Dispatch("SAPI.SpFileStream")
        stream.Format.Type = 22
        stream.Open(str(path.resolve()), 3, False)
        try:
            speaker.AudioOutputStream = stream
            speaker.Speak(text, 16)  # SPF_IS_NOT_XML
        finally:
            stream.Close()
        return speaker.Voice.GetDescription()
    finally:
        pythoncom.CoUninitialize()


def sound(path, name, seconds):
    import numpy as np

    rate = 44100
    t = np.arange(int(seconds * rate)) / rate
    tau = 2 * np.pi
    if name in ("thud", "pop", "chime"):
        if name == "chime":
            out = (np.sin(tau * t * 990) + 0.5 * np.sin(tau * t * 1485)) * np.exp(
                -5 * t
            )
        else:
            high = name == "pop"
            out = np.sin(
                tau
                * (
                    t * (230 if high else 54)
                    + (9 if high else 4) * (1 - np.exp(-42 * t))
                )
            ) * np.exp(-t * (17 if high else 10))
    else:
        # Original bass pulse, detuned plucks and brushed offbeat.
        notes, beat = {
            "absurd": ([41, 48, 55, 50, 44, 51, 56, 47], 0.31),
            "dramatic": ([38, 45, 50, 53, 39, 46, 51, 55], 0.56),
            "sneaky": ([43, 50, 58, 55, 42, 49, 57, 54], 0.41),
        }[name]
        f = 440 * 2 ** ((np.take(notes, (t / beat).astype(int) % 8) - 69) / 12)
        u = t % beat
        out = (
            (np.sin(tau * f * u) + 0.23 * np.sin(tau * 2.004 * f * u))
            * np.exp(-u * 10)
            * (1 - np.exp(-400 * u))
        )
        v = (t + beat / 2) % beat
        out += 0.12 * np.random.default_rng(27).normal(size=len(t)) * np.exp(-80 * v)
        out += (
            0.4 * np.sin(tau * t * (f // 2)) * np.exp(-12 * u) * (1 - np.exp(-500 * u))
        )
    with wave.open(str(path), "wb") as dst:
        dst.setparams((1, 2, rate, 0, "NONE", ""))
        dst.writeframes((np.clip(out, -1.5, 1.5) * 19000).astype("<i2").tobytes())


def build(folder, project, home, only=None):
    from .director import inventory, words

    d = project["direction"]
    opts = project["options"]
    tracks = project.setdefault("tracks", {})
    for k in ("music", "effect", "voice"):
        if only and only != k:
            continue
        if not opts["audio"] or (k == "voice" and not opts["voice"]):
            tracks.pop(k, None)
            continue
        name = d[k] if k != "voice" else (d[k].strip() or d["setup"])
        start = {"voice": d["voice_start"], "effect": d["reveal"], "music": 0}[k]
        duration = 0.83 if k == "effect" else opts["seconds"] - start
        file = folder / "media" / (uuid4().hex + ".wav")
        file.parent.mkdir(exist_ok=True, parents=True)
        item = None
        if k == "voice":
            try:
                voice = synthesize(name, file)
                with wave.open(str(file)) as f:
                    actual = f.getnframes() / f.getframerate()
                if not actual:
                    raise ValueError("Empty voice")
                origin = "Local Windows SAPI • " + voice
                if actual > duration * 1.6:
                    project["warnings"].append("Voice too long • shorten the line")
            except Exception as exc:
                project["warnings"].append("Voice unavailable • " + str(exc)[:100])
                tracks.pop(k, None)
                continue
        else:
            item = next(
                (
                    a
                    for a in inventory(home)
                    if a["kind"] == k and words(name) & words(a["label"])
                ),
                None,
            )
            if item:
                from .production import import_asset

                item = import_asset(folder, item)
            else:
                sound(file, name, duration)
                origin = "Pulse original • " + name
        if not item:
            item = dict(
                path=file.relative_to(folder).as_posix(),
                kind=k,
                label=name,
                origin=origin,
                rights="Original local synthesis • review before distribution",
            )
        tracks[k] = dict(
            asset=item,
            start=start,
            trim=0,
            length=duration,
            gain={"music": 0.18, "effect": 0.58, "voice": 1}[k],
            fade_in=0.25 if k == "music" else 0.005,
            fade_out=0.5 if k == "music" else 0.03,
            mute=False,
        )
        if k == "voice":
            tracks[k]["rate"] = min(1.6, max(1, actual / duration))
