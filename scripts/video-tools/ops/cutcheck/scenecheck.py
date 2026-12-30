# Per-scene audio clips (PTS domain, exactly as the finished video plays) -> energy at both edges + Whisper first/last word vs the script.
import json, os, subprocess, sys, wave, re, unicodedata
import numpy as np
from faster_whisper import WhisperModel
sys.stdout.reconfigure(encoding='utf-8')
# usage (cwd = run folder with out/durs.json): python scenecheck.py <video.mp4> <result.json> <script.json>
# Resumable: a second run skips the scenes already in result.json, as long as the video file is the same one.
video = sys.argv[1]; out = sys.argv[2]; script = sys.argv[3]
vid = '%d-%d' % (os.path.getsize(video), int(os.path.getmtime(video)))
durs = json.load(open('out/durs.json')); starts = []; t = 0.0
for d in durs: starts.append(t); t += d
sc = json.load(open(script, encoding='utf-8'))['scenes']
def norm(s):
    s = unicodedata.normalize('NFD', s.lower()); s = ''.join(c for c in s if unicodedata.category(c) != 'Mn').replace('ς', 'σ')
    return [w for w in re.sub(r'[^\w\s]', ' ', s).split() if not w.isdigit()]
def lev(a, b):
    m, n = len(a), len(b); d = [[i] + [0] * n for i in range(m + 1)]
    for j in range(n + 1): d[0][j] = j
    for i in range(1, m + 1):
        for j in range(1, n + 1): d[i][j] = min(d[i-1][j] + 1, d[i][j-1] + 1, d[i-1][j-1] + (a[i-1] != b[j-1]))
    return d[m][n]
def eq(a, b): return a == b or (len(a) >= 4 and lev(a, b) <= 1) or (len(a) >= 7 and lev(a, b) <= 2)
model = WhisperModel('medium', device='cpu', compute_type='int8', download_root=r'C:\Users\me\smartgarden-tools\whisper\models')
res = [r for r in json.load(open(out, encoding='utf-8')) if r.get('vid') == vid] if os.path.exists(out) else []
done = {r['i'] for r in res}
for i, s in enumerate(sc):
    if i in done: continue
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-ss', '%.3f' % starts[i], '-t', '%.3f' % durs[i], '-i', video, '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'pcm_s16le', '_sc.wav'], check=True)
    with wave.open('_sc.wav', 'rb') as w: a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    e0 = float(np.sqrt(np.mean(a[:1280] ** 2))); e1 = float(np.sqrt(np.mean(a[-1280:] ** 2)))   # first/last 80 ms
    segs, _ = model.transcribe(a, language='el', beam_size=5, word_timestamps=True, vad_filter=False, condition_on_previous_text=False)
    words = [(w.start, w.end, w.word.strip()) for sg in segs for w in (sg.words or [])]
    tw = [x for x in norm(' '.join(w[2] for w in words))]
    sw = norm(s['voiceover'])
    first_ok = bool(tw) and (eq(sw[0], tw[0]) or (len(tw) > 1 and eq(sw[0], tw[1])))
    last_ok = bool(tw) and (eq(sw[-1], tw[-1]) or (len(tw) > 1 and eq(sw[-1], tw[-2])))
    # strict: nothing extra before the first script word / after the last one
    extra_front = bool(tw) and not eq(sw[0], tw[0]) and (len(tw) > 1 and eq(sw[0], tw[1]))
    extra_back = bool(tw) and not eq(sw[-1], tw[-1]) and (len(tw) > 1 and eq(sw[-1], tw[-2]))
    lead = words[0][0] if words else None; tail = durs[i] - words[-1][1] if words else None
    r = dict(i=i, vid=vid, e0=round(e0, 3), e1=round(e1, 3), first_ok=first_ok, last_ok=last_ok, extra_front=extra_front, extra_back=extra_back,
             lead=lead and round(lead, 2), tail=tail and round(tail, 2), t0=' '.join(tw[:3]), t1=' '.join(tw[-3:]), s0=' '.join(sw[:3]), s1=' '.join(sw[-3:]))
    res.append(r)
    flag = (e0 > 0.03 or e1 > 0.03 or not first_ok or not last_ok or extra_front or extra_back)
    print(('** ' if flag else 'ok '), 'scene', i, 'edge-rms %.3f/%.3f' % (e0, e1), 'lead', r['lead'], 'tail', r['tail'], '| heard:', r['t0'], '...', r['t1'], '| script:', r['s0'], '...', r['s1'], flush=True)
    json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
print('DONE')
