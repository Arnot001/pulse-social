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

## Full Phase 4 study and review

**Comedy Brain** keeps the eight educational records from Collection 001 separate from rated studies. Context and timing in this collection are editorial interpretations and suggested staging. Exact speech, expressions and measured timings are unavailable unless explicitly documented. No source footage is included.

For your own studies, use **Delivery** for speech, expressions and timing. **Study lesson** sends the recorded observations to local Qwen and fills empty fields only. In **Lesson**, check the implied meaning, what would ruin the effect and the reusable principle. Save the study to keep edits. Do not put source punchlines in the principle.

In **Joke Lab**, enter a topic, style and optional media cues. Set duration in Edit Short. Choose **Meme concept** to draft a caption, visual, optional dialogue, timing, interpretation and mechanism. Select the current lesson checkbox to use a reviewed lesson and caution instead of automatically chosen Collection 001 lessons. Edit the fields and save locally. Open a saved concept to resume editing. Copy caption leaves the five other fields out of the clipboard. Treat all output as a draft for human review.

For 30 additional blind comparisons on ten new topics, run from the Windows checkout

```powershell
.venv\Scripts\python.exe -m shorts.lab proof\reference-v2 --phase4-full
.venv\Scripts\python.exe pulse_social_launcher.py --blind-lab proof\reference-v2
```

The new experiment uses written storyboards with shared cues for both writers. They are visible in the blind review. There are no clips to download. The two-topic animated pilot remains accessible separately in reference-v1. Each new topic has three comparisons. Both writers receive the Phase 3 quality prompt with identical media instructions, duration, frozen feedback, blocked endings and starting seed. The assisted writer also receives new creative instructions and at most two abstract lessons. The comparison measures the combined change. Assignment is balanced by topic, with retries possible. This trial tests captions for the same supplied scene. It does not compare planning notes.

Review in batches of ten. Mark each side independently if you would publish it, type a reason and choose a preference, tie or Neither works. Neither works is incompatible with a positive publication mark. Votes and reasons are stored locally in the trial folder and excluded from learning. Back up the entire folder to preserve the trial. Do not interpret technical checks or relative preferences as proof of humour.

### Full trial verification

Local Qwen3 4B generated all ten topic pairs. All 60 normalised draft texts were distinct, giving 30 unvoted comparisons. None of the topics matched earlier local comparison folders. All 16 files in the Phase 3 trial and two-topic pilot matched their pre-run hashes. The actual Windows interface generated a lesson and saved a six-field silent concept. The automated Windows check reopened an edited concept. The wording guard catches some literal multiword spoilers but cannot detect every paraphrase or verify comedic originality.

The focused checks passed 35 tests. The full Windows suite passed 526, skipped two and reproduced the four known X smart-cleanup log assertion failures. No comparison has been judged by the software.
