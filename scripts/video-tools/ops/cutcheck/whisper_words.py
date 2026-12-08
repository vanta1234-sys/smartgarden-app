import json, os, subprocess, sys, wave
import numpy as np
from faster_whisper import WhisperModel
sys.stdout.reconfigure(encoding='utf-8')
video, out_file = sys.argv[1:3]
wav = out_file + '.wav'
subprocess.run(['ffmpeg','-loglevel','error','-y','-i',video,'-vn','-ac','1','-ar','16000','-c:a','pcm_s16le',wav],check=True)
with wave.open(wav,'rb') as w:
    audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)/32768.0
model = WhisperModel('medium', device='cpu', compute_type='int8', download_root=r'C:\Users\me\smartgarden-tools\whisper\models')
segs,_ = model.transcribe(audio, language='el', beam_size=5, word_timestamps=True, vad_filter=False, condition_on_previous_text=False)
words=[]
for s in segs:
    for w in (s.words or []):
        words.append([round(w.start,2), round(w.end,2), w.word.strip()])
    print(round(s.end,1), flush=True)
json.dump(words, open(out_file,'w',encoding='utf-8'), ensure_ascii=False)
print('DONE', len(words))
