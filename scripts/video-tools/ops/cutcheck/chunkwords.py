# Word timestamps for short excerpts of chunk wavs (the real place to put a corrected cut): finds the gap between the two real words.
# usage: python chunkwords.py <wav>:<t0>:<t1> [<wav>:<t0>:<t1> ...]   (wav = prep/narration_work/<sha1>.wav, times in seconds of that wav)
# then run quiet.py <wav> <gapStart> <gapEnd> to find the quiet spot inside the gap and write that time into <sha1>.cuts.json
import sys, wave, subprocess
import numpy as np
from faster_whisper import WhisperModel
sys.stdout.reconfigure(encoding='utf-8')
model = WhisperModel('medium', device='cpu', compute_type='int8', download_root=r'C:\Users\me\smartgarden-tools\whisper\models')
for spec in sys.argv[1:]:
    f, a, b = spec.rsplit(':', 2); a = float(a); b = float(b)
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-ss', str(a), '-t', str(b - a), '-i', f, '-ac', '1', '-ar', '16000', '-c:a', 'pcm_s16le', '_ex.wav'], check=True)
    with wave.open('_ex.wav', 'rb') as w: audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    segs, _ = model.transcribe(audio, language='el', beam_size=5, word_timestamps=True, vad_filter=False, condition_on_previous_text=False)
    print('==', f, a, b)
    print(' '.join('%s[%.2f-%.2f]' % (w.word.strip(), a + w.start, a + w.end) for s in segs for w in (s.words or [])))
