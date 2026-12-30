# Cut check for long videos (added 2026-12-08, apple/pear video)

Why: `ops/narration_prep.py` places the scene cuts of a chunk with a noisy transcription; on 2026-12-08 two of 44 cuts were wrong (one 3 s late, one inside a comma pause
one second early). The per-scene ASR check only shows "START?/END?" flags, mostly transcriber noise. This set finds the real ones.

1. `python whisper_words.py out/<name>_base.mp4 words.json` (faster-whisper medium, word timestamps, ~0.55x realtime on 4 cores: 30 min for 17 min of audio; run detached).
2. `node align.cjs <scriptName> [runFolder]` lists boundaries where the speech crosses the cut. The Whisper timeline drifts ~+0.036 s per scene against `out/durs.json`
   (per-scene AAC files joined with `concat -c copy` compress the PTS, the sample-count decode is ~1.7 s longer at the end), so fit a line
   (Theil-Sen on firstWord-cut) and only trust outliers > ~1.2 s; most "CUT EARLY" lines are Whisper end-time fuzz.
3. For a real offender: `python chunkwords.py <chunk wav>:<t0>:<t1>` (excerpt around the cut of `prep/narration_work/<sha1>.wav`) gives the word gap in wav time,
   `python quiet.py <wav> <gapStart> <gapEnd>` the quiet spot inside it.
4. Write `hint_new/<sha1>.cuts.json` = `{"cuts":[...],"checked":true}`, `python hints_ftp.py get|put|verify <runFolder> <sha1>...`, re-render
   (`video-render.php?action=start&slug=..&mode=long&script=..`, all TTS cache hits, ~60 min with overlay), `long/post_render.cjs`, re-check the touched scenes
   (`recheck`: re-transcribe with gemini-3.6-flash through asr-check.php), then `long/yt_upload.cjs`.

## Added 2026-12-13 (olive pruning video): server wav != local wav, and a stricter check

**What went wrong:** `start.sh` -> `narration_prep.py --upload` crashed twice with an FTP `TimeoutError` while uploading cut hints; each retry regenerated the Gemini
audio of the unfinished chunks locally, but the server cache kept the audio of the earlier attempt. The hints were computed on the LOCAL wav and applied to the
SERVER wav: chunks 32-36 and 46-48 had cuts 1-2.5 s inside speech. Check first: compare `prep/narration_work/<sha1>.wav` sizes with the server file
(`/video-jobs/_tts-cache/<sha1>.wav`, FTP SIZE). Any DIFF = recompute the hints from the server file.

**Tools** (run with `C:\Users\me\smartgarden-tools\whisper\venv\Scripts\python.exe` for the ones that import faster_whisper; cwd = `<runFolder>/fix`):
- `chunkfull.py`  downloads every SERVER chunk wav + hint, Whisper word timestamps for each -> `chunkfull.json` (reconnects per chunk: the host FTP times out when idle)
- `energy.py`     RMS at every cut (+-100 ms) and the silence runs around it. A quiet cut can still sit in a COMMA pause inside the sentence, so also compare the words on both sides with the script
- `newcuts.py`    centre of the silence run (speech threshold rms 0.03) between the right two words; writes `../hint_new/<sha1>.cuts.json`; then `hints_ftp.py put|verify`
- `scenecheck.py <base.mp4> out.json <script.json>` (cwd = run folder; a second run skips scenes already in out.json for the same video file): cuts every scene's audio out of the FINISHED video by durs.json (PTS domain, what viewers hear), checks the energy at both
  edges and Whisper's first/last word against the script. No drift model needed. Whisper writes ordinals ("Τρίτο", "Έκτο") as digits: digits are dropped on both sides.
- `chunkfull_local.py` (cwd = `<runFolder>/fix`) same as chunkfull.py but reads the LOCAL `prep/narration_work` wavs (use it only after proving the sizes equal the server ones); ~1.2x realtime-per-chunk on the busy 4-core PC.
- `fixcuts.cjs [scriptName]` (cwd = run folder; needs `fix/chunkfull.json` and `prep_final.log`): DP-aligns script words with the Whisper words of each chunk, finds the real gap between the last word of scene k and the first of scene k+1, keeps a cut only if it is quiet, inside the gap and not hugging the edge of its silence run, otherwise moves it to the centre of the silence; writes `hint_new/<sha1>.cuts.json` for every changed chunk (tomato 2026-12-21: 8 of 12 chunks). CAUTION: a chunk marked "unchecked" in the prep log has NO hint on the server (the render cuts it by its own detection), so the local `.cuts.json` of such a chunk says nothing about the render: write and `put` its hint too.
- After the re-render: every scene duration must equal (hint cut span) + 0.446-0.455 s (the pad) - that proves the render used the hints exactly. Whisper-on-mp4 runs ahead by +0.00186 s per second (fit, 2026-12-21), so compare words to `T*1.00186-0.02`, never to the raw scene start.
- Re-render after `put`: do NOT rerun `start.sh` (it would overwrite the hints); call `video-render.php?action=start&slug=..&mode=long&script=..`, write the job id to the job file,
  `garlic/wait_job.cjs`, `long/post_render.cjs`.
