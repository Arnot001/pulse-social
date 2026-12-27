# Comedy Brain Phase 3 — quality trial

The Phase 2 writer remains the default. In Joke Lab, **Quality trial** opts
into an experimental editor prompt with more natural dialogue, concrete
situations and a logical unexpected detail. It stops prescribing a technique
for each of the three choices and does not retrieve unverified mechanisms.
It still uses human feedback when Brain is enabled, and the existing wording
and repeat-ending checks. A pass is not a humour score.

## Run the matched trial on Windows

With the existing Pulse Social environment and Ollama running locally:

```powershell
.venv\Scripts\python.exe -m shorts.lab proof\quality-v1 --phase3
```

Use a new folder, not the Phase 2 comparison directory. Ten relatable topics
produce two three-joke sets each (30 comparisons, 60 drafts). Both sides receive
the same topic, style, duration, starting seed, frozen feedback and blocked
endings. Neither receives retrieved techniques: this experiment is about
the prompt, not retrieval. Candidate placement is balanced and concealed in
the review interface. Both sides retry against the same starting seed when a
pair fails; individual generation retries may differ. The completed pair is
saved atomically. Resuming uses the frozen inputs and rejects a different
model name. It does not verify the installed model's binary/digest.

In Shorts Studio → Joke Lab → Blind test, choose that folder. Review ten
comparisons at a time. Preferences, ties, and Neither works are distinct.
Only mark **Would publish left/right** when you would genuinely publish that
draft; an unchecked box means no positive mark, not a negative rating.
Add a short reason if useful. Close the review at any time; completed votes
are saved. Reopen it for the next ten. Don't inspect the pair JSON or summary
until all reviews are complete.

```powershell
.venv\Scripts\python.exe -m shorts.lab proof\quality-v1 --summary
```

The report separates relative preferences, rejects of both drafts, and
explicit publishable marks. Phase 3 votes and notes remain in the experiment
folder and deliberately do not update the live feedback library, so an
interrupted run or later review cannot influence the test. Phase 2 review
behaviour and direct Joke Lab ratings remain supported. Direct ratings of
Quality trial drafts are stored without an assumed mechanism.

After all 30 comparisons, compare both arms' publishable counts, preference
counts and rejected pairs. Read the actual comments. Prefer the experimental
writer only if the results warrant it; repeat on genuinely new topics before
claiming a reliable improvement. Do not turn a preference into approval or
treat absent ratings as zero quality. YouTube audience results remain separate
from humour preferences. Only human-confirmed, abstract mechanisms should
be considered for a later retrieval experiment.

## Verification

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -p test_comedy_quality.py -v
```

Nine headless focused tests passed with stub model responses, and the changed
Python modules compiled. This cloud workspace has neither a running local
Ollama model nor the Windows GUI/test dependencies. Actual model performance,
Windows interface layout and the full regression suite are not yet verified.
No human votes have been fabricated and no model retraining was carried out.
