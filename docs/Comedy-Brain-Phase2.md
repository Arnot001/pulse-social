# Comedy Brain Phase 2 verification

The Windows checkout started at 8c05fa6. The test library and comparison files are separate from user projects.

## Image checks

Three original image files were imported locally. Qwen3-VL 2B on CPU transcribed the office cat, desert life ring and waiting-room skeleton captions. The first desert reading missed the bottom line. Requesting every text block recovered it. The model recognised the objects in all three scenes. Qwen3 4B produced a plausible explanation for the flood-budget joke but misread the other two, even with accurate captions. Human review is necessary. No popularity data was supplied.

All three studies were saved, edited with test ratings, searched and reopened in a temporary SQLite library. Reimporting that folder yielded three duplicates and zero additional entries. A separate migration test starts with the original five-column studies table.

## Human feedback

In a preliminary blind comparison of the third office-appraisal drafts, the reviewer rejected both. One used strained wordplay. The other echoed the setup without a meaningful reversal. Both endings were recorded as negative feedback, with separate reasons. Neither was assigned a positive rating. No other human votes were available at report time.

## Paired generation

Local Ollama qwen3:4b on CPU generated 30 topics with two sets of three drafts per topic. Both sides received the same negative-feedback guidance, blocked endings, style, duration and initial seed per topic. One side also received the three abstract test techniques below, ordered by the library. Ratings on these fixtures enable retrieval for testing only.

- Take a polite reassurance to its most morbid possible conclusion.
- Answer a routine question using an unexpected biological constraint.
- Contrast an official success claim with a spectacularly useless precaution.

The first pass produced 26 complete pairs. The last train, estate agents, online banking and breakups were rerun on both sides with a fresh common seed after three truncated replies and one failed wording check. The reruns used the tightened checks. Seeds and output are retained in each local pair file. This is a development comparison with changing filters, not a controlled measure of humour.

| Final wording check after removing word-count labels | Without retrieval | With retrieval |
| --- | ---: | ---: |
| Drafts | 90 | 90 |
| Passed | 87 | 81 |
| Overlong | 2 | 7 |
| No reversal flagged | 1 | 0 |
| Vague observation flagged | 0 | 2 |

These checks catch some surface problems. A technical pass does not establish surprise, coherence or humour. The 90 new comparisons are awaiting human review. Relative preference is separate from positive ratings. There is no evidence here that retrieval made the jokes funnier.

## Regression suite

Baseline had 496 passes and 2 skips. The final run had 505 passes and 2 skips. Both had the same four X smart cleanup log assertion failures. A Brave shutdown timeout under CPU load cleared on the idle reruns.
