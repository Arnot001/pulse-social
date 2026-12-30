"""Private channel projects, portable media and rendering. No upload path."""

import json
import random
import shutil
import hashlib
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from . import director as dr, timeline, soundtrack, brain

RATINGS = ("Comedy", "Visual association", "Audio association", "Originality", "Timing")
DECISIONS = ("Unreviewed", "Approve", "Reject")
MODES = ("auto", "photo", "video")
DISCLOSURE = "Check YouTube Studio’s current AI disclosure question. Review realistic altered or synthetic events, people and speech. Confirm all usage rights before manual publication. https://support.google.com/youtube/answer/14328491"


def import_asset(folder, item):
    src = Path(item["path"])
    with src.open("rb") as f:
        key = hashlib.file_digest(f, "sha256").hexdigest()
    file = folder / "media" / (key + src.suffix.lower())
    file.parent.mkdir(parents=True, exist_ok=True)
    if not file.exists():
        shutil.copyfile(src, file)
    return dict(
        item,
        path=file.relative_to(folder).as_posix(),
        origin=item["origin"] if item["origin"] != "Studio shelf" else str(src),
    )


def options(channel, brief, seconds=8, mode="auto", **others):
    return dict(
        dict(
            channel=channel,
            brief=brief,
            seconds=seconds,
            mode=mode,
            style="British sarcasm",
            brand=True,
            outro=True,
            audio=True,
            voice=False,
            brain=True,
            random=False,
            pexels=False,
        ),
        **others,
    )


def pexels(folder, query, video):
    import requests
    from urllib.parse import urlparse

    key = os.getenv("PEXELS_API_KEY")
    if not key:
        return None
    api = "videos/search" if video else "v1/search"
    result = requests.get(
        "https://api.pexels.com/" + api,
        params=dict(query=query, per_page=3, orientation="portrait"),
        headers={"Authorization": key},
        timeout=20,
        allow_redirects=False,
    )
    result.raise_for_status()
    for row in result.json()["videos" if video else "photos"]:
        if video:
            files = [
                x
                for x in row["video_files"]
                if x["file_type"] == "video/mp4" and x["width"] and x["width"] <= 1280
            ]
            if not files:
                continue
            url = max(files, key=lambda x: x["width"])["link"]
            owner = row["user"]["name"]
        else:
            url = row["src"]["large2x"]
            owner = row["photographer"]
        info = urlparse(url)
        if info.scheme != "https" or info.hostname not in {
            "images.pexels.com",
            "videos.pexels.com",
        }:
            continue
        with requests.get(url, stream=True, timeout=30, allow_redirects=False) as resp:
            if resp.status_code != 200:
                continue
            dst = folder / ("pexels-" + uuid4().hex + (".mp4" if video else ".jpg"))
            with dst.open("wb") as f:
                for block in resp.iter_content(65536):
                    if f.tell() + len(block) > 60_000_000:
                        raise ValueError("Stock result too large")
                    f.write(block)
        return dict(
            kind="video" if video else "photo",
            path=str(dst),
            label=query,
            origin=row["url"],
            rights=f"{owner} • Pexels licence • review people, brands and use https://www.pexels.com/license/",
        )
    return None


def add_scene(folder, p, item, start=0):
    d = p["direction"]
    p["scenes"].append(
        dict(
            asset=import_asset(folder, item),
            start=start,
            trim=0,
            freeze=1.5,
            motion=d["motion"],
            transition=d["transition"],
        )
    )


def source_media(folder, p, library):
    d = p["direction"]
    opts = p["options"]
    p["scenes"] = []
    item = library.get(d["asset"])
    if item and not dr.words(item["label"]) & dr.words(d["scene"] + " " + d["search"]):
        p["warnings"].append(
            "Visual match uncertain • verify selected shot against the brief"
        )
    if not item and opts.get("pexels"):
        try:
            item = pexels(folder, d["search"], opts["mode"] == "video")
            if item:
                p["warnings"] = [
                    "Pexels search candidate • verify the visual, attribution and usage rights"
                ]
        except Exception:
            p["warnings"].append("Pexels unavailable • choose a cleared local file")
    if item:
        add_scene(folder, p, item)
        if d["second"] in library and d["second"] != d["asset"]:
            shot = library[d["second"]]
            if not dr.words(shot["label"]) & dr.words(
                " ".join(d[k] for k in ("scene", "search", "setup", "punchline"))
            ):
                p["warnings"].append(
                    "Check second shot against the punchline - " + shot["label"]
                )
            add_scene(folder, p, shot, d["reveal"])


def sync_timing(p, seconds, reveal):
    opts = p["options"]
    d = p["direction"]
    ratio = seconds / opts["seconds"]
    reveal = timeline.bounded(reveal, 0.5, seconds - 0.5)

    def at(t):
        return reveal if abs(t - d["reveal"]) < 0.005 else round(t * ratio, 3)

    for scene in p["scenes"]:
        scene["start"] = at(scene["start"])
        scene["freeze"] = min(seconds, scene["freeze"])
    for track in p["tracks"].values():
        track["start"] = at(track["start"])
        track["length"] = min(
            seconds - track["start"],
            track["length"] * (ratio if track["asset"]["kind"] == "music" else 1),
        )
    d["voice_start"] = at(d["voice_start"])
    opts["seconds"] = seconds
    d["reveal"] = reveal


def save_project(folder, p):
    dr.save(folder / "project.json", p)


def load(folder):
    return json.loads(dr.read(folder / "project.json"))


def finish(folder, p, stop=None):
    p["status"] = "Draft"
    save_project(folder, p)
    if not p["scenes"]:
        p["status"] = "Missing visual"
        save_project(folder, p)
        return
    try:
        timeline.export(folder, p, stop)
    except Exception as exc:
        p["status"] = (
            "Cancelled" if isinstance(exc, InterruptedError) else "Render failed"
        )
        p["error"] = str(exc)
        save_project(folder, p)
        raise
    p.pop("error", None)
    p["status"] = "Ready"
    save_project(folder, p)
    d = p["direction"]
    lines = [
        p["options"]["channel"],
        *(k.replace("_", " ").title() + "   " + d[k] for k in dr.YT),
        p["disclosure"],
        "Media credits",
    ]
    for a in [
        *[s["asset"] for s in p["scenes"]],
        p.get("overlay"),
        *[x["asset"] for x in p["tracks"].values()],
    ]:
        if a:
            lines.append(a["label"] + " • " + a["origin"] + " • " + a["rights"])
    (folder / "YouTube.txt").write_text("\n\n".join(lines), encoding="utf8")


def assemble(folder, planned, home, stop=None):
    dr.save(folder / "original.json", planned)
    p = {k: v for k, v in planned.items() if k != "media"}
    p.update(version=1, disclosure=DISCLOSURE, tracks={}, scenes=[], status="Draft")
    d = p["direction"]
    if re.search(r"\b20\d\d[-/]", d["publish_time"]):
        d["publish_time"] = "19:00 UK • suggested, check channel analytics"
    source_media(folder, p, planned["media"])
    soundtrack.build(folder, p, home)
    finish(folder, p, stop)
    return p


def batch(home, opts, n, stop, report, seed=None):
    results = []
    for i in range(n):
        if stop.is_set():
            break
        folder = dr.root(home, opts["channel"]) / uuid4().hex
        folder.mkdir(parents=True)
        try:
            report(i + 1, "Directing", folder)
            planned = dr.plan(
                opts.copy(),
                home,
                folder,
                (seed if seed is not None else random.randrange(10000000)) + i * 11,
                cancel=stop,
            )
            if stop.is_set():
                raise InterruptedError("Cancelled")
            report(i + 1, "Assembling", folder)
            p = assemble(folder, planned, home, stop)
            state = p["status"]
        except Exception as e:
            state = "Cancelled" if isinstance(e, InterruptedError) else "Failed"
            dr.save(
                folder / "failure.json", dict(options=opts, status=state, error=str(e))
            )
        results.append((folder, state))
        report(i + 1, state, folder)
    return results


def rate(folder, p, scores, decision, note, entertaining=False):
    if decision not in DECISIONS or any(
        k not in RATINGS or type(v) != int or not 1 <= v <= 5 for k, v in scores.items()
    ):
        raise ValueError("Use ratings from 1 to 5 or leave blank.")
    if decision == "Approve" and p["status"] != "Ready":
        raise ValueError("Render and watch the current edit first.")
    if entertaining and p["options"]["channel"] != dr.CHANNELS[1]:
        raise ValueError("Ministry classification only.")
    dr.save(
        folder
        / "reviews"
        / (datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f") + ".json"),
        dict(
            channel=p["options"]["channel"],
            decision=decision,
            scores=scores,
            note=note,
            entertaining_failure=entertaining,
            snapshot=p,
            source="human",
        ),
    )


def review(folder, p):
    files = sorted((folder / "reviews").glob("*.json"))
    if files:
        last = json.loads(dr.read(files[-1]))
        if last["snapshot"] == p:
            return last
    return {}


def statistics(home, channel):
    file = dr.root(home, channel) / "stats.json"
    return (
        json.loads(dr.read(file))
        if file.exists()
        else dict(subscribers=0, views=0, uploads=0)
    )


def partial(folder, p, home, part):
    d = p["direction"]
    opts = p["options"]
    if part == "audio":
        fields = ("music", "effect", "voice")
        schema = brain.fields(*fields)
        schema["properties"]["music"]["enum"] = ["sneaky", "absurd", "dramatic"]
        schema["properties"]["effect"]["enum"] = ["pop", "thud", "chime"]
        body = dict(
            model=dr.MODEL,
            stream=False,
            think=False,
            format=schema,
            prompt="Give this British meme a new music mood, sound effect and spoken line under six words: "
            + json.dumps([d[k] for k in ("setup", "punchline", *fields)]),
            options={
                "num_ctx": 4096,
                "num_predict": 200,
                "num_thread": 4,
                "num_gpu": 0,
            },
        )
        reply = brain.api("generate", body, timeout=300)
        dr.save(
            folder / "history" / (uuid4().hex + ".json"),
            dict(request=body, response=reply),
        )
        data = json.loads(reply["response"])
        for k in fields:
            if not isinstance(data[k], str) or data[k] not in schema["properties"][
                k
            ].get("enum", [data[k]]):
                raise ValueError("Invalid audio direction. Retry.")
        d.update({k: data[k] for k in fields})
        opts["audio"] = True
        soundtrack.build(folder, p, home)
        return
    library = dr.shortlist(home, opts["brief"], opts["mode"])
    visual = part == "visual"
    fields = (
        ("asset", "scene", "search", "motion") if visual else ("setup", "punchline")
    )
    schema = brain.fields(*fields)
    if visual:
        schema["properties"]["asset"]["enum"] = [*library, "missing"]
        schema["properties"]["motion"]["enum"] = list(dr.MOTION)
    prompt = (
        "New visual plan for this joke. Choose one matching ID or missing. "
        + json.dumps({k: v["label"] for k, v in library.items()})
        if visual
        else "Write an alternative short setup and optional punchline on this exact subject, under 10 words each. Keep the shot."
    )
    prompt += json.dumps(
        [
            opts["channel"],
            opts["style"],
            opts["brief"],
            d["scene"],
            d["setup"],
            d["punchline"],
        ]
    )
    for _ in range(2):
        body = dict(
            model=dr.MODEL,
            stream=False,
            think=False,
            format=schema,
            prompt=prompt,
            options={
                "num_ctx": 4096,
                "num_predict": 300,
                "num_thread": 4,
                "num_gpu": 0,
            },
        )
        reply = brain.api("generate", body, timeout=300)
        dr.save(
            folder / "history" / (uuid4().hex + ".json"),
            dict(request=body, response=reply),
        )
        try:
            data = json.loads(reply["response"])
            if not all(isinstance(data[k], str) for k in fields):
                continue
            if visual:
                if data["asset"] not in library:
                    raise LookupError("No matching alternative. Choose a local visual.")
                d.update({k: data[k] for k in fields})
                d["second"] = "none"
                source_media(folder, p, library)
            elif data["setup"].strip():
                d.update({k: data[k] for k in fields})
            else:
                continue
            return
        except (ValueError, KeyError):
            continue
    raise ValueError("Invalid replacement. Your previous project is intact.")
