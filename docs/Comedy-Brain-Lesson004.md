# Lesson 004 • Learning by demonstration

This is an offline experiment using local qwen3:4b. The Studio still generates five lines by default. No comparison or rating is added to the blind lab.

## Why compare these methods?

The saved Lesson 003 review contained failures at every stage. An interpretation missed a change in the action. Some associations stayed literal or substituted an unrelated object. Some drafts copied the model's explanatory notes. Across the eight visuals the editor returned 28 of 40 drafts unchanged, including four entire groups. This is a wording comparison, not a measure of humour. The usability counts supplied by ChatGPT remain editorial observations.

## Protocol

Use the five descriptions in `shorts.demonstration.VISUALS` unchanged. Each method returns two lines for each clip.

* A calls `baseline(visual, seed)`. The existing Lesson 003 interpretation, association, draft and editing steps request two items wherever the original asks for five.
* B calls `demonstrate(visual, seed)`. A single request contains six complete demonstrations followed by the test visual.
* C calls `demonstrate(visual, seed, rewrite=True)`. It starts with the same demonstration prompt on an independent seed. A second request critiques both drafts. A third rewrites both without choosing a winner.

The comparison measures the whole workflows. C does not edit B's exact output, so differences between individual lines cannot be attributed solely to critique.

## Study material and evidence

The four locally attributed Lesson 002 studies live in ignored `private-references/lesson004.json`. Supply a list of four objects with the eight string fields in `demonstration.FIELDS`. The study captions are local Qwen outputs identified as usable in an AI editorial assessment. The interpretations, weak alternatives and fault descriptions are teaching notes. Two additional studies adapt Collection 001 records 004 and 006. Their captions are editorial illustrations based on paraphrases, not quotations from the source memes.

Each record retains the submitted messages, settings, token counts, completion reason and raw replies. The worked prompt must fit the byte budget with room for chat formatting and output. Check every field against the actual submitted message and confirm that Ollama reported normal completion. This establishes delivery, not understanding.

Keep records, retries and the randomised method key in ignored local storage. Validate all arms for duplicates, copied study material and editorial labels. Retry invalid pairs without ranking the humour. Shuffle all six strings within each visual and verify the review against the final JSON fields. Keep intermediate notes out of the review.
