"""Run with python -m shorts.lab OUTPUT_DIRECTORY. Resume incomplete pairs."""

import argparse
import json
import os
import random
from pathlib import Path

from .brain import Library, STYLES, jokes, clean_line

TOPICS = (
    "call centres|office appraisals|flood defences|funerals|dating apps|dentists|"
    "the last train|football referees|garden sheds|wedding speeches|parking fines|"
    "airport security|pub quizzes|school reunions|estate agents|diet clubs|"
    "the monarchy|self checkout|mortgages|gym memberships|neighbour disputes|"
    "British weather|camping|online banking|breakups|karaoke|retirement|"
    "Christmas dinner|group chats|delivery drivers"
).split("|")


QUALITY_TOPICS = (
    "night shift handover", "the office fridge", "GP waiting rooms",
    "a Sunday roast at the in-laws", "a broken vending machine",
    "a neighbour's ring doorbell", "boxing day family visits",
    "a delayed bus in the rain", "the works Christmas do", "a flat viewing",
)
QUALITY_EXPERIMENT = "quality-v1"
REFERENCE_EXPERIMENT = "reference-v1"
REFERENCE_FULL = "reference-v2"
SCHOOL_EXPERIMENT = "comedy-school-v1"
HELD_OUT_EXPERIMENTS = (QUALITY_EXPERIMENT, REFERENCE_EXPERIMENT, REFERENCE_FULL, SCHOOL_EXPERIMENT)
BATCH_SIZE = 10


def evaluate_quality(folder, library):
    """Compare just the editor prompt; freeze inputs so later votes cannot leak in."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "quality-config.json"
    model = os.getenv("PULSE_OLLAMA_MODEL", "qwen3:4b")
    if path.exists():
        config = json.loads(path.read_text(encoding="utf8"))
        if config["experiment"] != QUALITY_EXPERIMENT or config["model"] != model:
            raise ValueError("Experiment or model changed. Use a new comparison folder.")
    else:
        if any(folder.glob("pair-*.json")):
            raise ValueError("Choose a new folder for the quality experiment.")
        order = [0, 1] * (len(QUALITY_TOPICS) // 2)
        random.Random(927).shuffle(order)
        config = dict(
            experiment=QUALITY_EXPERIMENT, model=model,
            blocked=library.blocked(), topics=[
                dict(topic=topic, style=STYLES[i % len(STYLES)], seed=1200 + i,
                     brain=order[i], guidance=library.guidance(topic, STYLES[i % len(STYLES)]))
                for i, topic in enumerate(QUALITY_TOPICS)
            ],
        )
        save(path, config)
    for i, item in enumerate(config["topics"]):
        pair_path = folder / f"pair-{i+1:02}.json"
        if pair_path.exists():
            row = json.loads(pair_path.read_text(encoding="utf8"))
            if (row.get("experiment") != QUALITY_EXPERIMENT
                or row.get("model") != model
                or any(row.get(key) != item[key] for key in ("topic", "style", "brain"))
                or not all(row.get("sets", [])) or len(row.get("sets", [])) != 2
                or any(len(side) != 3 for side in row["sets"])):
                raise ValueError(f"Invalid experiment pair: {pair_path.name}")
            continue
        for retry in range(3):
            seed = item["seed"] + retry * 1000
            try:
                sets = [
                    jokes(item["topic"], item["style"], 8, (),
                          seed=seed, blocked=config["blocked"], guidance=item["guidance"],
                          quality=side == item["brain"])
                    for side in range(2)
                ]
            except ValueError as exc:
                print(item["topic"], seed, exc, flush=True)
                continue
            save(pair_path, dict(item, experiment=QUALITY_EXPERIMENT, model=model,
                                 seed=seed, sets=sets, votes=[None] * 3))
            print(item["topic"], "complete", flush=True)
            break
        else:
            raise ValueError(f"No complete pair for {item['topic']}. Try resuming or inspect the writer.")


def review_entries(rows):
    return [
        (path, row, i, v)
        for path, row in rows
        if row.get("vote") is None
        for i, v in enumerate(row.get("votes", [None] * 3))
    ]


def review_summary(rows):
    entries = review_entries(rows)
    rated = [entry for entry in entries if entry[-1] is not None]
    wins = sum(v == row["brain"] for _, row, _, v in rated)
    ties = sum(v == "tie" for *_, v in rated)
    neither = sum(v == "neither" for *_, v in rated)
    marks = [0, 0]
    for _, row, i, _ in rated:
        approved = row.get("publishable", [[], [], []])[i]
        marks[0] += row["brain"] in approved
        marks[1] += 1 - row["brain"] in approved
    return dict(total=len(entries), reviewed=len(rated), candidate=wins,
                baseline=len(rated)-wins-ties-neither, ties=ties, neither=neither,
                candidate_publishable=marks[0], baseline_publishable=marks[1])


def evaluate(folder, library):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    model = os.getenv("PULSE_OLLAMA_MODEL", "qwen3:4b")
    order = [0, 1] * 15
    random.Random(147).shuffle(order)
    for i, topic in enumerate(TOPICS):
        path = folder / f"pair-{i+1:02}.json"
        style = STYLES[i % len(STYLES)]
        patterns = library.patterns(topic, style)
        if not patterns:
            raise ValueError("Save a reviewed 4–5 star technique first.")
        config = dict(
            topic=topic,
            style=style,
            model=model,
            seed=540 + i,
            patterns=patterns,
            brain=order[i],
        )
        row = (
            json.loads(path.read_text(encoding="utf8"))
            if path.exists()
            else dict(config, sets=[None, None], vote=None)
        )
        if any(row[k] != v for k, v in config.items() if k != "seed"):
            raise ValueError("Model or studies changed. Start a new comparison folder.")
        if all(row["sets"]):
            continue
        # Re-run both arms after a failure to keep their starting seeds paired.
        for retry in range(3):
            seed = row["seed"] + retry * 1000
            try:
                sets = [
                    jokes(
                        topic,
                        style,
                        8,
                        patterns if side == row["brain"] else (),
                        seed=seed,
                        blocked=library.blocked(),
                        guidance=library.guidance(topic, style),
                    )
                    for side in range(2)
                ]
            except (ValueError, RuntimeError) as exc:
                print(topic, seed, exc, flush=True)
                if isinstance(exc, RuntimeError):
                    raise
                continue
            save(path, dict(row, seed=seed, sets=sets))
            print(topic, "complete", flush=True)
            break
        else:
            raise ValueError(
                f"No complete pair for {topic}. Review the model output before resuming."
            )


def save(path, row):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf8")
    temp.replace(path)


def record_vote(path, row, index, value, library, *, publishable=(), note=""):
    """Each preference applies only to the two displayed drafts."""
    if value not in (0, 1, "tie", "neither"):
        raise ValueError("Unknown vote")
    publishable = sorted(set(publishable))
    if any(side not in (0, 1) for side in publishable) or (value == "neither" and publishable):
        raise ValueError("Neither works cannot mark either draft publishable.")
    if not 0 <= index < 3:
        raise ValueError("Invalid comparison index")
    if row.get("experiment") in HELD_OUT_EXPERIMENTS:
        if path.exists():
            current=json.loads(path.read_text(encoding="utf8"))
            if any(current.get(k)!=row.get(k) for k in
                   ("experiment","model","topic","seed","votes","publishable","review_notes")):
                raise ValueError("This review changed in another window. Reopen the trial before voting.")
        if row.get("votes",[None]*3)[index] is not None:
            raise ValueError("A review is already saved for this comparison.")
    if value == "neither" and library and row.get("experiment") not in HELD_OUT_EXPERIMENTS:
        for group in row["sets"]:
            library.rate(
                row["topic"], row["style"], group[index], index, "Neither works"
            )
    votes = list(row.get("votes", [None] * 3))
    votes[index] = value
    # Phase 3 evaluation feedback is held out until the experiment is complete.
    choices = list(row.get("publishable", [[], [], []]))
    choices[index] = publishable
    notes = list(row.get("review_notes", ["", "", ""]))
    notes[index] = note
    updated = dict(row, votes=votes, publishable=choices, review_notes=notes)
    save(path, updated)
    row.update(updated)


def comparisons(folder):
    for path in sorted(Path(folder).glob("pair-*.json")):
        row = json.loads(path.read_text(encoding="utf8"))
        if all(row["sets"]):
            if row.get("experiment") != SCHOOL_EXPERIMENT:
                row["sets"] = [
                    [[clean_line(line) for line in pair] for pair in side]
                    for side in row["sets"]
                ]
            yield path, row


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder")
    parser.add_argument("--phase3", action="store_true", help="Compare the experimental comedy editor prompt.")
    parser.add_argument("--phase4-full", action="store_true", help="Run 30 new blind storyboard comparisons.")
    parser.add_argument("--phase4", action="store_true", help="Compare reference assistance on original media.")
    parser.add_argument("--summary", action="store_true", help="Summarise saved votes without running Ollama.")
    args = parser.parse_args()
    if args.summary:
        print(json.dumps(review_summary(list(comparisons(args.folder))), indent=2))
    elif args.phase4 or args.phase4_full:
        from .reference_trial import evaluate as evaluate_reference
        evaluate_reference(args.folder, Library(), full=args.phase4_full)
    else:
        (evaluate_quality if args.phase3 else evaluate)(args.folder, Library())
