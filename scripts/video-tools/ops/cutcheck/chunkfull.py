# Whisper (word timestamps) over every SERVER chunk wav; checks each hint cut against the real word gaps.
import ftplib, re, sys, os, json, wave
import numpy as np
from faster_whisper import WhisperModel
sys.stdout.reconfigure(encoding='utf-8')
REPO = r'C:\Users\me\Desktop\smartgarden.gr_fixed'
RUN = os.path.dirname(os.getcwd())
env = {}
for l in open(os.path.join(REPO, '.env.deploy'), encoding='utf-8'):
    m = re.match(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$', l)
    if m and not l.strip().startswith('#'): env[m.group(1)] = m.group(2).strip('"\'')
def conn():
    f = ftplib.FTP(); f.connect('185.29.24.7', 21, timeout=120); f.login(env['FTP_USER'], env['FTP_PASSWORD']); f.cwd('/video-jobs/_tts-cache'); return f
loc = os.path.join(RUN, 'prep', 'narration_work')
hs = sorted(fn[:-4] for fn in os.listdir(loc) if fn.endswith('.wav'))
model = WhisperModel('medium', device='cpu', compute_type='int8', download_root=r'C:\Users\me\smartgarden-tools\whisper\models')
out = json.load(open('chunkfull.json', encoding='utf-8')) if os.path.exists('chunkfull.json') else {}
for h in hs:
    if h in out: print('skip', h[:10]); continue
    p = 'srv_' + h + '.wav'
    hint = []
    for attempt in range(5):
        try:
            f = conn()
            with open(p, 'wb') as fh: f.retrbinary('RETR ' + h + '.wav', fh.write)
            data = []; f.retrbinary('RETR ' + h + '.cuts.json', data.append); hint = json.loads(b''.join(data))['cuts']
            break
        except Exception as e:
            print('ftp retry', h[:10], str(e)[:60], flush=True)
    try: f.quit()
    except Exception: pass
    os.system('ffmpeg -loglevel error -y -i %s -ac 1 -ar 16000 -c:a pcm_s16le _full.wav' % p)
    with wave.open('_full.wav', 'rb') as w: audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    segs, _ = model.transcribe(audio, language='el', beam_size=5, word_timestamps=True, vad_filter=False, condition_on_previous_text=False)
    words = [[round(w.start, 2), round(w.end, 2), w.word.strip()] for s in segs for w in (s.words or [])]
    out[h] = {'cuts': hint, 'words': words, 'dur': len(audio) / 16000}
    print(h[:10], 'cuts', hint, 'words', len(words), 'dur %.1f' % (len(audio) / 16000), flush=True)
    json.dump(out, open('chunkfull.json', 'w', encoding='utf-8'), ensure_ascii=False)
print('DONE')
