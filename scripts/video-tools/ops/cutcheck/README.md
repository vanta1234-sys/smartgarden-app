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
