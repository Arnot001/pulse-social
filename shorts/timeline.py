"""Render an editable Studio timeline with the existing caption safe areas and FFmpeg."""

import os
import time
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
from imageio_ffmpeg import get_ffmpeg_exe
from . import render
from .director import DURATIONS, MOTION


def local(folder, name):
    path = (folder / name).resolve()
    if not path.is_relative_to(folder.resolve()) or not path.is_file():
        raise ValueError("Missing project media: " + str(name))
    return path


def bounded(n, lo, hi):
    n = float(n)
    if not lo <= n <= hi:
        raise ValueError(f"Value must be between {lo:g} and {hi:g}.")
    return n


def lettering(d, opts, phase):
    layer = Image.new("RGBA", render.SIZE)
    draw = ImageDraw.Draw(layer)
    if phase == "brand":
        text = opts["channel"].upper()
        font = ImageFont.truetype("arialbd.ttf", 31)
        draw.rounded_rectangle((60, 71, 83, 99), 7, fill="#ff1689")
        draw.text(
            (99, 85),
            text,
            font=font,
            anchor="lm",
            fill="white",
            stroke_width=2,
            stroke_fill="#101122",
        )
    elif phase == "outro":
        text = "Subscribe. It only gets worse."
        draw.rounded_rectangle((132, 1662, 924, 1753), 42, fill="#de005e")
        draw.text(
            (528, 1706),
            text,
            font=ImageFont.truetype("arialbd.ttf", 45),
            anchor="mm",
            fill="white",
        )
    else:
        render.caption(
            layer,
            d[phase],
            d["top" if phase == "setup" else "bottom"],
            "white" if phase == "setup" else "#ff88c8",
        )
    return layer


def invoke(args, stop, work):
    with (work / "ffmpeg.log").open("w+b") as log:
        proc = subprocess.Popen(
            args,
            stdout=subprocess.DEVNULL,
            stderr=log,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        deadline = time.monotonic() + 300
        while proc.poll() is None:
            if time.monotonic() > deadline:
                proc.kill()
                proc.wait()
                raise TimeoutError("FFmpeg timed out. Check project media.")
            if stop and stop.wait(0.15):
                proc.terminate()
                proc.wait()
                raise InterruptedError("Render cancelled")
            if not stop:
                time.sleep(0.1)
        if proc.returncode:
            log.seek(0)
            raise ValueError(log.read().decode(errors="replace")[-800:])


def export(folder, p, stop=None):
    folder = Path(folder)
    d = p["direction"]
    opts = p["options"]
    seconds = opts["seconds"]
    if seconds not in DURATIONS or not d["setup"].strip():
        raise ValueError("Check duration and setup.")
    reveal = bounded(d["reveal"], 0.5, seconds - 0.5)
    bounded(d["top"], 15, 25)
    bounded(d["bottom"], 68, 76)
    if not p["scenes"]:
        raise ValueError("Select a visual.")
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        work = Path(tmp)
        args = [
            get_ffmpeg_exe(),
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-filter_complex_threads",
            "3",
        ]
        graph = []
        count = 0

        def source(path, image=False):
            nonlocal count
            if image:
                args.extend(["-loop", "1", "-framerate", "30", "-t", str(seconds + 1)])
            args.extend(["-protocol_whitelist", "file,pipe", "-i", str(path)])
            count += 1
            return count - 1

        current = None
        for i, scene in enumerate(p["scenes"]):
            asset = scene["asset"]
            path = local(folder, asset["path"])
            photo = asset["kind"] == "photo"
            start = bounded(scene["start"], 0, seconds - 0.25)
            if (i == 0 and start != 0) or (i and start <= p["scenes"][i - 1]["start"]):
                raise ValueError(
                    "Start the first scene at zero, then use increasing scene times."
                )
            motion = scene["motion"]
            if motion not in MOTION:
                raise ValueError("Select a motion.")
            trim = bounded(scene["trim"], 0, 36000)
            if photo:
                trim = 0
                with Image.open(path) as im:
                    frame = ImageOps.exif_transpose(im).convert("RGB")
                    frame.thumbnail((2160, 3840))
                    path = work / f"still{i}.png"
                    frame.save(path)
            idx = source(path, photo)
            dur = seconds - start + 0.2
            freeze = (
                bounded(scene.get("freeze", 1), 0.05, seconds)
                if motion == "freeze" and not photo
                else dur
            )
            graph.append(
                f"[{idx}:v]fps=30,trim=start={trim}:duration={freeze},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={dur},trim=duration={dur},setsar=1,split=2[bg{i}][fg{i}]"
            )
            graph.append(
                f"[bg{i}]scale=180:320:force_original_aspect_ratio=increase,crop=180:320,boxblur=11:2,eq=brightness=-0.24:saturation=0.83,scale=1080:1920[back{i}]"
            )
            w = 980 if motion in ("pan", "zoom") else 1080
            graph.append(
                f"[fg{i}]scale={w}:960:force_original_aspect_ratio=decrease:force_divisible_by=2[face{i}]"
            )
            x = f"(W-w)*t/{dur}" if motion == "pan" else "(W-w)/2"
            zoom = (
                f",zoompan=z='1+0.075*on/{dur*30}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1080x1920:fps=30"
                if motion == "zoom"
                else ""
            )
            fade = (
                ",fade=t=in:st=0:d=0.22:alpha=1"
                if i and scene["transition"] == "fade"
                else ""
            )
            graph.append(
                f"[back{i}][face{i}]overlay=x='{x}':y=(H-h)/2:shortest=1{zoom},format=rgba{fade},setpts=PTS+{start}/TB[clip{i}]"
            )
            if i:
                graph.append(
                    f"[{current}][clip{i}]overlay=enable='gte(t,{start})'[scene{i}]"
                )
                current = f"scene{i}"
            else:
                current = "clip0"

        def overlay(path, start, x=0, y=0, fade=False):
            nonlocal current
            idx = source(path, True)
            flt = f",fade=t=in:st={start}:d=0.15:alpha=1" if fade else ""
            graph.append(f"[{idx}:v]format=rgba{flt}[layer{idx}]")
            graph.append(
                f"[{current}][layer{idx}]overlay={x}:{y}:enable='gte(t,{start})'[mix{idx}]"
            )
            current = f"mix{idx}"

        if p.get("overlay"):
            with Image.open(local(folder, p["overlay"]["path"])) as im:
                sticker = im.convert("RGBA")
                sticker.thumbnail((420, 420))
                path = work / "overlay.png"
                sticker.save(path)
            overlay(path, reveal, 72, 885, True)
        for key, start, on in [
            ("brand", 0, opts["brand"]),
            ("setup", 0, True),
            ("punchline", reveal, d["punchline"].strip()),
            ("outro", max(seconds - 1.5, reveal), opts["outro"]),
        ]:
            if on:
                path = work / (key + ".png")
                lettering(d, opts, key).save(path)
                overlay(path, start, fade=key in ("punchline", "outro"))
        graph.append(
            f"[{current}]fps=30:start_time=0,setsar=1,tpad=stop_mode=clone:stop_duration=1[final]"
        )
        current = "final"
        audio = []
        for track in p["tracks"].values() if opts["audio"] else ():
            if track["mute"]:
                continue
            idx = source(local(folder, track["asset"]["path"]))
            start = bounded(track["start"], 0, seconds - 0.01)
            length = min(seconds - start, bounded(track["length"], 0.01, 36000))
            trim = bounded(track["trim"], 0, 36000)
            gain = bounded(track["gain"], 0, 3)
            fadein = min(length, bounded(track["fade_in"], 0, seconds))
            fadeout = min(length, bounded(track["fade_out"], 0, seconds))
            rate = bounded(track.get("rate", 1), 0.5, 2)
            graph.append(
                f"[{idx}:a]atrim=start={trim},asetpts=PTS-STARTPTS,aresample=48000,atempo={rate},atrim=duration={length},volume={gain},afade=t=in:d={fadein},afade=t=out:st={length-fadeout}:d={fadeout},adelay={round(start*1000)}:all=1[a{idx}]"
            )
            audio.append(f"[a{idx}]")
        if audio:
            graph.append(
                "".join(audio)
                + f"amix=inputs={len(audio)}:normalize=0,alimiter=limit=0.95:latency=1,apad=whole_dur={seconds}[audio]"
            )
        video = work / "preview.mp4"
        args += ["-filter_complex", ";".join(graph), "-map", f"[{current}]"]
        if audio:
            args += ["-map", "[audio]", "-c:a", "aac", "-b:a", "160k"]
        args += [
            "-t",
            str(seconds),
            "-r",
            "30",
            "-c:v",
            "libx264",
            "-threads",
            "4",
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
            str(video),
        ]
        invoke(args, stop, work)
        thumb = work / "thumb.jpg"
        invoke(
            [
                args[0],
                "-loglevel",
                "error",
                "-ss",
                "0.2",
                "-i",
                str(video),
                "-frames:v",
                "1",
                "-vf",
                "scale=270:480",
                str(thumb),
            ],
            stop,
            work,
        )
        thumb.replace(folder / "thumb.jpg")
        video.replace(folder / "preview.mp4")
    return folder / "preview.mp4"
