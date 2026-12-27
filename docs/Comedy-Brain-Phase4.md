# Comedy Brain Phase 4 - reference collection 001

Eight user-supplied studies are stored as structured, searchable educational
knowledge in `shorts/references.py`. They are paraphrases for study, not
popularity measurements, human ratings or assets cleared to publish. No
existing SQLite tables or draft files are changed by importing this collection.

In Shorts Studio, **Comedy Brain > Established references** opens the read-only
searchable collection. **Joke Lab > Reference assist** selects at most two
relevant abstract lessons using mechanism and media-cue overlap. Type the
visible action, expression, dialogue, pauses and reveal timing into Media cues /
dialogue. Both old writers remain available; the assisted mode uses the Phase 3
editor as its starting point. The Qwen text model does not see or hear the
media: accurate descriptions are essential. Only abstract lessons and cautions
are injected, not the original caption, story or media. The existing two-line
caption workflow is unchanged; silence or a supplied spoken payoff should
not be described redundantly in captions. No model weights are trained.

## Small blind trial

```powershell
.venv\Scripts\python.exe -m shorts.lab proof\reference-v1 --phase4
```

Two novel topics, two original staged silent GIFs, six paired comparisons
(12 drafts). Both arms use qwen3:4b, identical media descriptions, editor,
frozen feedback, blocked endings and starting seeds. Only one receives retrieved
reference lessons. The GIFs are simple original proof animation, not footage
from the teaching examples. Open the same folder in Blind test and use View
source clip for context. Votes, written reasons, Neither works and separate
Would publish marks stay local and do not update the feedback library.
Do not inspect the saved arm labels until reviews finish. No automatic winner.

```powershell
.venv\Scripts\python.exe -m shorts.lab proof\reference-v1 --summary
```

This is a small exploratory comparison, not a statistically independent style
ranking. Human publication marks measure usefulness; wording tests do not
measure comedy quality. The current trial does not test automatic audiovisual
understanding or unobserved details. No private media, databases, drafts or
feedback are committed.

## Windows verification

The two-topic local Qwen3:4b trial completed 12 drafts, six blind comparisons.
No human votes were created. The generated drafts remain in the ignored proof
folder. Some produced weak or poorly grounded captions; successful generation
does not establish humour or improvement over the control. The focused suite
passed 24 checks; full suite: 513 passed, two skipped, four known X failures,
seven Tk setup errors in the combined run. Licence tests passed 29 in a fresh
process (including the seven setup errors); no licensing changes.
