"""Lesson 004. Private visual-only comparison, independent of voting and the UI."""

import json
import re
from . import association, brain, references

VISUALS = (
    "A man sitting calmly while everyone around him argues.",
    "Someone sprinting towards a closing lift.",
    "A person looking delighted before reading a letter.",
    "Someone discreetly hiding behind a curtain.",
    "A man staring at an enormous pile of paperwork.",
)


def baseline(visual, seed):
    record = {}
    association.generate(visual, seed=seed, audit=record, count=2)
    return record


FIELDS = (
    "source",
    "visual",
    "caption",
    "expectation",
    "payoff",
    "why",
    "weak",
    "fault",
)


def examples():
    """Local editorial studies plus adaptations of two paraphrased references."""
    path = association.NOTES.with_name("lesson004.json")
    cards = json.loads(path.read_text(encoding="utf-8-sig"))
    if len(cards) != 4:
        raise ValueError("Supply all four private Lesson 002 studies.")
    studies = {r["id"]: r for r in references.REFERENCES}
    for key, caption, weak, fault in (
        (
            "001-004",
            "The nurse said I was under cardiac arrest.",
            "I put my hands up because I thought it was the police.",
            "Spells out the misunderstanding.",
        ),
        (
            "001-006",
            "It's February and next door's Halloween dummy is still there.",
            "I think that might be a body.",
            "Gives away the inference.",
        ),
    ):
        ref = studies[key]
        cards.append(
            dict(
                source=f"Collection {key}, editorial adaptation",
                visual=ref["visual"],
                caption=caption,
                expectation=ref["expectation"],
                payoff=ref["payoff"],
                why=ref["explanation"],
                weak=weak,
                fault=fault,
            )
        )
    for card in cards:
        if any(not card.get(k, "").strip() for k in FIELDS):
            raise ValueError("Incomplete demonstration.")
    return cards


def worked_prompt(visual, cards):
    lessons = "\n\n".join("\n".join(f"{k}: {c[k]}" for k in FIELDS) for c in cards)
    return (
        "Compare each good caption to its weak alternative.\n\n"
        + lessons
        + "\n\nNEW SILENT CLIP: "
        + visual
        + "\nWrite TWO original captions in different everyday British settings. "
        "Give a specific trigger in natural speech. Let the clip deliver the punchline. "
        "No borrowed stories, noun swaps, stage directions, narration or explanations."
    )


def _terms(text):
    return set(re.findall(r"[a-z]{4,}", text.casefold())) - {
        "that",
        "this",
        "when",
        "your",
        "have",
        "been",
        "what",
        "with",
        "just",
        "they",
        "from",
        "there",
        "about",
        "into",
        "then",
        "like",
        "before",
    }


def check_originality(lines, cards, visual):
    """Catch reused worked notes, shared example props and reordered duplicates."""
    terms = [_terms(line) - _terms(visual) for line in lines]
    for i, line in enumerate(lines):
        if re.search(r"\b(?:edit|critique|rewrite|caption)\s*:", line, re.I):
            raise ValueError("Editorial label in caption")
        for card in cards:
            if any(brain.similar(line, card[k]) for k in FIELDS[1:]):
                raise ValueError("Copied demonstration text")
            props = _terms(card["caption"] + " " + card["visual"])
            if len(terms[i] & props) >= 2:
                raise ValueError("Repeated demonstration details")
    shared = terms[0] & terms[1]
    if brain.similar(*lines) or (
        len(shared) >= 3 and len(shared) >= 0.75 * len(terms[0] | terms[1])
    ):
        raise ValueError("Duplicated caption")


def demonstrate(visual, seed, *, rewrite=False, audit=None):
    cards = examples()
    prompt = worked_prompt(visual, cards)
    # Qwen uses byte-level BPE. Allow a further 256 tokens for system text,
    # field names and chat framing, independently of Ollama's reported count.
    if len(prompt.encode("utf-8")) + 256 + 650 >= 4096:
        raise ValueError("Demonstrations exceed the conservative context budget.")
    calls = []
    if audit is not None:
        audit.update(model=association.MODEL, visual=visual, calls=calls)
    keys = association.KEYS[:2]
    drafts = association._request(prompt, keys, 0.78, seed, calls)
    if calls[0]["done"] != "stop":
        raise ValueError("Incomplete demonstration request")
    final = drafts
    if rewrite:
        brief = (
            "Silent clip: "
            + visual
            + "\nDrafts: "
            + json.dumps(drafts, ensure_ascii=False)
            + "\nFor each draft identify the single biggest obstacle to the audience "
            "getting the joke. Test what the picture adds, whether the setup makes sense "
            "and whether someone would actually say it. Give one short specific edit "
            "per draft. Do not rate, rank or choose between them."
        )
        notes = association._request(brief, ("edit1", "edit2"), 0.35, seed, calls)
        final = association._request(
            "Silent clip: "
            + visual
            + "\n"
            + "\n".join(
                f"{i}. {drafts[f'line{i}']} — Edit: {notes[f'edit{i}']}" for i in (1, 2)
            )
            + "\nRewrite BOTH as short British meme captions. Apply the edits silently. "
            "Keep each line natural, specific and self-contained. Leave the payoff to "
            "the image. No explanation, critique or description of the action.",
            keys,
            0.55,
            seed,
            calls,
        )
    lines = [final[k] for k in keys]
    check_originality(lines, cards, visual)
    return dict(model=association.MODEL, visual=visual, calls=calls, lines=lines)
