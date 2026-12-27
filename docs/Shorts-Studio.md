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
