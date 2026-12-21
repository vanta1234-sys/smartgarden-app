# Whisper word timestamps over every LOCAL chunk wav (identical to the server ones: sizes compared) -> chunkfull.json
import os, sys, json, wave
import numpy as np
from faster_whisper import WhisperModel
sys.stdout.reconfigure(encoding='utf-8')
RUN = os.path.dirname(os.getcwd())
loc = os.path.join(RUN, 'prep', 'narration_work')
hs = sorted(fn[:-4] for fn in os.listdir(loc) if fn.endswith('.wav'))
model = WhisperModel('medium', device='cpu', compute_type='int8', download_root=r'C:\Users\me\smartgarden-tools\whisper\models')
out = json.load(open('chunkfull.json', encoding='utf-8')) if os.path.exists('chunkfull.json') else {}
for h in hs:
    if h in out: print('skip', h[:10]); continue
    p = os.path.join(loc, h + '.wav')
    cuts = json.load(open(os.path.join(loc, h + '.cuts.json')))['cuts']
    with wave.open(p, 'rb') as w:
        sr = w.getframerate(); ch = w.getnchannels()
    os.system('ffmpeg -loglevel error -y -i "%s" -ac 1 -ar 16000 -c:a pcm_s16le _full.wav' % p)
    with wave.open('_full.wav', 'rb') as w: audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    segs, _ = model.transcribe(audio, language='el', beam_size=2, word_timestamps=True, vad_filter=False, condition_on_previous_text=False)
    words = [[round(w.start, 2), round(w.end, 2), w.word.strip()] for s in segs for w in (s.words or [])]
    out[h] = {'cuts': cuts, 'words': words, 'dur': len(audio) / 16000}
    print(h[:10], 'cuts', cuts, 'words', len(words), 'dur %.1f' % (len(audio) / 16000), flush=True)
    json.dump(out, open('chunkfull.json', 'w', encoding='utf-8'), ensure_ascii=False)
print('DONE')
