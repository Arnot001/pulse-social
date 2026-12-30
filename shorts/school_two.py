"""Comedy School 002. Independent workshops and a caption-blind local exam."""

import json
import random
import time
from pathlib import Path

from . import comedy_school as school, references, lab, brain

RULES = {
    "Misdirection": "Invite one plausible prediction. Delay a detail that makes the other reading inevitable.",
    "Double meanings": "One ordinary phrase must make sense in two contexts. Let the shot select the second.",
    "Dark humour": "Break a familiar social convention with an implied consequence. Death alone is no twist.",
    "Literal interpretation": "Act on the unintended but accurate reading of an everyday expression.",
    "Sarcasm": "Praise a specific skill that the evidence quietly disproves. Play the praise straight.",
    "Relatable situations": "Name the tiny social mistake the viewer recognises. Let the reaction exaggerate it.",
    "Absurdity": "Exaggerate one consequence of a recognisable rule. Random props cannot replace logic.",
    "Inappropriate timing": "Move a harmless remark into the one moment it would be disastrous to say it.",
    "Visual irony": "Set an expectation of scale or status that the visible evidence contradicts.",
    "Audio and caption contradictions": "Give the speaker a context that undermines their words. Keep the spoken line out of the caption.",
}
CUES = ("visual", "dialogue", "expression", "audio", "timing")
RUBRIC = {
    "Comedic payoff": 30,
    "Visual/audio association": 25,
    "Originality": 20,
    "Natural wording": 15,
    "Conciseness": 10,
}


def study(run, source, mechanism, weak, negative, fault, seed):
    """One independent practice submission. Completion never authorises progression."""
    folder = run / "workshops" / source["id"]
    folder.mkdir(parents=True, exist_ok=True)
    description = {k: source[k] for k in ("caption", *CUES)}
    spec = dict(
        source=source, mechanism=mechanism, weak=weak, negative=negative, fault=fault
    )
    path = folder / "brief.json"
    if path.exists() and school.read(path) != spec:
        raise ValueError("Workshop changed. Use a fresh folder.")
    if not path.exists():
        lab.save(path, spec)
    prompt = (
        mechanism
        + ". "
        + RULES[mechanism]
        + "\nStudy: "
        + json.dumps(description, ensure_ascii=False)
        + "\nWeak alternative: "
        + weak
        + "\nExplain the expectation, unexpected twist and unspoken implication. "
        "Identify how caption, visual, dialogue and audio work together. Mark missing information unknown. "
        "Explain why the timing matters, what is lost if one cue is removed and precisely why the "
        "weak alternative fails. One short clause each."
    )
    work = school.request(
        folder,
        "analysis",
        prompt,
        (
            "expectation",
            "twist",
            "implied",
            "interaction",
            "timing",
            "removal",
            "contrast",
        ),
        seed,
        4,
    )
    if not work:
        return False
    # Never expose a failed draft to either the interpretation or the independent writer.
    comparison = school.request(
        folder,
        "counterexample",
        "Study the mechanism: "
        + RULES[mechanism]
        + "\nEarlier Qwen failure: "
        + negative
        + "\nEditorial diagnosis: "
        + fault
        + "\nIdentify the specific missing link and how to avoid it. "
        "Do not reuse the premise or propose a caption.",
        ("missing", "avoid"),
        seed + 1,
        4,
    )
    if not comparison:
        return False
    result = folder / "submission.json"
    if not result.exists():
        lab.save(result, dict(practice=work, counterexample=comparison))
    return True


def freeze(run, old, rows):
    """Accept reviewed caption-free projections only. Refuse previously tested segments."""
    prior = [school.read(p) for p in old.glob("studies/*/reference.json")]
    prior += school.read(old / "exam/frozen-exam.json")
    held = []
    for card, cues in rows:
        if not card["complete_media"] or any(
            school.same_source(card, x) for x in prior + held
        ):
            raise ValueError("Repeated or incomplete exam source")
        if set(cues) != set(CUES) or not all(
            isinstance(v, str) and v.strip() for v in cues.values()
        ):
            raise ValueError("Use reviewed sensory fields only")
        if brain.normal(card["caption"]) in brain.normal(" ".join(cues.values())):
            raise ValueError("Original text in review cues")
        held.append(card)
    plan = [
        dict(media=cues, source=school.source_key(card), seed=62100 + i)
        for i, (card, cues) in enumerate(rows)
    ]
    path = run / "held.json"
    if path.exists():
        if school.read(path) != json.loads(json.dumps(plan)):
            raise ValueError("Use a new run for different exam material")
    else:
        lab.save(path, plan)
    return plan


def original_memory(old, cards, media):
    relevant = references.retrieve(
        "",
        "dark humour British sarcasm",
        " ".join(media[k] for k in ("visual", "dialogue", "audio", "timing")),
        rows=cards,
    )
    notes = []
    for c in relevant:
        student = school.read(old / "studies" / c["id"] / "complete.json")["student"]
        notes.append(
            dict(
                id=c["id"],
                tentative_student_rule=student["correction"]["rule"][:200],
                tentative_revision=student["critique"]["revision"][:200],
            )
        )
    return (
        "Mechanism notes: "
        + json.dumps(references.lessons(relevant), ensure_ascii=False)
        + (
            "\nYour previously saved student reasoning (not a verified quality judgement): "
            + json.dumps(notes, ensure_ascii=False)
        )
    )


# Only observed features can trigger a lesson. No words from a hidden caption.
FEATURES = {
    "Misdirection": "reveal turns suddenly daylight",
    "Relatable situations": "glance glances shocked distress distressed surprise",
    "Visual irony": "gesture gestures collapse caves contrast",
    "Audio and caption contradictions": "speaker voice says speaking protest",
    "Sarcasm": "boast confidence emphatic",
    "Inappropriate timing": "interrupt abrupt wait suddenly",
    "Dark humour": "ominous horror threatening",
    "Absurdity": "chase escape frantic",
    "Double meanings": "phrase ambiguous",
    "Literal interpretation": "command instruction",
}


def mechanism(media):
    words = references._words(" ".join(media.values()))
    matches = [
        (len(words & set(tags.split())), name) for name, tags in FEATURES.items()
    ]
    count, name = max(matches)
    return name if count else None


def examine(run, old):
    cards = [school.read(p) for p in old.glob("studies/*/reference.json")]
    for i, row in enumerate(school.read(run / "held.json"), 1):
        media = {k: row["media"][k] for k in CUES}
        folder = run / "exam" / f"{i:02}"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "blind.json"
        if path.exists():
            continue
        name = mechanism(media)
        rule = RULES.get(
            name, "Use a plausible assumption that the final beat changes."
        )
        cue = (
            "Mechanism: "
            + rule
            + (
                " Keep it specific. Find a familiar situation outside the shot. "
                "Let the reaction or sound finish it. No random objects, stock props, death as a shortcut or forced wordplay."
            )
        )
        arms = {"A": "", "B": original_memory(old, cards, media), "C": cue}
        common = (
            "Observed clip: "
            + json.dumps(media, ensure_ascii=False)
            + "\nWrite one original short British meme caption for adults. Give the footage "
            "a new meaning. Use natural speech. No description, commentary or explanation. "
        )
        responses = []
        for arm, context in arms.items():
            result = school.request(
                folder, arm, common + context, ("caption",), row["seed"], 4
            )
            if not result:
                break
            responses.append((arm, result["caption"]))
        if len(responses) != 3:
            continue
        random.SystemRandom().shuffle(responses)
        lab.save(
            folder / "key.json",
            dict(
                arms=[a for a, _ in responses],
                mechanism=name,
                flags={
                    a: school.caption_flags(s, media["visual"], [])
                    for a, s in responses
                },
            ),
        )
        lab.save(path, dict(media=media, lines=[s for _, s in responses]))
        print("Exam", i, flush=True)


def submit_review(folder, values, note="", publish=None):
    """Append human feedback. No model code calls this function."""
    folder = Path(folder)
    if (folder / "blind.json").exists():
        sample = school.read(folder / "blind.json")
        slot = values.get("slot")
        scores = values.get("scores", {})
        if type(slot) is not int or not 0 <= slot < len(sample["lines"]):
            raise ValueError("Choose a caption.")
        if set(scores) != set(RUBRIC) or any(
            type(scores[k]) is not int or not 0 <= scores[k] <= limit
            for k, limit in RUBRIC.items()
        ):
            raise ValueError("Enter a whole number in range for each criterion.")
        if publish is not None and type(publish) is not bool:
            raise ValueError("Invalid publication choice.")
        record = dict(
            slot=slot, scores=scores, total=sum(scores.values()), publish=publish
        )
    else:
        sample = latest_submission(folder)
        if values.get("decision") not in ("Approve", "Revise"):
            raise ValueError("Choose a human decision.")
        if not note.strip():
            raise ValueError("Record the reason for the decision.")
        record = dict(decision=values["decision"])
    record.update(
        source="human", note=note, date=school.stamp(), sample=school.digest(sample)
    )
    path = folder / "reviews"
    path.mkdir(exist_ok=True)
    with (path / f"{time.time_ns()}.json").open("x", encoding="utf8") as f:
        json.dump(record, f, ensure_ascii=False, indent=2)
    return record


def latest_submission(folder):
    if (folder / "revision.json").exists():
        return school.read(folder / "revision.json")
    if (folder / "resubmission.json").exists():
        return school.read(folder / "resubmission.json")
    corrected = folder / "correction.json"
    return school.read(corrected if corrected.exists() else folder / "submission.json")


def reviews(folder):
    sample = (
        school.read(folder / "blind.json")
        if (folder / "blind.json").exists()
        else latest_submission(folder)
    )
    current = {}
    for path in sorted((folder / "reviews").glob("*.json")):
        item = school.read(path)
        if item["source"] == "human" and item["sample"] == school.digest(sample):
            current[item.get("slot")] = item
    return current


def approved(run):
    folders = list((run / "workshops").glob("*/brief.json"))
    return {school.read(p)["mechanism"] for p in folders} == set(RULES) and all(
        (p.parent / "submission.json").exists()
        and reviews(p.parent).get(None, {}).get("decision") == "Approve"
        for p in folders
    )


def summary(run, group="exam"):
    paths = sorted((run / group).glob("*/blind.json"))
    observations = []
    for path in paths:
        card = school.read(path)
        for i, vote in reviews(path.parent).items():
            observations.append((path.parent, i, card["lines"][i], vote["total"]))
    total = sum(len(school.read(p)["lines"]) for p in paths)
    header = f"{len(observations)} / {total} human scores recorded."
    if (
        not total
        or len(observations) != total
        or len(paths) != len(school.read(run / "held.json"))
    ):
        return header + " Results stay hidden until every submission is marked."
    groups = {}
    rows = []
    for folder, i, line, score in observations:
        arm = school.read(folder / "key.json")["arms"][i]
        groups.setdefault(arm, []).append(score)
        rows.append((score, f"{folder.name}.{i+1}  {score}/100   {line}"))
    means = {k: sum(v) / len(v) for k, v in groups.items()}
    labels = {"A": "Standard", "B": "Existing Brain", "C": "Revised lesson"}
    result = [header, "Mean scores by approach"]
    for k in sorted(means):
        delta = f"  ({means[k]-means['A']:+.1f} vs A)" if k != "A" else ""
        result.append(f"{k}  {labels[k]}    {means[k]:.1f}/100" + delta)
    for title, extreme in [("Highest human scores", max), ("Lowest human scores", min)]:
        result.append(title)
        limit = extreme(s for s, _ in rows)
        result.extend(line for score, line in rows if score == limit)
    return "\n\n".join(result)


def correct(folder, seed):
    """Separate contrastive study from creative work to avoid copying the bad example."""
    brief = school.read(folder / "brief.json")
    example = brief["source"]
    target = folder / "correction.json"
    if target.exists():
        return True
    if not (folder / "submission.json").exists():
        return False
    rule = RULES[brief["mechanism"]]
    # Only the mechanism crosses from the source study into the independent exercise.
    prompt = (
        "Comedy mechanism: "
        + rule
        + " Invent one very short silent reaction shot. For this SAME shot write three "
        "standalone British meme setups. Each is an alternative, never the next line of "
        "a conversation. Give each a different cause, setting and character. "
        "Leave the reaction unspoken. No stage directions in captions. "
        "Then identify the weakest caption number, describe its missing link in one sentence "
        "and replace just that caption. Do not repeat the line. No grade."
    )
    work = school.request(
        folder,
        "independent",
        prompt,
        ("shot", "line1", "line2", "line3", "number", "critique", "rewrite"),
        seed,
        4,
        choices={"number": ("1", "2", "3")},
    )
    if not work:
        return False
    lines = [work[f"line{i}"] for i in range(1, 4)]
    flags = []
    for i, line in enumerate(lines):
        flags.extend(school.caption_flags(line, work["shot"], lines[:i]))
        if any(
            brain.similar(line, t)
            for t in (example["caption"], brief["weak"], brief["negative"])
        ):
            flags.append("Copied study text")
    if any(brain.similar(work["rewrite"], line) for line in lines):
        flags.append("Rewrite repeats a draft")
    initial = school.read(folder / "submission.json")["practice"]
    analysis = {
        k: initial[k]
        for k in (
            "expectation",
            "twist",
            "implied",
            "interaction",
            "timing",
            "removal",
            "contrast",
        )
    }
    lab.save(target, dict(analysis=analysis, independent=work, flags=flags))
    return True


def compare_contexts(run, cards):
    """Matched two-scene diagnostic. C is reused verbatim, not regenerated."""
    if len(cards) < 2:
        raise ValueError("Need two editorial examples.")
    for i, row in enumerate(school.read(run / "held.json")[:2], 1):
        primary = run / "exam" / f"{i:02}"
        folder = run / "contexts" / f"{i:02}"
        if (folder / "blind.json").exists() or not (primary / "blind.json").exists():
            continue
        folder.mkdir(parents=True, exist_ok=True)
        base = next(
            x
            for x in map(school.read, primary.glob("C-attempt-*.json"))
            if x["status"] == "complete"
        )
        short = [{k: c[k] for k in ("visual", "caption")} for c in cards[:2]]
        contexts = {"one": short[:1], "two": short, "explained": [cards[0]]}
        outputs = [("C", base["output"]["caption"])]
        for condition, examples in contexts.items():
            prompt = (
                base["prompt"]
                + "\nStudy only the relationship. Change the story and objects.\n"
                + json.dumps(examples, ensure_ascii=False)
            )
            response = school.request(
                folder, condition, prompt, ("caption",), row["seed"], 4
            )
            if not response:
                break
            outputs.append((condition, response["caption"]))
        if len(outputs) == 4:
            random.SystemRandom().shuffle(outputs)
            lab.save(folder / "key.json", dict(arms=[k for k, _ in outputs]))
            lab.save(
                folder / "blind.json",
                dict(media=row["media"], lines=[v for _, v in outputs]),
            )


def context_summary(run):
    paths = sorted(run.glob("contexts/*/blind.json"))
    if len(paths) != 2 or any(len(reviews(p.parent)) != 4 for p in paths):
        return "Mark all eight diagnostic entries to compare example count and length."
    scores = {}
    for p in paths:
        arms = school.read(p.parent / "key.json")["arms"]
        for slot, r in reviews(p.parent).items():
            scores.setdefault(arms[slot], []).append(r["total"])
    return "Two-scene diagnostic means (exploratory)\n" + "\n".join(
        f"{name}   {sum(scores[key])/2:.1f}/100"
        for key, name in (
            ("C", "Rule only"),
            ("one", "One short example"),
            ("two", "Two short examples"),
            ("explained", "One example with explanation"),
        )
    )


def run_workshops(run):
    """Resume immutable first submissions. A second round requires human decisions."""
    for i, p in enumerate(sorted((run / "workshops").glob("*/brief.json"))):
        spec = school.read(p)
        folder = p.parent
        if not (folder / "submission.json").exists():
            attempts = sorted(folder.glob("practice-attempt-*.json"))
            seed = (
                school.read(attempts[0])["options"]["seed"]
                if attempts
                else 51100 + i * 2
            )
            if not study(run, seed=seed, **spec):
                continue
        if correct(folder, 55000 + i):
            resubmit(folder, 56000 + 2 * i)
            revise(folder, 57000 + 10 * i)


def revise(folder, seed):
    """Repair mechanical failures only. A different answer still requires review."""
    old = latest_submission(folder)
    if (
        (folder / "revision.json").exists()
        or "new_exercise" not in old
        or not old["flags"]
    ):
        return
    work = old["new_exercise"]
    labels = [k for k in work if k not in ("shot", "number", "critique", "rewrite")]
    captions = []
    for i, label in enumerate(labels):
        line = work[label]
        if any(brain.similar(line, prev) for prev in captions):
            prompt = (
                "Write a six-word British text message that could lead to this shot: "
                + work["shot"]
                + " Use a completely different misunderstanding involving a supermarket. "
                "Do not describe the action. Give only the message."
            )
            result = school.request(
                folder, f"alternative{i}", prompt, ("caption",), seed + i, 4
            )
            if not result:
                return
            line = result["caption"]
        captions.append(line)
    prompt = (
        "Screen: "
        + work["shot"]
        + "\n"
        + json.dumps(dict(enumerate(captions, 1)), ensure_ascii=False)
        + "\nChoose the weakest line. What spoils it? Give a new setup with a DIFFERENT premise. "
        "Six words if possible. Never copy a line. No explanation in the replacement."
    )
    repair = school.request(
        folder,
        "final_edit",
        prompt,
        ("number", "critique", "rewrite"),
        seed + 4,
        4,
        choices={"number": ("1", "2", "3")},
    )
    if not repair:
        return
    flags = []
    if any(brain.similar(s, t) for i, s in enumerate(captions) for t in captions[:i]):
        flags.append("Repeated caption")
    if any(brain.similar(repair["rewrite"], s) for s in captions):
        flags.append("Rewrite repeats a draft")
    lab.save(
        folder / "revision.json",
        dict(
            analysis=old["analysis"],
            new_exercise={
                "shot": work["shot"],
                **{f"line{i}": s for i, s in enumerate(captions, 1)},
                **repair,
            },
            flags=flags,
        ),
    )


def advance(run, prior, study_id, mechanism):
    """Human decisions gate new material. Advance one selected reference at a time."""
    if not approved(run):
        raise ValueError("Each current workshop needs an explicit human approval.")
    sources = {p.parent.name: p for p in prior.glob("studies/*/reference.json")}
    if study_id not in sources or mechanism not in RULES:
        raise ValueError("Choose a prior study ID and a known mechanism.")
    if (run / "workshops" / study_id).exists():
        raise ValueError("Study already assigned.")
    source = school.read(sources[study_id])
    previous = school.read(sources[study_id].parent / "complete.json")["student"]
    # Deliberately weaken the source by explicitly stating the payoff.
    seed = int(school.digest(source)[:7], 16)
    return study(
        run,
        source,
        mechanism,
        source["payoff"],
        previous["transfer"]["caption"],
        previous["critique"]["weakness"],
        seed,
    )


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Local Comedy School 002")
    parser.add_argument(
        "action",
        choices=(
            "review",
            "practice",
            "advance",
            "exam",
            "contexts",
            "brevity",
            "status",
        ),
    )
    parser.add_argument("--run", type=Path, default=school.RUNS / "school-002")
    parser.add_argument(
        "--prior", type=Path, default=school.RUNS / "comedy-school-20261228"
    )
    parser.add_argument("--study-id")
    parser.add_argument("--mechanism", choices=list(RULES))
    args = parser.parse_args()
    run = args.run
    if (
        not run.is_dir()
        or run.resolve() == args.prior.resolve()
        or (run / "course.json").exists()
    ):
        parser.error(
            "Choose a prepared Lesson 002 directory separate from prior course data."
        )
    if args.action == "review":
        from .school_review import Review
        import tkinter as tk

        root = tk.Tk()
        root.withdraw()
        window = Review(root, run)
        window.protocol("WM_DELETE_WINDOW", root.destroy)
        root.mainloop()
    elif args.action == "status":
        print(summary(run))
        print(context_summary(run))
        print("Human approvals complete:", approved(run))
    else:
        with school.course_lock(run):
            if not school.local_model_available():
                raise RuntimeError("Local qwen3:4b required.")
            if args.action == "advance":
                advance(run, args.prior, args.study_id, args.mechanism)
                run_workshops(run)
            elif args.action == "practice":
                run_workshops(run)
            elif args.action == "brevity":
                brevity(run)
            elif args.action == "exam":
                examine(run, args.prior)
            else:
                cards = school.read(school.INTAKE.parent / "lesson004.json")
                compare_contexts(run, [cards[3], cards[1]])


# New practice footage briefs, unrelated to the sources and never exam material.
SHOTS = {
    "Misdirection": "A stadium erupts in applause. Pull back to show one person parallel parking.",
    "Double meanings": "A man solemnly places a spirit level on a birthday cake.",
    "Dark humour": "A removal firm quietly measures the front door as a pensioner blows out 100 candles.",
    "Literal interpretation": "A woman arrives with an actual brass band at her front door.",
    "Sarcasm": "A driver gets out proudly. All four wheels are outside the bay.",
    "Relatable situations": "An entire queue turns to look at one person at a checkout.",
    "Absurdity": "Three referees measure the last slice of pizza with laser equipment.",
    "Inappropriate timing": "A phone announces a new personal best in the middle of a silent vigil.",
    "Visual irony": "A gold medal is lowered over the head of a sleeping man.",
    "Audio and caption contradictions": "Someone says 'Everything is under control' over a rapidly growing chorus of alarms.",
}


def resubmit(folder, seed):
    previous = latest_submission(folder)
    if not previous["flags"] or (folder / "resubmission.json").exists():
        return
    focus = school.read(folder / "brief.json")["mechanism"]
    shot = SHOTS[focus]
    # Repeating a role across retries made it a recurring premise. Keep the
    # speaker cues distinct and reproducible without changing saved attempts.
    speakers = random.Random(seed).sample(
        "teacher neighbour friend stranger mechanic coach partner parent colleague "
        "customer manager passenger bride driver landlord waiter referee tourist".split(),
        6,
    )
    for index, roles in enumerate((speakers[:3], speakers[3:])):
        prompt = (
            RULES[focus]
            + "\nReaction clip: "
            + shot
            + "\nWrite three completely separate British meme captions. The first is a quote "
            "from a "
            + roles[0]
            + ", the second is about a "
            + roles[1]
            + ", the third is a text from a "
            + roles[2]
            + ". Each must make sense alone alongside the clip. Use a different incident "
            "for each. Stop before the reveal. Never describe the footage or repeat a phrase. "
            "Which caption needs most work? Give its number, a precise criticism, then a fresh "
            "replacement using a different cause, no explanation or brackets."
        )
        answer = school.request(
            folder,
            f"speakers{index+1}",
            prompt,
            (*roles, "number", "critique", "rewrite"),
            seed + index,
            4,
            choices={"number": ("1", "2", "3")},
        )
        if not answer:
            continue
        lines = [answer[k] for k in roles]
        flags = []
        if any(brain.similar(s, t) for i, s in enumerate(lines) for t in lines[:i]):
            flags.append("Repeated caption")
        if any(brain.similar(s, answer["rewrite"]) for s in lines):
            flags.append("Rewrite repeats a draft")
        if not flags or index == 1:
            lab.save(
                folder / "resubmission.json",
                dict(
                    analysis=previous["analysis"],
                    new_exercise={"shot": shot, **answer},
                    flags=flags,
                ),
            )
            return


def brevity_summary(run):
    paths = sorted(run.glob("brevity/*/blind.json"))
    if (
        not paths
        or len(paths) != len(school.read(run / "held.json"))
        or any(len(reviews(p.parent)) != 2 for p in paths)
    ):
        return "Mark the matched brevity pairs to see their human scores."
    totals = {"C": 0, "short": 0}
    for p in paths:
        arms = school.read(p.parent / "key.json")["arms"]
        for slot, vote in reviews(p.parent).items():
            totals[arms[slot]] += vote["total"]
    return "Brevity follow-up   " + "   ".join(
        f"{k} {v/len(paths):.1f}/100" for k, v in totals.items()
    )


def brevity(run):
    """Separate matched follow-up, preserving the first blind comparison."""
    for i, row in enumerate(school.read(run / "held.json"), 1):
        folder = run / "brevity" / f"{i:02}"
        primary = run / "exam" / folder.name
        if (folder / "blind.json").exists() or not (primary / "blind.json").exists():
            continue
        initial = next(
            r
            for r in map(school.read, primary.glob("C-attempt-*.json"))
            if r["status"] == "complete"
        )
        name = mechanism(row["media"])
        prompt = initial["prompt"] + (
            "\nFinal brief: Write only the words that trigger this reaction. "
            "Imagine an ordinary British adult speaking just BEFORE this clip. "
            "One natural sentence, at most nine words. End before the consequence."
        )
        answer = school.request(folder, "short", prompt, ("caption",), row["seed"], 4)
        if answer:
            candidates = [
                ("C", initial["output"]["caption"]),
                ("short", answer["caption"]),
            ]
            random.SystemRandom().shuffle(candidates)
            lab.save(
                folder / "key.json",
                dict(arms=[k for k, _ in candidates], mechanism=name),
            )
            lab.save(
                folder / "blind.json",
                dict(media=row["media"], lines=[v for _, v in candidates]),
            )


if __name__ == "__main__":
    main()
