"""Human-supplied educational reference collection 001.

These are paraphrased studies, not ratings, training data for model weights, or
assets cleared for publication. Studio prompts use abstract lessons. The isolated
Lesson 004 experiment uses attributed worked adaptations.
"""
import re
from copy import deepcopy

COLLECTION = "001"
RULES = (
    "Let the caption create a new context for the image, action or dialogue. "
    "The audience should infer the payoff; don't explain it. "
    "Use only described visual/audio cues, exact words and timing when supplied. "
    "Do not invent unseen or unheard details. Keep captions short and natural. "
    "Use a different subject, characters and wording from the reference. "
    "Reject weak connections, forced wordplay, generic reactions and stereotypes."
)

def _ref(n, title, caption, visual, expectation, payoff, explanation, mechanisms, lesson, avoid, cues):
    return dict(id=f"001-{n:03}", collection=COLLECTION, kind="educational_reference",
                title=title, caption=caption, visual=visual, expectation=expectation,
                payoff=payoff, explanation=explanation, mechanisms=mechanisms.split("|"),
                lesson=lesson, avoid=avoid, cues=cues.split("|"),
                source="User-provided educational description; popularity unverified",
                rights="Study only; no media supplied in this record", rating=None)

REFERENCES = (
    _ref(1, "Waiting to prank dad", "Planning to surprise a parent when they return",
         "Repeated waiting panels progress from days to an extremely long wait",
         "The planned prank will happen", "The anticipated return never happens",
         "Repetition and an extreme time jump reveal abandonment without stating it. The original relied on a racial stereotype; the transferable mechanism does not.",
         "dark humour|misdirection|escalation|repetition|implied backstory|delayed revelation|visual storytelling",
         "Build a mundane expectation, repeat the action, then use an enormous time jump to show the expectation has failed.",
         "Do not name the hidden outcome or rely on demographic stereotypes.",
         "wait|waiting|delay|clock|calendar|repeated|repetition|time|unchanged|queue"),
    _ref(2, "Explain a film badly", "Deliberately ambiguous description of a superhero's unusual ability",
         "A superhero uses a web-shooting ability",
         "The words suggest an unrelated embarrassing interpretation", "The image supplies a literal innocent meaning",
         "The same wording supports two coherent interpretations; the audience supplies the first one.",
         "double meaning|innuendo|ambiguity|misdirection|recontextualisation|audience participation",
         "Find two adult-appropriate interpretations of an accurate description. Let the image reveal the unexpected innocent one.",
         "Don't name the answer early, force a pun or involve sexualised minors.",
         "double|meaning|ambiguous|words|dialogue|phrase|literal|object|reveal"),
    _ref(3, "Adults turning a page", "A familiar tiny habit before reading",
         "An animated figure makes an exaggerated finger-licking movement",
         "A normal brief action", "An absurdly intense version of the habit",
         "The caption repurposes unrelated movement as a recognizable exaggerated habit.",
         "observational humour|relatability|exaggeration|visual analogy|recontextualisation|disproportionate behaviour",
         "Connect a small relatable habit to footage showing an extreme but recognisably similar motion.",
         "Don't narrate the visible action or over-explain the connection.",
         "motion|movement|gesture|habit|routine|repeated|excessive|exaggerated|physical|machine"),
    _ref(4, "Cardiac arrest", "A patient misunderstands a medical phrase",
         "A hospital patient raises both hands as if surrendering",
         "The phrase has a medical interpretation", "The reaction uses another meaning of arrest",
         "The context fixes the correct meaning while the gesture exposes the character's misunderstanding.",
         "literal interpretation|wordplay|double meaning|misunderstanding|dramatic irony|visual punchline",
         "Use a naturally ambiguous phrase; the context establishes one meaning and the actor's gesture demonstrates the other.",
         "Avoid obscure meanings or adding dialogue to explain the misunderstanding.",
         "word|phrase|gesture|hands|reaction|instruction|literal|sign|dialogue"),
    _ref(5, "Documentary self-recognition", "An unsettling documentary lists familiar personal habits",
         "A puppet looks around awkwardly and looks away",
         "The list describes an unusual person", "The viewer recognises their own habits",
         "The reaction supplies an implied inner thought, not a literal accusation.",
         "self-deprecation|relatability|uncomfortable recognition|reaction humour|implied dialogue|escalation",
         "List supposedly unusual traits that an ordinary person recognises in themselves; let an awkward reaction communicate recognition.",
         "Don't explicitly accuse the viewer or use traits few people have.",
         "awkward|look|expression|eyes|reaction|recognition|list|uncomfortable|relatable"),
    _ref(6, "Halloween is over", "A seasonal decoration remains after the occasion",
         "A character looks up from a newspaper suspiciously",
         "The object was harmless in its original seasonal context", "The same object becomes suspicious when that context ends",
         "The visual doesn't change; the interpretation changes. The darkest possibility is left implicit.",
         "dark humour|context reversal|delayed realisation|implied consequences|suspicion|reaction humour",
         "Establish a harmless explanation, remove the condition that made it normal, and leave the new implication unspoken.",
         "Avoid graphic imagery and spelling out the darkest possible conclusion.",
         "context|after|remains|unchanged|season|suspicious|realisation|reaction|clock"),
    _ref(7, "Unexpected celebrity hospital visitors", "A professional reassures someone about a minor problem",
         "A highly unusual celebrity visit follows the reassurance",
         "The situation is minor", "The unusual visit implies something much more serious",
         "The cultural association contradicts reassurance; a normally positive sight turns alarming.",
         "dark humour|false reassurance|contradiction|cultural knowledge|implied consequences|expectation reversal|visual storytelling",
         "Start with specific reassurance and follow with concrete, apparently positive evidence that implies the opposite.",
         "Do not explicitly announce the bad outcome or require obscure cultural knowledge.",
         "reassurance|warning|positive|contradiction|unexpected|reveal|serious|alarm|professional"),
    _ref(8, "Tropical storm named Karen", "A named weather event and a group that fears it",
         "A weather report followed by an exaggerated frightened reaction",
         "The group fears a natural hazard", "A familiar cultural association makes the group fear something else",
         "A shared name links two contexts and elevates a daily inconvenience into an exaggerated disaster.",
         "cultural references|double meaning|exaggeration|unexpected association|reaction humour|recontextualisation",
         "Connect a public phrase or headline to a familiar second cultural meaning, then show a disproportionate reaction.",
         "Don't explain known references or target a protected group.",
         "headline|name|weather|report|storm|reaction|fear|association|phrase|cultural"),
)

# Interpretations and staging notes for the existing paraphrases. Never infer
# exact dialogue, facial cues or measured timestamps from a description.
STUDY_NOTES = (
    ("Family routines make a short wait plausible.", "Time passing becomes evidence of a permanent absence.", "Repeat the same frame before the final jump.", "", ""),
    ("Film guessing games reward a second reading.", "The viewer supplies the misleading interpretation.", "Delay the identifying image until after the wording.", "", ""),
    ("A familiar reading habit anchors the comparison.", "A minor ritual has become an elaborate performance.", "Cut directly from the ordinary label to the biggest movement.", "", ""),
    ("Institutional language can carry an everyday second meaning.", "The listener believes a different authority has intervened.", "Leave a beat between the phrase and the gesture.", "A medical phrase is misunderstood; exact wording unavailable.", ""),
    ("Documentary narration usually describes someone else.", "The observer may fit the profile.", "Let recognition build before the glance.", "", "Awkward sideways glance."),
    ("A seasonal convention temporarily excuses the unusual.", "The comforting explanation has expired.", "Hold the scene steady while its context changes.", "", "Suspicious look upwards."),
    ("An exceptional visit can signal an exceptional situation.", "The reassurance is no longer credible.", "Reassure first, then reveal who arrived.", "A professional offers reassurance; exact wording unavailable.", ""),
    ("A headline can activate an unrelated shared association.", "The reaction is to the other meaning.", "Separate the headline and reaction with a hard cut.", "", "Exaggerated fear."),
)
for ref, (context, meaning, timing, dialogue, expression) in zip(REFERENCES, STUDY_NOTES, strict=True):
    ref.update(context=context, implied=meaning, timing=timing,
               dialogue=dialogue or "Not documented", expression=expression or "Not documented")

EDITOR = (
    "Think silently about what the viewer assumes BEFORE the reveal and what they infer AFTER. "
    "Start with a plausible, specific British situation. Give the visible detail a second meaning. "
    "If a voice already delivers the payoff, supply the missing premise, never subtitles. "
    "Use the expression, hesitation, cut or silence as the final beat. Let the audience join the dots. "
    "A double meaning must fit both readings; for dark humour imply the consequence. "
    "Play sarcasm straight. For absurd escalation keep the original logic intact. "
    "Transfer only the mechanism. Change the causal situation and source of surprise, not just nouns. "
    "Do not include analysis, stage directions or invented dialogue in captions. "
)

def creative_guidance(rows):
    import json
    return EDITOR + json.dumps([{"lesson": r["lesson"][:250], "avoid": r["avoid"][:180],
                                 "contrast": CONTRASTS.get(r.get("id"),"")}
                               for r in rows[:2]], ensure_ascii=False)


# Short transformations, not the original teaching captions or characters.
CONTRASTS = {
    "001-001": "A confident promise meets a visual time jump. The passage of time silently disproves it.",
    "001-002": "One accurate ambiguous line primes a risky reading. The image offers a different innocent reading.",
    "001-003": "A familiar tiny task is paired with heroic physical effort. The scale mismatch is the joke.",
    "001-004": "An ordinary phrase meets a perfectly logical physical response to its less likely meaning.",
    "001-005": "A neutral public remark becomes personal when the listener flinches. Leave the confession unstated.",
    "001-006": "A familiar excuse stops applying. The same still image suddenly suggests something worrying.",
    "001-007": "A reassuring claim meets an extraordinary precaution. Let the precaution undermine the speaker.",
    "001-008": "A harmless everyday cue shares a meaning with a bigger threat. The response fits the threat.",
}

# Enrich descriptions with observable cue categories, not assumed story details.
CUE_GROUPS = (
    ({"helmet","protective","precaution","armour"}, "warning alarm contradiction excessive"),
    ({"carrying","hauling","dragging","lifting"}, "motion physical literal gesture"),
    ({"staring","watching","gazing","glance"}, "eyes look expression waiting"),
    ({"backing","retreating","withdrawing"}, "awkward reaction movement uncomfortable"),
    ({"celebrating","cheering","stopping","freezes"}, "reaction exaggerated realisation context"),
)

def _words(text):
    return set(re.findall(r"[a-z0-9]+", text.casefold()))

def records(query="", *, rows=None):
    """Search the curated educational records without mixing them into ratings."""
    terms = _words(query)
    return [deepcopy(r) for r in (REFERENCES if rows is None else rows)
            if terms <= _words(" ".join(str(v) for v in r.values()))]

def retrieve(topic="", style="", media="", limit=2, *, rows=None):
    """Bounded cue matching prioritises the supplied media over style and topic."""
    media_words, style_words, topic_words = map(_words, (media, style, topic))
    for triggers, extra in CUE_GROUPS:
        if media_words & triggers:
            media_words.update(extra.split())
    scored = []
    for r in (REFERENCES if rows is None else rows):
        cues = _words(" ".join(r["cues"]))
        mechanisms = _words(" ".join(r["mechanisms"]))
        score = (5 * len(media_words & cues) + 3 * len(media_words & mechanisms)
                 + 2 * len(style_words & mechanisms) + len(topic_words & (cues | mechanisms)))
        if score:
            scored.append((score, r["id"], r))
    return [deepcopy(r) for _, _, r in sorted(scored, key=lambda x: (-x[0], x[1]))[:max(0, min(2, limit))]]

def lessons(rows):
    """Only bounded abstract lessons, never original captions, scenes or payoffs."""
    return [dict(id=r["id"], lesson=r["lesson"], avoid=r["avoid"]) for r in rows[:2]]
