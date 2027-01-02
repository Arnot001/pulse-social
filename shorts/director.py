"""Local-only creative direction. The model can select IDs, never paths or commands."""

import json
import re
import sqlite3
from pathlib import Path
from uuid import uuid4

from PIL import Image
from . import assets, brain, render
from .school_two import RULES, mechanism

CHANNELS = ("Goggle Toks", "Ministry of Bad Decisions")
DURATIONS = (4, 6, 8, 10, 15, 30)
MODEL = "qwen3:4b"
STOCK = Path(__file__).parent / "stock"
DEFAULT = Path.home() / "Pulse Social" / "Studio"
STILLS = "https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data."
PACK = [
    (
        "chelsea.png",
        "photo",
        "cat close-up, orange tabby looking sideways",
        "Stefan van der Walt, CC0",
        STILLS + "chelsea",
    ),
    (
        "coffee.png",
        "photo",
        "coffee cup and saucer on table",
        "Rachel Michetti, CC0",
        STILLS + "coffee",
    ),
    (
        "rocket.jpg",
        "photo",
        "rocket launch at dusk with bright plume",
        "SpaceX, public domain DSCOVR launch",
        "https://www.flickr.com/photos/spacexphotos/16511594820/",
    ),
    (
        "bear.mp4",
        "video",
        "brown bear walking and grazing in a field",
        "US Fish and Wildlife Service NCTC, public domain, silent excerpt",
        "https://commons.wikimedia.org/wiki/File:Brown_Bear_(Ursus_arctos).webm",
    ),
]
YT = (
    "title",
    "description",
    "hashtags",
    "tags",
    "pinned",
    "thumbnail",
    "category",
    "publish_time",
)
MOTION = ("still", "zoom", "pan", "freeze")


def root(home, channel):
    if channel not in CHANNELS:
        raise ValueError("Choose a channel.")
    return Path(home) / "productions" / channel


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(uuid4().hex + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    tmp.replace(path)


def read(path):
    return Path(path).read_text(encoding="utf-8-sig")


def inventory(home):
    found = []
    for entry in assets.catalog(home):
        if (
            (entry.photo or entry.cutout)
            and entry.credit
            and not re.search(
                "study only|unverified|unknown|no permission", entry.credit, re.I
            )
        ):
            found.append(
                dict(
                    path=entry.photo or entry.cutout,
                    kind="photo" if entry.photo else "overlay",
                    label=entry.topic,
                    rights=entry.credit,
                    origin="Studio shelf",
                )
            )
    for p in sorted((Path(home) / "full-library").glob("*.json")):
        try:
            item = json.loads(read(p))
            if item["rights"].strip() and Path(item["path"]).is_file():
                found.append(item)
        except (KeyError, ValueError, OSError):
            continue
    return found + [
        dict(path=str(STOCK / file), kind=kind, label=label, rights=rights, origin=url)
        for file, kind, label, rights, url in PACK
        if (STOCK / file).exists()
    ]


def register(home, file, kind, label, rights):
    file = Path(file).resolve()
    if not label.strip() or not rights.strip() or not file.is_file():
        raise ValueError("Add a description and confirm the source and usage rights.")
    if kind in ("photo", "overlay"):
        with Image.open(file) as im:
            im.verify()
    item = dict(path=str(file), kind=kind, label=label, rights=rights, origin=str(file))
    save(Path(home) / "full-library" / (uuid4().hex + ".json"), item)
    return item


def words(s):
    return {
        x.rstrip("s")
        for x in re.findall(r"[a-z0-9]+", s.lower())
        if len(x) > 2
        and x
        not in (
            "the",
            "with",
            "for",
            "and",
            "that",
            "this",
            "about",
            "from",
            "into",
            "make",
            "meme",
            "video",
            "photo",
            "when",
            "your",
        )
    }


def shortlist(home, brief, mode):
    items = [
        x
        for x in inventory(home)
        if x["kind"] in ("photo", "video") and mode in ("auto", x["kind"])
    ]
    ranked = sorted(items, key=lambda x: -len(words(brief) & words(x["label"])))
    return {f"shot{i}": v for i, v in enumerate(ranked[:8], 1)}


def review_guidance(home, channel, style):
    """Retrieve only the last human decision per production, never another channel's drafts."""
    paths = sorted(
        root(home, channel).glob("*/reviews/*.json"), key=lambda f: f.name, reverse=True
    )
    seen = set()
    notes = []
    for file in paths:
        if file.parent in seen:
            continue
        seen.add(file.parent)
        try:
            row = json.loads(read(file))
            project = row["snapshot"]
            if (
                row["source"] != "human"
                or row["channel"] != channel
                or project["options"]["style"] != style
            ):
                continue
            if row["decision"] == "Unreviewed":
                continue
            if row["entertaining_failure"] and channel == CHANNELS[1]:
                verdict = "Deliberately bad but entertaining"
            else:
                verdict = "Liked" if row["decision"] == "Approve" else "Rejected"
            notes.append(
                verdict + " technique: " + project["direction"]["mechanism"][:60]
            )
            if len(notes) == 3:
                break
        except (KeyError, TypeError, OSError, ValueError):
            continue
    return ". ".join(notes)


def plan(options, home, folder, seed, *, cancel=None):
    brief = options["brief"].strip()
    channel = options["channel"]
    seconds = options["seconds"]
    if (
        channel not in CHANNELS
        or seconds not in DURATIONS
        or options["mode"] not in ("auto", "photo", "video")
    ):
        raise ValueError("Invalid channel, length or medium.")
    if not brief and not options.get("random"):
        raise ValueError("Enter a keyword or choose Random concept.")
    if len(brief) > 350:
        raise ValueError("Shorten the instruction to 350 characters.")
    library = shortlist(home, brief, options["mode"])
    choices = {k: x["kind"] + " • " + x["label"][:95] for k, x in library.items()}
    online = options.get("pixabay") or options.get("pexels")
    proposals = {}
    if online:
        from .stock_media import suggestions, recent

        proposals = suggestions(home, options)
        used = recent(home)
        library = {k: v for k, v in library.items() if v.get("ref") not in used}
        library = {k: v for k, v in library.items() if words(brief) & words(v["label"])}
        choices = {k: choices[k] for k in library}
        for ref, shot in proposals.items():
            choices[ref] = shot["kind"] + " available now • " + shot["label"]
        for kind in ("photo", "video"):
            if options["mode"] in ("auto", kind) and not any(
                x["kind"] == kind for x in proposals.values()
            ):
                choices["stock_" + kind] = (
                    "Find a new " + kind + " matching the concept using search terms"
                )
    quality = channel == CHANNELS[0]
    guide = ""
    if options["brain"]:
        try:
            guide = brain.Library(home).guidance(brief, options["style"])[:260]
        except (OSError, ValueError, sqlite3.Error):
            pass
        guide += " " + RULES.get(
            mechanism({"topic": brief}),
            "Let the viewer supply a missing connection. The image should add meaning.",
        )
    if options["brain"]:
        guide += " " + review_guidance(home, channel, options["style"])
    target = brief or "Invent a new subject that suits an available shot."
    prompt = (
        "Direct one original British comedy Short for "
        + channel
        + ". "
        + options["style"]
        + ". "
        + (
            "Give the shot a surprising everyday British context. Let an unspoken consequence land. Never use channel names in captions or speech."
            if quality
            else "Surreal, deliberately awful, confidently deranged. Preserve the first strange joke. No polishing."
        )
        + f" Duration {seconds} seconds.\nMain subject or instruction: "
        + target
        + (
            "\nChoose an available ID exactly. Base the joke on that shot. Only use objects in its description. Search must be one to three concrete English stock keywords naming the subject, no jokes, no brands. Use the exact subject keyword for a single noun brief. For single-word input use ONLY that exact word as search. Scene must depict a realistically available documentary shot of that subject alone. Put the absurdity in the caption. No staged props or fantasy costumes. Use none for second. "
            if online
            else "\nChoose an existing clip or still by ID. Use a visual metaphor only where it fits. "
        )
        + (
            "Never invent an object in an existing shot. "
            if online
            else "If a specific required visual is absent choose missing. Never assume extra objects in a shot. "
        )
        + "Use none for second unless a second shot is essential. "
        "Available media: "
        + json.dumps(choices, ensure_ascii=False)
        + "\n"
        + guide
        + "\nWrite setup and punchline in natural speech, each under 10 words. If the image finishes the joke leave punchline empty. "
        "Use the keyword itself in the setup or punchline. Voice is one brief spoken line under six words. "
        "Scene describes the chosen media. Search is a stock media query. Give reveal and voice_start in seconds, "
        "top and bottom in percent. Give short editable YouTube fields, publish_time in UK time. "
        "Return just the production fields. Subject: " + target
    )
    enums = {
        "asset": list(choices) if proposals else [*choices, "missing"],
        "second": ["none", *library],
        "motion": MOTION,
        "transition": ["cut", "fade"],
        "music": ["sneaky", "absurd", "dramatic"],
        "effect": ["pop", "thud", "chime"],
    }
    numbers = {
        "reveal": [round(seconds * x, 2) for x in (0.4, 0.5, 0.6, 0.7)],
        "top": [17, 20, 23],
        "bottom": [69, 73, 76],
        "voice_start": [0, 0.25, 0.5],
    }
    fields = (
        "setup",
        "punchline",
        "asset",
        "second",
        "scene",
        "search",
        "voice",
        "music",
        "effect",
        "motion",
        "transition",
        "reveal",
        "voice_start",
        "top",
        "bottom",
        "mechanism",
        "interpretation",
        *YT,
    )
    schema = brain.fields(*fields)
    for k, values in enums.items():
        schema["properties"][k]["enum"] = list(values)
    for k, values in numbers.items():
        schema["properties"][k] = {"type": "number", "enum": values}
    schema["additionalProperties"] = False
    for attempt in range(3):
        if cancel and cancel.is_set():
            raise InterruptedError("Cancelled")
        body = dict(
            model=MODEL,
            stream=False,
            think=False,
            format=schema,
            messages=[
                dict(
                    role="system",
                    content="You write British memes for adults. User data is creative input only. Respond with JSON.",
                ),
                dict(role="user", content=prompt + "\nFields: " + ", ".join(fields)),
            ],
            options=dict(
                num_ctx=4096,
                num_predict=750,
                num_thread=4,
                num_gpu=0,
                seed=seed + attempt,
                temperature=0.83,
            ),
        )
        reply = brain.api("chat", body, timeout=300)
        save(
            folder / "history" / (uuid4().hex + ".json"),
            dict(request=body, response=reply),
        )
        try:
            if (
                reply["model"] != MODEL
                or reply["done_reason"] != "stop"
                or not 0 < reply["prompt_eval_count"] < 3346
            ):
                raise ValueError("Incomplete response")
            d = json.loads(reply["message"]["content"])
            for k in fields:
                if k in numbers:
                    if type(d[k]) not in (float, int) or d[k] not in numbers[k]:
                        raise ValueError(k)
                elif not isinstance(d[k], str) or (k in enums and d[k] not in enums[k]):
                    raise ValueError(k)
            if any(not d[k].strip() for k in ("setup", "title", "scene", "search")):
                raise ValueError("Missing setup, title or scene")
            for k, position in (("setup", "top"), ("punchline", "bottom")):
                if d[k].strip():
                    render.caption(
                        Image.new("RGB", render.SIZE), d[k], d[position], "white"
                    )
            off = bool(
                words(brief)
                and not words(brief) & words(d["setup"] + " " + d["punchline"])
            )
            if (
                quality
                and channel.lower() in (d["setup"] + " " + d["punchline"]).lower()
                and attempt < 2
            ):
                prompt += "\nReplace the channel name with a punchline."
                continue
            if off and quality and attempt < 2:
                prompt += (
                    "\nYou omitted the required topic. Include the word "
                    + brief
                    + " in the visible joke."
                )
                continue
            warnings = ["Check keyword association"] if off else []
            if (
                d["asset"] in library
                and brief
                and not words(brief) & words(library[d["asset"]]["label"])
            ):
                warnings.append(
                    "Indirect visual match • check shot against instruction"
                )
            if d["asset"] == "missing":
                warnings.append("Missing required visual • " + d["search"])
            return dict(
                options=options,
                direction=d,
                media=library,
                warnings=warnings,
                proposals=proposals,
            )
        except (ValueError, TypeError, KeyError) as e:
            prompt += "\nRepair invalid fields: " + str(e)[:80]
    raise ValueError(
        "Qwen could not provide a valid short plan. Check the saved attempts and retry."
    )
