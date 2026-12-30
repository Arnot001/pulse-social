# Full Meme Generator

Open **Pulse Social → Shorts Studio → Full Meme Generator**. Start with cat, coffee, rocket or bear, or choose Random concept. Pick the channel and duration. Voiceover needs Audio. Generate opens the first ready MP4 in the Windows default player. A batch runs sequentially. Cancel stops the render or waits for a running local model request to return.

Use **Edit** for captions, shots, audio and YouTube copy. Scene starts and track delays are measured from the beginning in seconds. Trim skips source material. Freeze holds a clip after the chosen interval. Set a source to Remove to drop it. Save & preview renders the edit. The three targeted regeneration buttons also save the current edits. Regenerate all starts a separate draft.

**Rate** records a human decision. The Ministry has a separate entertaining-failure flag. Changing a project leaves its earlier reviews on disk and clears the current decision. Comedy Brain can use recent channel-specific mechanism feedback for the selected style. No weights are updated. Export writes an MP4 and companion YouTube notes. Review the footage, rights, speech and disclosure before publishing manually.

## Local assets and data

* Start Ollama with qwen3:4b available on localhost. No model pull or paid provider runs automatically.
* The existing Studio shelf, registered originals and [offline pack](stock/README.md) supply shots. Library registers a file in place. Keep originals available for future drafts. Add transparent PNGs as overlays and tag audio by mood or effect. Windows SAPI handles optional speech. Pulse synthesises three instrumental beds and three effects locally.
* Optional Pexels fallback needs PEXELS_API_KEY in the launch environment and the online search box enabled. Only a missing shot triggers a search. Check the suggested match and [licence](https://www.pexels.com/license/). Visual matching uses file descriptions and Qwen's scene plan. It cannot verify every visible detail.
* Files opens the private project under ~/Pulse Social/Studio/productions/<channel>. Keep the whole directory together. The media folder contains project copies. History retains raw requests and replies, original.json retains direction, project.json stores the current edit and reviews contains separate human snapshots. Subscriber counts, views and uploads are manual per channel.
* When diagnosing topic drift, compare the supplied brief with the selected shot descriptions and the raw reply. Earlier coursework captions are not injected here. The director ranks local labels by topic, asks for the subject again after the inventory and retries missing keyword overlap for Goggle Toks only. This check can miss paraphrases. The Ministry preserves the first technically valid response and shows warnings.
