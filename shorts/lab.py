"""Run with python -m shorts.lab OUTPUT_DIRECTORY. Resume incomplete pairs."""

import json
import os
import random
import sys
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
            row["sets"] = [
                [[clean_line(line) for line in pair] for pair in side]
                for side in row["sets"]
            ]
            yield path, row


if __name__ == "__main__":
    evaluate(sys.argv[1], Library())
