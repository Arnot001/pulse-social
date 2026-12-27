"""Small matched reference-assistance trial using original animated proof clips.

The text model receives the same manually described source media on both sides.
The GIFs are deliberately simple original staging, not third-party meme footage.
"""
import json
import os
from pathlib import Path
from PIL import Image, ImageDraw

EXPERIMENT = "reference-v1"
TOPICS = (
    dict(topic="A council office photocopier", style="British sarcasm", seed=2200,
         media_file="copier.gif",
         media="Silent animated clip. A photocopier repeatedly ejects sheets, building an absurdly large pile. At the last frame a red warning light appears. No speech or written text.",
         brain=0),
    dict(topic="An internet provider customer service call", style="Dark comedy", seed=2201,
         media_file="progress.gif",
         media="Silent animated clip. A progress bar steadily fills, reaches the end, pauses, then instantly resets to empty. No speech or written text.",
         brain=1),
)

def make_media(folder, name):
    p = Path(folder) / name
    if p.exists():
        return
    frames = []
    for i in range(16):
        im = Image.new("RGB", (400, 240), "#152033")
        d = ImageDraw.Draw(im)
        if name == "copier.gif":
            d.rounded_rectangle((42, 45, 187, 164), radius=8, fill="#64748b", outline="#dbeafe", width=2)
            d.rectangle((65, 66, 163, 82), fill="#0f172a")
            d.rectangle((57, 121, 178, 134), fill="#222b38")
            for n in range(i):
                y = 204 - n * 7
                d.polygon([(195,y),(340,y),(354,y+8),(209,y+8)],fill="#f8fafc",outline="#64748b")
            d.ellipse((152, 90, 165, 103), fill="#ef4444" if i >= 14 else "#22c55e")
        elif name == "progress.gif":
            d.rounded_rectangle((25,80,375,160), radius=12, fill="#0f172a", outline="#94a3b8", width=2)
            fraction = 0 if i >= 14 else min(1, i/11)
            if fraction:
                d.rounded_rectangle((37,93,37+int(326*fraction),147), radius=5, fill="#22c55e")
        else:
            raise ValueError("Unknown proof media")
        frames.append(im)
    frames[0].save(p, save_all=True, append_images=frames[1:], duration=350, loop=0)

FULL_EXPERIMENT = "reference-v2"
# Fresh written storyboards. Neither arm receives a source clip or reference text.
SCENES = (
    ("a charity raffle", "British sarcasm", "A presenter announces a mystery prize. At 5s the camera reveals the winner carrying away the folding table.", "reveal"),
    ("a loft insulation survey", "Dark comedy", "A surveyor says 'Nothing to worry about.' At 4s an assistant quietly puts on a second helmet.", "reassurance"),
    ("a brass band audition", "Adult innuendo", "Voiceover: 'A little more pressure.' Pause. At 5s a single tiny squeak comes from the enormous tuba.", "double meaning"),
    ("a self-service car wash", "Absurdity", "Silent. One brush makes a tiny movement. At 4s a wall of foam completely swallows the car.", "motion"),
    ("a village bake sale", "Deadpan", "A judge reads a list of banned ingredients. At 5s a baker looks away and slides a cake under the counter.", "awkward"),
    ("an allotment boundary dispute", "British sarcasm", "Two gardeners shake hands. A slow pan reveals a single pea plant behind a towering fence.", "exaggerated"),
    ("a lighthouse keeper's induction", "Gallows humour", "The guide says 'Someone always comes back for you.' At 5s the new keeper notices the repeated tally marks covering the door.", "waiting"),
    ("a pottery evening class", "Filthy double meanings", "Voiceover: 'Keep both hands on it.' Hold on a nervous face, then reveal an enormous lopsided clay pot.", "phrase"),
    ("a canal lock holiday", "Misdirection and reversal", "A skipper calls 'Give us a hand.' At 5s the only passenger begins a polite round of applause.", "gesture"),
    ("a museum night patrol", "Dark comedy", "The guard passes a row of statues. On the next pass one statue is facing the other way. No dialogue.", "suspicious"),
)

def full_topics():
    import random
    positions = [0, 1] * 5
    random.Random(4917).shuffle(positions)
    return [dict(topic=topic, style=style, seed=4100+i, media=media,
                 cue=cue, brain=positions[i]) for i,(topic,style,media,cue) in enumerate(SCENES)]


def evaluate(folder, library, *, full=False):
    from . import lab
    experiment = FULL_EXPERIMENT if full else EXPERIMENT
    topics = full_topics() if full else TOPICS
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    config_path = folder / "reference-config.json"
    model = os.getenv("PULSE_OLLAMA_MODEL", "qwen3:4b")
    if model != "qwen3:4b":
        raise ValueError("Phase 4 trial requires existing local qwen3:4b")
    if config_path.exists():
        config = json.loads(config_path.read_text(encoding="utf8"))
        if config["experiment"] != experiment or config["model"] != model:
            raise ValueError("Experiment or model changed")
    else:
        if any(folder.glob("pair-*.json")):
            raise ValueError("Choose a new reference experiment folder")
        config = dict(experiment=experiment, model=model, blocked=library.blocked(),
                      topics=[dict(item,
                                    guidance=library.guidance(item["topic"], item["style"]),
                                    lessons=library.reference_lessons(item["topic"], item["style"], item["media"]+" "+item.get("cue","")))
                              for item in topics])
        if any(not item["lessons"] for item in config["topics"]):
            raise ValueError("No relevant educational reference for trial")
        lab.save(config_path, config)
    if full and [(r["topic"],r["media"]) for r in config["topics"]] != [(r["topic"],r["media"]) for r in topics]:
        raise ValueError("The frozen trial has different storyboards. Choose another folder.")
    for i, item in enumerate(config["topics"]):
        if not full:
            make_media(folder, item["media_file"])
        path = folder / f"pair-{i+1:02}.json"
        if path.exists():
            row = json.loads(path.read_text(encoding="utf8"))
            if (row.get("experiment") != experiment or row.get("model") != model
                or any(row.get(k) != item.get(k) for k in ("topic", "style", "media", "media_file", "brain"))
                or len(row.get("sets", [])) != 2 or any(len(side) != 3 for side in row["sets"])):
                raise ValueError(f"Invalid reference trial pair: {path.name}")
            continue
        for retry in range(4 if full else 2):
            seed = item["seed"] + 1000 * retry
            try:
                sets = [lab.jokes(item["topic"], item["style"], 8, (),
                                  guidance=item["guidance"], blocked=config["blocked"], seed=seed,
                                  quality=True, media_context=item["media"],
                                  reference_lessons=item["lessons"] if side == item["brain"] else ())
                        for side in range(2)]
            except ValueError as exc:
                print(item["topic"], seed, exc, flush=True)
                continue
            lab.save(path, dict(item, experiment=experiment, model=model, seed=seed,
                                sets=sets, votes=[None]*3))
            print(item["topic"], "complete", flush=True)
            break
        else:
            raise ValueError(f"No complete pair for {item['topic']}; review genuine outputs before retrying")
