# Shorts Studio

Use Python 3.13 on Windows. Create a virtual environment with
`py -3.13 -m venv .venv` and install the app with
`.venv\Scripts\python.exe -m pip install -r requirements.txt`.
Open **Pulse Social.bat** from this checkout, then **Shorts Studio** in the YouTube row.
The normal licence and registration flow applies.

1. Choose a photo, enter setup and punchline, or choose a draft in Joke writer.
   Set length and reveal in seconds. The two Y values position caption centres as percentages of frame height.
2. Inspect Setup and Punchline. Portrait centre crop and caption wrapping are shared with export.
   An optional PNG appears with the punchline over a 0.2 second fade.
   Optional audio starts at zero, padded or trimmed to length.
3. To reuse a file, enter its rights and credit in Media, then keep the photo or cutout.
   Pexels search opens the browser with your keyword. Select and download the asset yourself.
   Verify the licence and context of use for every file, especially identifiable people and adult jokes.
4. Generate and edit the YouTube draft. Add required credits manually.
5. Save as a JSON project. Keep the adjacent media folder with it.
   Export saves first and renders a 1080 × 1920, 30 fps H.264 MP4. Play the result before manual publication.

Ollama is optional. The default is local qwen3:4b on CPU at 127.0.0.1:11434.
Set PULSE_OLLAMA_MODEL to another installed compatible model or PULSE_OLLAMA_GPU to a GPU layer count.
Use Comedy Brain to analyse a written meme description or enter notes manually.
Saving the same description updates its rating. The top five structures rated at least 4/5 inform future drafts.
Keep structures abstract and check generated jokes for originality. The library lives under
`%USERPROFILE%\Pulse Social\Studio`. No model training or automatic posting takes place.

For development, install pytest and run `.venv\Scripts\python.exe -m pytest -q tests/test_shorts.py`.
The video tests encode and decode real files using the FFmpeg binary in imageio-ffmpeg.

## Comedy Brain and Meme University

In **Comedy Brain**, import a PNG, JPEG or WebP file or choose **Folder** to import the immediate contents of a directory. The library copies references into a separate references folder. Identical file contents share one record. Re-encoded images may be recognised as different files. Search looks across study fields. Open a result in the dropdown, edit it and save before switching studies.

**Analyse image** checks locally installed Ollama capabilities. The Windows CPU test used qwen3-vl:2b. PULSE_VISION_MODEL sets a preferred installed vision model. When the structure is too long to reuse, the text model can refine the interpretation. Both may be wrong. Check transcriptions, reversals and mechanisms. If vision is missing, enter a scene and caption and click **Use text**. You can fill in and save all fields without Ollama. Folder import does not run AI automatically.

Use **Beats** for setup, expectation and reversal. Keep names and punchlines out of the reusable mechanism. Note rights, URL and any documented metrics under **Source**. Study files never automatically become publishing assets. The original studies table remains intact. A transaction copies its contents into the new table once.

## Joke Lab

Enter a topic and style. Turn Brain on for up to three top-rated mechanisms ranked by topic and style and for feedback guidance. Turn it off to omit that guidance. Both modes check endings against stored examples and ratings. Rate any candidate directly. A technical pass means the draft passed wording checks. It says nothing about whether someone laughed.

Select a draft to edit. Without a photo this opens Media. Choose a local rights-cleared image and click **Assemble and preview**, or reuse a shelf asset. Edit Short remains available throughout.

For a repeatable CPU comparison, save at least one reviewed 4–5 star technique, then run
`.venv\Scripts\python.exe -m shorts.lab proof\my-comparison` in the checkout.
A new run uses 30 topics and two sets per topic, with the same starting seed, guidance and blocked endings on both sides. Only retrieval changes. Interrupted runs can resume. Use a new folder after changing models, ratings or study data. Do not open the JSON before voting because it contains the answer key.

Open **Joke Lab → Blind test** and select the comparison folder. Prefer left, prefer right, tie, or reject both displayed jokes. Votes persist after each comparison. Neither works records two rejections. A preference never creates a positive rating. Use the explicit ratings in Joke Lab for absolute judgements. The requested technique is assigned by draft position and is not independently verified.
