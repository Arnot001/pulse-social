"""Lesson 002. A separate educational resource, never a rating or trial."""

import hashlib
import json
import os
import re

from . import brain, references

LESSON = (
    "002 | Caption and visual\n"
    "1. Give the viewer a context. The visual contributes a different fact.\n"
    "2. Identify the feeling in the action and transfer it to a different familiar situation.\n"
    "3. Leave the link unspoken. End before the consequence or explanation.\n"
    "4. Set up an expectation the visible result overturns. An optional voice can reverse it again.\n"
    "5. Choose one everyday detail someone recognises instantly.\n"
    "6. Exaggerate a consequence that follows logically. Randomness alone is not a twist.\n"
    "7. Consider the visible action, emotion, implication, alternative settings, likely assumption, withheld detail and surprise before writing.\n"
    "8. Keep timing, camera directions and interpretation out of captions and dialogue."
)

DIRECTION = re.compile(
    r"\b(?:camera (?:pans?|zooms?|cuts?)|cut to|zoom (?:in|out)|the scene changes|"
    r"at (?:\d+|one|two|three|four|five|six|seven|eight) seconds?|voiceover:|caption:)\b",
    re.I,
)


def visual_cues(visual, topic="", seed=None):
    """Obtain compact semantic cues for retrieval, separate from the captions."""
    prompt = (
        "Tag this visual for a British reaction meme. Give the observed action, the likely emotion, "
        "the unspoken implication and the detail the caption must withhold. Suggest five different everyday "
        "triggers for the same response, each a concrete event, not a caption. No analysis or dialogue. "
        "Include this theme where useful: " + topic + " Visual: " + json.dumps(visual)
    )
    return brain.ask(
        prompt,
        brain.fields(
            "action",
            "emotion",
            "implication",
            "withhold",
            "event1",
            "event2",
            "event3",
            "event4",
            "event5",
        ),
        seed=seed,
        context=4096,
    )


def instructions(visual, style, contexts, guidance="", rows=None, cues=None):
    if not visual.strip():
        raise ValueError("Enter a visual description in Media cues.")
    cues = cues or {}
    meaning = " ".join(cues.get(k, "") for k in ("emotion", "implication"))
    if rows is None:
        rows = references.lessons(
            references.retrieve(" ".join(contexts), style, visual + " " + meaning)
        )
    examples = []
    for row in rows[:2]:
        item = dict(
            lesson=row["lesson"],
            avoid=row["avoid"],
            contrast=references.CONTRASTS.get(row.get("id"), ""),
        )
        # A content-specific receipt after each example verifies actual delivery.
        item["receipt"] = hashlib.sha256(json.dumps(item).encode()).hexdigest()[:6]
        examples.append(item)
    keys = [f"line{i+1}" for i in range(len(contexts))]
    prompt = (
        "Write original short British meme captions for adults. "
        + style
        + ".\n"
        + LESSON
        + "\nStudy these abstract worked contrasts. Do not borrow their stories:\n"
        + json.dumps(examples, ensure_ascii=False)
        + "\nThe fixed visual is already on screen: "
        + json.dumps(visual, ensure_ascii=False)
        + "\nReaction cue: "
        + meaning
        + ". Leave the reaction itself unsaid. "
        + "\nWrite a reaction meme. The photograph is the entire punchline. "
        "For each brief below capture ONLY its triggering event as a short British caption. "
        "Do not mention the visible action, object or emotion. Keep the facts. "
        "Write in a human voice. Convert each situation into a fresh line somebody would "
        "actually say or text just BEFORE this reaction. Give us their words, not a summary of who does what. "
        "Use first or second person, natural contractions, full grammar and specific British details. "
        "Aim for one sentence of about 10 words. End on the trigger, without explaining the reaction. "
        "No speaker labels or stage directions. "
        + "\nEditing cautions: "
        + guidance
        + "\nReturn JSON. In receipts copy the receipt codes in order separated by spaces. "
        "The other fields each contain just a finished one-line caption. No analysis. "
        "Invent a specific thing someone says for EACH topic, in order. Never copy the notes.\n"
        + "\n".join(f"{key} topic = {note}" for key, note in zip(keys, contexts))
    )
    return prompt, keys, examples


def generate(
    visual,
    style,
    contexts,
    *,
    guidance="",
    blocked=(),
    previous=(),
    rows=None,
    seed=None,
    audit=None,
    exclusions="",
    topic="",
    cues=None,
):
    if not visual.strip():
        raise ValueError("Describe the visual in Media cues.")
    cues = cues or visual_cues(visual, topic, seed)
    if not contexts:
        contexts = [cues[f"event{i}"] for i in range(1, 6)]
    prompt, keys, examples = instructions(visual, style, contexts, guidance, rows, cues)
    if exclusions:
        prompt += "\nExcluded topics: " + exclusions
    model = os.getenv("PULSE_OLLAMA_MODEL", "qwen3:4b")
    for attempt in range(3):
        options = {
            "num_gpu": 0,
            "num_ctx": 4096,
            "num_predict": 480,
            "temperature": 0.7,
            "num_thread": 4,
        }
        if seed is not None:
            options["seed"] = seed + attempt
        body = dict(
            model=model,
            stream=False,
            think=False,
            format=brain.fields("receipts", *keys),
            prompt=prompt,
            options=options,
        )
        reply = brain.api("generate", body, timeout=300)
        count = reply.get("prompt_eval_count", 0)
        if (
            not count
            or count + options["num_predict"] >= options["num_ctx"]
            or reply.get("done_reason") == "length"
        ):
            raise ValueError(
                "Incomplete local prompt or response. Shorten the media notes and retry."
            )
        data = json.loads(reply["response"])
        receipts = re.findall("[a-f0-9]{6}", data["receipts"].lower())
        if examples and receipts != [ex["receipt"] for ex in examples]:
            prompt += " Copy every six-character receipt exactly."
            continue
        lines = [data[k].strip() for k in keys]
        if all(
            line
            and not DIRECTION.search(line)
            and line.casefold().strip(" .!?") != contexts[i].casefold().strip(" .!?")
            and not brain.similar(line, visual)
            and not any(
                brain.similar(line, other)
                for other in (*blocked, *previous, *lines[:i])
            )
            for i, line in enumerate(lines)
        ):
            if audit is not None:
                audit.update(
                    cues=cues,
                    model=model,
                    prompt=prompt,
                    request_options=options,
                    prompt_tokens=count,
                    output_tokens=reply.get("eval_count"),
                    examples=examples,
                    raw_response=reply["response"],
                )
            return lines
        prompt += " Use distinct premises and no production instructions."
    raise ValueError(
        "Could not verify the examples or obtain distinct captions. Please retry."
    )
