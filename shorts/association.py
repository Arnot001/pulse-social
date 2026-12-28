"""Lesson 003. Independent visual associations, drafting and a copy edit."""

import json
from pathlib import Path

from . import brain
from .visual_captions import DIRECTION

MODEL = "qwen3:4b"
NOTES = Path(__file__).resolve().parents[1] / "private-references" / "lesson003.json"
KEYS = tuple(f"line{i}" for i in range(1, 6))
LESSON = (
    "An ordinary boundary crossed can imply a coming row. A silent witness can "
    "contradict an official claim. A petty breach can justify outsized outrage. "
    "An everyday risk can make an extreme precaution feel logical. "
    "Let apparent success hang just before a hidden cost hits. "
    "Transfer the relationship to a fresh situation. The picture carries the reaction."
)
DELIVERY = (
    "Use conversational British English. Keep one point of view within each caption. "
    "Prefer a precise everyday detail over a general observation. Use the shortest "
    "natural wording that preserves the trigger. No forced slang, dangling clauses, "
    "directions or explanations. Vary openings and sentence shapes. "
    "Leave the consequence for the viewer."
)


def teaching_lines():
    if not NOTES.is_file():
        return []
    notes = json.loads(NOTES.read_text(encoding="utf-8-sig"))
    return [item["caption"] for item in notes["examples"]]


def _request(prompt, keys, temperature, seed, log):
    options = dict(
        num_ctx=4096, num_predict=650, num_thread=4, num_gpu=0, temperature=temperature
    )
    if seed is not None:
        options["seed"] = seed
    body = dict(
        model=MODEL,
        stream=False,
        think=False,
        messages=[
            {
                "role": "system",
                "content": "You write short, original British reaction memes for adults. Reply in JSON.",
            },
            {
                "role": "user",
                "content": prompt + "\nJSON fields in order: " + ", ".join(keys),
            },
        ],
        format=brain.fields(*keys),
        options=options,
    )
    reply = brain.api("chat", body, timeout=300)
    count = reply.get("prompt_eval_count", 0)
    if (
        not count
        or count + options["num_predict"] >= options["num_ctx"]
        or reply.get("done_reason") == "length"
        or reply.get("model") != MODEL
    ):
        raise ValueError(
            "Incomplete or unexpected local response. Check the model and visual length."
        )
    raw = reply["message"]["content"]
    log.append(
        dict(
            prompt=prompt,
            options=options,
            tokens=count,
            raw=raw,
            messages=body["messages"],
            done=reply.get("done_reason"),
        )
    )
    data = json.loads(raw)
    if not all(isinstance(data.get(k), str) and data[k].strip() for k in keys):
        raise ValueError("Local writer returned incomplete fields. Please retry.")
    return {k: data[k] for k in keys}


def generate(visual, *, blocked=(), previous=(), seed=None, audit=None, count=5, reference_lessons=()):
    if not visual.strip():
        raise ValueError("Describe the visual in Media cues.")
    if count not in (2, 5):
        raise ValueError("Use two trial captions or five studio captions.")
    number = "two" if count == 2 else "five"
    keys = KEYS[:count]
    history = []
    if reference_lessons:
        from .references import creative_guidance
        reference_note = "\nEstablished educational mechanisms (not captions): " + creative_guidance(reference_lessons)
    else:
        reference_note = ""
    fixed = "Fixed silent reaction clip: " + json.dumps(visual, ensure_ascii=False)
    interpretation = _request(
        visual + ". Only interpret this observed action. What is the person physically "
        "doing? What emotional reaction might this action stand for? What does the "
        "action imply? Use under eight words each.",
        ["action", "reaction", "implication"],
        0.3,
        seed,
        history,
    )
    meaning = interpretation["reaction"] + " / " + interpretation["implication"]
    tags = []
    for i in range(1, count + 1):
        tags.extend((f"event{i}", f"link{i}"))
    ideas = _request(
        fixed + "\nReaction and implication: " + meaning + "\n"
        f"Invent {number} unrelated specific incidents in everyday UK life where someone "
        "would feel exactly like this. Each event is a short sentence about what just "
        "happened. Each link is a few words on why the image makes that event funny. "
        "Use different people and places. Replace weak links. Keep each field under ten words.",
        tags,
        0.75,
        seed,
        history,
    )
    ideas.update(interpretation)
    events = "\n".join(
        f"{i}. {ideas[f'event{i}']} ({ideas[f'link{i}']})" for i in range(1, count + 1)
    )
    drafts = _request(
        fixed
        + "\n"
        + LESSON
        + reference_note
        + "\nReaction: "
        + meaning
        + f"\n{number.title()} separate ideas:\n"
        + events
        + "\nWrite one original British meme caption per idea in order. Use about 9 words. "
        "Write just the situation that CAUSES this reaction. Use natural direct quotes, "
        "first person or second person. End before the reaction. No commentary. "
        "Use sarcasm, exaggeration, irony, absurdity, dark humour, misdirection, "
        "relatability or double meaning where it fits. Never describe the clip. "
        + DELIVERY
        + " Transform each event into a fresh line. Do not copy the notes.",
        keys,
        0.78,
        seed,
        history,
    )
    editing_brief = (
        f"\nCopy edit these {number} independent captions for a British audience. "
        "Read each aloud. Restore missing articles and subjects. Remove trailing commentary "
        "and forced slang. Fix pronouns, tense and grammar. Keep each premise and "
        "any wording that already sounds right. Cut anything the picture tells us. "
        + DELIVERY
        + "\nTurn any scene summaries into short conversational lines. "
        f"Return only the {number} finished captions in the same order."
    )
    edit = fixed + "\n" + "\n".join(f"{k}: {drafts[k]}" for k in keys) + editing_brief
    private_notes = [f"({ideas[f'link{i}']})".casefold() for i in range(1, count + 1)]
    avoid = [visual, *teaching_lines(), *blocked, *previous]
    for attempt in range(2):
        final = _request(
            edit, keys, 0.4, None if seed is None else seed + attempt, history
        )
        lines = [final[k] for k in keys]
        leaked = any(
            note in line.casefold() for line in lines for note in private_notes
        )
        bad = [
            keys[i]
            for i, line in enumerate(lines)
            if DIRECTION.search(line)
            or line.casefold().strip() == ideas[f"event{i+1}"].casefold().strip()
            or any(brain.similar(line, other) for other in (*avoid, *lines[:i]))
        ]
        if not bad and not leaked:
            if audit is not None:
                audit.update(
                    model=MODEL,
                    visual=visual,
                    associations=ideas,
                    drafts=drafts,
                    lines=lines,
                    calls=history,
                )
            return lines
        if leaked:
            # A copied explanation contaminates the editor input. Rebuild from
            # the model's original events without sending the notes back.
            edit = (
                "These events trigger a reaction already on screen. Never name it. Feeling: "
                + meaning
                + "\n"
                + "\n".join(f"{i}. {ideas[f'event{i}']}" for i in range(1, count + 1))
                + f"\nRewrite these events as {number} fresh personal meme captions. Stop at the trigger. "
                "No parentheses or explanations. Use a different voice for each."
                + editing_brief
            )
            continue
        edit += (
            "\nRephrase these fields to avoid repeats and stage directions: "
            + ", ".join(bad)
        )
    raise ValueError("Repeated or unsuitable caption format. Please regenerate.")
