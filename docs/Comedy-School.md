# Meme University — Comedy School

This course uses the existing **local qwen3:4b** model, without changing its
weights. It studies complete editor-observed TikTok media (video or photo) or fully reviewed private user-recording segments, and
separately revisits Collection 001's eight established written descriptions.
No browsing, downloading, posting, paid API, rating or automatic judgement is
performed by the runner. Partial or unobserved audio-dependent memes do not
enter lessons.

## Source intake

Put one UTF-8 JSON object per source in the ignored
`private-references/comedy-school/` directory. Required fields:

- `id`, `source_url` (original public TikTok /video/ or /photo/ link), `creator`
- Alternatively, `source_kind: user_recording`, exact `library_file_id`,
  `source_file`, `approx_window_seconds: [start, end]`, and empty
  `source_url` when the original post is unknown. Do not claim an original
  creator or URL; private recording references are timestamped segments.
- `caption`, `dialogue`, `visual`, `timing`, `expression`, `audio`
- `expectation`, `payoff`, `explanation`, `avoid`, `lesson`, `original_example`
- `mechanisms` and `cues` (non-empty arrays of text), `observation_notes`
- `media_type` = "video" or "photo"; `complete_video` and `complete_media`
  are booleans. For a fully observed photo use false/true. For video both
  match. If audio is essential but unobserved, mark video incomplete.
  Use "Not observed" for missing details, never guess dialogue or timing.

All files remain local. Read-only **Established references (study only)**
in Meme University searches complete records and displays original analysis
and, when available, separately labeled unreviewed student notes. Opt-in
Reference assist retrieves at most two relevant abstract mechanisms; existing
human ratings, publication marks and candidate drafts are never modified.

A new independently observed holdout may be supplied in the ignored
`private-references/comedy-school-exam.json`, as an array (1–12) with
id, caption, dialogue, visual, expression, audio, timing, source provenance, and optional expected_interpretation and mechanism. Keep held-out sources (including overlapping recording windows) out of the study folder. The full course requires 80 complete teaching references and 20 independently observed holdouts; written scenarios are only a fallback for a pilot.

## Run on Windows

From the existing checkout in PowerShell:

```powershell
Set-Location "$HOME\Documents\ChatGPT\Pulse social"
.\.venv\Scripts\python.exe -m shorts.comedy_school --run proof/comedy-school-20261228 --status
.\.venv\Scripts\python.exe -m shorts.comedy_school --run proof/comedy-school-20261228 --hours 24 --threads 1
```

The runner processes new references as they arrive (80 distinct observed teaching references plus the eight earlier examples). There are five genuinely
different tasks per reference: first interpretation without the answer,
comparison against the editorial worked solution, original transfer,
self-criticism and rewrite. It has a fixed wall-clock budget, a single
worker, CPU-only inference, and reserves up to 90 minutes for the exam. When
there is nothing new to study, it waits for intake rather than repeating
prompts. The course may finish early if all 80 teaching references plus the old
examples are completed. An initial bounded test can be launched with
`--pilot --threads 1`; it completes only the first fully observed new
reference, preserving its outputs for the later full day.

The private run folder holds immutable per-attempt records including
complete prompts, raw model responses (including malformed results), and
finished checkpoints. A process-level lock prevents concurrent workers
using the same run. To pause between model calls, create `pause.flag` in
the exact run folder; remove that flag to resume. It does not interrupt a
call in progress or extend the original wall-clock deadline. If the worker
is interrupted, rerun the same command with the same folder; completed
stages are reused and its deadline does not reset. Each stage gets up to two
attempts. The status command and status.json report actual counts; legacy
examples, completed photo/video studies, and partial references are distinct.

The exam freezes its held-out descriptions, offers the same caption, dialogue, visual, expression, audio and timing to each interpretation arm, and then tests original caption generation separately without the original caption. It uses matched random seeds and
randomised side assignment for unassisted vs lesson-memory prompt contexts.
It tests transfer of mechanisms using the same unchanged model, not model
fine-tuning. Every interpretation and original caption is saved verbatim.
Mechanical word-count, repetition and explanation flags are diagnostics,
not human scores or winners. Once paired outputs are saved, open the
existing **Blind test** in Joke Lab and select the run's `exam` directory.
Votes and written reasons are local and independent of publication marks;
"Neither works" is preserved and the runner never votes.

The quantity of examples or passing software tests cannot establish
improvement in comedy. The actual exam and human review are the evidence.
