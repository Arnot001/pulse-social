"""Human-supplied educational reference collection 001.

These are paraphrased studies, not ratings, training data for model weights, or
assets cleared for publication. Only abstract lessons enter generation prompts.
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

def _words(text):
    return set(re.findall(r"[a-z0-9]+", text.casefold()))

def records(query=""):
    """Search the curated educational records without mixing them into ratings."""
    terms = _words(query)
    return [deepcopy(r) for r in REFERENCES
            if terms <= _words(" ".join(str(v) for v in r.values()))]

def retrieve(topic="", style="", media="", limit=2):
    """Bounded cue matching prioritises the supplied media over style and topic."""
    media_words, style_words, topic_words = map(_words, (media, style, topic))
    scored = []
    for r in REFERENCES:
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
