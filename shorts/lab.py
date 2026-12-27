"""Run with python -m shorts.lab OUTPUT_DIRECTORY. Resume incomplete pairs."""

import json
import os
import random
import sys
from pathlib import Path

from .brain import Library, STYLES, jokes

TOPICS = (
    "call centres|office appraisals|flood defences|funerals|dating apps|dentists|"
    "the last train|football referees|garden sheds|wedding speeches|parking fines|"
    "airport security|pub quizzes|school reunions|estate agents|diet clubs|"
    "the monarchy|self checkout|mortgages|gym memberships|neighbour disputes|"
    "British weather|camping|online banking|breakups|karaoke|retirement|"
    "Christmas dinner|group chats|delivery drivers"
).split("|")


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
        if any(row[k] != v for k, v in config.items()):
            raise ValueError("Model or studies changed. Start a new comparison folder.")
        for side in range(2):
            if row["sets"][side]:
                continue
            try:
                row["sets"][side] = jokes(
                    topic,
                    style,
                    8,
                    patterns if side == row["brain"] else (),
                    seed=row["seed"],
                    blocked=library.blocked(),
                    guidance=library.guidance(topic, style),
                )
            except (ValueError, RuntimeError) as exc:
                print(topic, side, exc, flush=True)
                continue
            save(path, row)
            print(topic, side, "complete", flush=True)


def save(path, row):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf8")
    temp.replace(path)


def record_vote(path, row, index, value, library):
    """Each preference applies only to the two displayed drafts."""
    if value not in (0, 1, "tie", "neither"):
        raise ValueError("Unknown vote")
    if value == "neither" and library:
        for group in row["sets"]:
            library.rate(
                row["topic"], row["style"], group[index], index, "Neither works"
            )
    votes = list(row.get("votes", [None] * 3))
    votes[index] = value
    save(path, dict(row, votes=votes))
    row["votes"] = votes


def comparisons(folder):
    for path in sorted(Path(folder).glob("pair-*.json")):
        row = json.loads(path.read_text(encoding="utf8"))
        if all(row["sets"]):
            yield path, row


if __name__ == "__main__":
    evaluate(sys.argv[1], Library())
