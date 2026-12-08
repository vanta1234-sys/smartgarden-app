import sys, wave
import numpy as np
# usage: quiet.py <wav> <t0> <t1>   -> prints the quietest 200 ms window centre inside [t0,t1] and a coarse RMS trace
wav, t0, t1 = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
with wave.open(wav, 'rb') as w:
    sr = w.getframerate()
    a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
hop = int(sr * 0.02)
n = len(a) // hop
rms = np.array([np.sqrt(np.mean(a[i * hop:(i + 1) * hop] ** 2)) for i in range(n)])
i0, i1 = int(t0 / 0.02), int(t1 / 0.02)
win = 10  # 200 ms
best = None
for i in range(i0, min(i1, n - win)):
    m = rms[i:i + win].mean()
    if best is None or m < best[0]:
        best = (m, i)
print('quietest 200 ms window starts %.2f centre %.2f rms %.5f' % (best[1] * 0.02, best[1] * 0.02 + 0.1, best[0]))
# runs of silence (rms below 0.01) of >= 150 ms inside the range
thr = 0.01
run = None
for i in range(i0, min(i1, n)):
    if rms[i] < thr:
        if run is None: run = i
    else:
        if run is not None and (i - run) * 0.02 >= 0.15:
            print('silence %.2f - %.2f (%.2f s) centre %.2f' % (run * 0.02, i * 0.02, (i - run) * 0.02, (run + i) / 2 * 0.02))
        run = None
