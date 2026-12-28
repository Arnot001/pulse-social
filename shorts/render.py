import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

SIZE = (1080, 1920)
MEDIA = ("photo", "cutout", "audio")


@dataclass
class Project:
    photo: str = ""
    setup: str = ""
    punchline: str = ""
    seconds: int = 8
    reveal: float = 4
    top: int = 17
    bottom: int = 73
    cutout: str = ""
    audio: str = ""
    topic: str = ""
    style: str = "British sarcasm"
    credit: str = ""
    metadata: str = ""

    def save(self, path):
        path = Path(path)
        data = asdict(self)
        for key in MEDIA:
            if data[key]:
                source = Path(data[key])
                with source.open("rb") as f:
                    digest = hashlib.file_digest(f, "sha256").hexdigest()
                asset = path.parent / "media" / (digest + source.suffix.lower())
                asset.parent.mkdir(exist_ok=True)
                if not asset.exists():
                    shutil.copyfile(source, asset)
                data[key] = asset.relative_to(path.parent).as_posix()
        with tempfile.NamedTemporaryFile(
            "w", dir=path.parent, delete=False, encoding="utf8"
        ) as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(f.name, path)

    @classmethod
    def load(cls, path):
        path = Path(path).resolve()
        data = json.loads(path.read_text(encoding="utf8"))
        for key in MEDIA:
            if data.get(key):
                asset = (path.parent / data[key]).resolve()
                if not asset.is_relative_to(path.parent):
                    raise ValueError("Project media must be inside the project folder.")
                data[key] = str(asset)
        return cls(**data)


def caption(frame, text, centre, accent):
    draw = ImageDraw.Draw(frame, "RGBA")
    for size in range(78, 33, -2):
        try:
            font = ImageFont.truetype("arialbd.ttf", size)
        except OSError:
            font = ImageFont.load_default(size=size)
        lines = [""]
        for word in text.split():
            line = (lines[-1] + " " + word).strip()
            if draw.textlength(line, font=font) > 830:
                lines.append(word)
            else:
                lines[-1] = line
        body = "\n".join(lines)
        options = dict(font=font, spacing=12, align="center")
        l, t, r, b = draw.multiline_textbbox((0, 0), body, **options)
        if r - l <= 840 and b - t <= 315:
            break
    else:
        raise ValueError("Shorten the caption to fit the safe area.")
    x, y = 515, round(1920 * centre / 100)
    w, h = (r - l) // 2 + 36, (b - t) // 2 + 30
    draw.rounded_rectangle((x - w, y - h, x + w, y + h), 28, (9, 11, 22, 222))
    draw.multiline_text(
        (x - (l + r) // 2, y - (b + t) // 2), body, fill=accent, **options
    )


def frames(p):
    if not p.photo or not p.setup.strip():
        raise ValueError("Choose a photo and enter a caption.")
    if not 2 <= p.seconds <= 60 or ((p.punchline.strip() or p.cutout) and not 0.5 <= p.reveal <= p.seconds - 0.5):
        raise ValueError(
            "Use 2–60 seconds and leave at least half a second on each side of the reveal."
        )
    if not (15 <= p.top <= 38 and 60 <= p.bottom <= 75):
        raise ValueError("Setup centre must be 15–38%, punchline 60–75%.")
    with Image.open(p.photo) as source:
        first = ImageOps.fit(ImageOps.exif_transpose(source).convert("RGB"), SIZE)
    caption(first, p.setup, p.top, "white")
    last = first.copy()
    if p.cutout:
        with Image.open(p.cutout) as source:
            sticker = source.convert("RGBA")
        sticker.thumbnail((420, 380))
        last.paste(sticker, (90, 950 - sticker.height // 2), sticker)
    if p.punchline.strip():
        caption(last, p.punchline, p.bottom, "#ff78bc")
    return first, last


def export(p, output):
    from imageio_ffmpeg import get_ffmpeg_exe

    output = Path(output)
    if output.suffix.lower() != ".mp4":
        raise ValueError("Choose an MP4 destination.")
    first, last = frames(p)
    ffmpeg = get_ffmpeg_exe()
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        work = Path(folder)
        args = [ffmpeg, "-nostdin", "-loglevel", "error"]
        for name, frame in (("a.png", first), ("b.png", last)):
            frame.save(work / name)
            args += ["-loop", "1", "-framerate", "30", "-i", str(work / name)]
        if p.audio:
            args += [
                "-i",
                str(Path(p.audio).resolve()),
                "-map",
                "2:a:0",
                "-af",
                "apad",
                "-c:a",
                "aac",
                "-b:a",
                "160k",
            ]
        graph = f"[1:v]format=rgba,fade=t=in:st={float(p.reveal)}:d=0.2:alpha=1[b];[0:v][b]overlay[v]"
        result = work / "short.mp4"
        args += [
            "-filter_complex",
            graph,
            "-map",
            "[v]",
            "-t",
            str(p.seconds),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-map_metadata",
            "-1",
            str(result),
        ]
        process = subprocess.run(
            args,
            capture_output=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if process.returncode or not result.stat().st_size:
            raise RuntimeError(
                process.stderr.decode(errors="replace")[-600:] or "Empty export"
            )
        result.replace(output)
    return output
