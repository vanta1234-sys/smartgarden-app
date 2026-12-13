import json, wave, glob, os, sys
import numpy as np
sys.stdout.reconfigure(encoding='utf-8')
d = json.load(open('chunkfull.json', encoding='utf-8'))
order = ['edb89afbed','dfb2883fe0','d0449b1e37','fd048be3e9','9925467f62','e98a8703c5','423e14cd6b','e7352b13ca','5e7bb0a452','685cdabebf','196a876715','dff72c5fa5','bf7dc0ef97','e391d83d8f']
plan = [(0,3),(4,6),(7,10),(11,14),(15,19),(20,23),(24,27),(28,31),(32,36),(37,41),(42,45),(46,48),(49,52),(53,53)]
THR = 0.01
res = {}
for pre, (a, b) in zip(order, plan):
    h = [k for k in d if k.startswith(pre)][0]
    with wave.open('srv_' + h + '.wav', 'rb') as w:
        sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    hop = int(sr * 0.01); n = len(x) // hop
    rms = np.array([np.sqrt(np.mean(x[i*hop:(i+1)*hop] ** 2)) for i in range(n)])
    for j, cut in enumerate(d[h]['cuts']):
        i = int(round(cut / 0.01))
        win = rms[max(0, i-10):i+10]  # +-100 ms around the cut
        quiet = (win < THR).all()
        # silence runs (>=100 ms) near the cut (+-3 s)
        runs = []; run = None
        lo, hi = max(0, i-300), min(n, i+300)
        for k in range(lo, hi):
            if rms[k] < THR:
                if run is None: run = k
            else:
                if run is not None and (k - run) >= 10: runs.append((run*0.01, k*0.01))
                run = None
        if run is not None and (hi - run) >= 10: runs.append((run*0.01, hi*0.01))
        near = sorted(runs, key=lambda r: abs((r[0]+r[1])/2 - cut))[:3]
        print(('OK ' if quiet else '** '), 'scenes %d-%d boundary %d|%d cut %.2f max-rms-in-+-100ms %.3f' % (a, b, a+j, a+j+1, cut, win.max()), 'runs near:', ' '.join('%.2f-%.2f' % r for r in near))
