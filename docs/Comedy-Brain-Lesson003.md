# Lesson 003 • Creative association and natural delivery

In Shorts Studio, open Joke Lab, describe a visible action in **Media cues / dialogue** and choose **Visual only · 003**. The topic, style, library examples and earlier drafts are excluded from the writing prompts. Existing generation buttons retain their own inputs.

**Ideas** shows the model's reaction, implication and five event connections for the current set. A through E correspond to the five choices in order. Select a caption to edit it in the existing single-caption workflow. Only explicitly using the rating control saves feedback.

## What the local writer does

1. Local Qwen 3 4B interprets the visible action, emotion and implication in a separate request before inventing situations. This makes it possible to spot a misread action in the diagnostic record.
2. Qwen proposes five everyday incidents and describes why the reaction might suit each one. A plausible connection is a writing hypothesis. It carries no vote or publication recommendation.
3. Qwen writes one caption per incident. It receives the visual description, its own ideas and transferable lessons about expectation, implication and exaggeration. The prompt encourages different voices and comic mechanisms.
4. A separate request edits the lines for British speech, consistent viewpoint and brevity. The final strings go directly to the editor. A format retry can address repeated lines, production cues or copied notes. Nothing ranks the results.

## Private study and diagnosis

The optional local file `private-references/lesson003.json` contains an `examples` list. Each entry has a visual, caption, source and teaching note. Keep the model's original and editorial rewrite as separate entries. Only the caption strings are used for local similarity checks. The transferable lessons ship with the code so the mode also works without the private file.

For a diagnostic run, pass an empty dictionary as `audit` to `shorts.association.generate`. It receives the visual, model name, event associations, first drafts, raw replies and final strings. Keep diagnostic exports in ignored local storage. The UI holds the latest set in memory. No experiment writes to the blind testing folders.

Check each caption against its visual before considering publication. A valid response can still drift from the event, repeat a premise or explain the reaction.
