# Accent library

Keep the original speaker ZIPs together in one folder. Use names such as
`TXHC.zip`, `YDCK.zip` and `YBAA.zip`. The library reads the archives directly.
Add other standard L2-ARCTIC speaker ZIPs to the same folder and restart the app
to make them available.

From the project root in Miniforge, configure the ZIP directory and your existing
OpenVoice V2 installation. Edit the first path if the ZIPs are in another folder.

```bat
conda activate accent-coach
set "ACCENT_COACH_L2_ARCTIC_DIR=%USERPROFILE%\Downloads\l2arctic_release_v5.0"
set "ACCENT_COACH_OPENVOICE_ROOT=%USERPROFILE%\Downloads\accent_voice_starter_kit\accent_voice_baseline"
set "ACCENT_COACH_OPENVOICE_PYTHON=%USERPROFILE%\miniforge3\envs\accent-voice\python.exe"
python app_2.py
```

Sign in and open **Accent Library** in the main navigation or go to
`http://127.0.0.1:7861/accent-library` (use the port printed by the app if it differs).
Pick a speaker, choose a sentence, listen to the guide, and record or upload your
own voice. Record up to 12 seconds on the Accent Library page, or upload
a 1–60 second WAV, MP3, FLAC, or Ogg file up to 10 MB. Reference audio is
used for the current conversion and held in the browser for reuse as you switch
guides. The site does not create an entry in your practice history for this tool.

Search matches words in a recorded prompt. The random button picks from all
matching prompts. When you change guide speakers, the page keeps the current
sentence if the chosen speaker recorded it. Generation uses the human guide's
timing, the speaker's additional reference clips, and the same consonant blend
as the British and ASI demos. The source guide corpus does not score your accent.

The web server needs access to the speaker ZIP folder and the configured
OpenVoice Python and checkpoint. Browser users do not need those files.
The ZIPs are data and stay outside the repository.

Human guides are from L2-ARCTIC (Zhao et al., Interspeech 2018,
DOI 10.21437/Interspeech.2018-1110), licensed CC BY-NC 4.0.
https://psi.engr.tamu.edu/l2-arctic-corpus/
