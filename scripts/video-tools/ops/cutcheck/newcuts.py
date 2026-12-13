import json, wave, sys, os
import numpy as np
sys.stdout.reconfigure(encoding='utf-8')
d = json.load(open('chunkfull.json', encoding='utf-8'))
# (chunk prefix, cut index, window [t0,t1] where the pause between the right words lies, label)
targets = [
 ('edb89afbed', 1, 38.3, 40.0, '1|2   ...και τα συχνά λάθη. | Η σύντομη απάντηση'),
 ('9925467f62', 2, 52.7, 54.0, '17|18 ...φορτίου και σχήμα. | Κλάδεμα διαμόρφωσης'),
 ('5e7bb0a452', 0, 15.2, 16.5, '32|33 ...για του χρόνου. | Το δέντρο απαντά'),
 ('5e7bb0a452', 1, 27.4, 28.7, '33|34 ...μέρος μόνο του δέντρου. | Παρενιαυτοφορία'),
 ('5e7bb0a452', 2, 49.9, 51.0, '34|35 ...για του χρόνου. | Σε χρονιά με λίγο καρπό'),
 ('5e7bb0a452', 3, 65.5, 66.6, '35|36 ...μετά την καρπόδεση. | Παλιό παραμελημένο δέντρο'),
 ('dff72c5fa5', 0, 21.3, 22.4, '46|47 ...του δάκου. | Τα συχνά λάθη'),
 ('dff72c5fa5', 1, 45.3, 46.2, '47|48 ...δέντρο σε δέντρο. | Πέμπτο, το κολόβωμα'),
 ('bf7dc0ef97', 0, 27.5, 28.6, '49|50 ...λαίμαργους. | Πόσο μπορώ να κόψω'),
]
THR = 0.03
cache = {}
new = {}
for pre, idx, t0, t1, label in targets:
    h = [k for k in d if k.startswith(pre)][0]
    if h not in cache:
        with wave.open('srv_' + h + '.wav', 'rb') as w:
            sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        hop = int(sr * 0.01); n = len(x) // hop
        cache[h] = np.array([np.sqrt(np.mean(x[i*hop:(i+1)*hop] ** 2)) for i in range(n)])
    rms = cache[h]
    i0, i1 = int(t0 / 0.01), int(t1 / 0.01)
    runs = []; run = None
    for k in range(i0, i1):
        if rms[k] < THR:
            if run is None: run = k
        else:
            if run is not None: runs.append((run, k))
            run = None
    if run is not None: runs.append((run, i1))
    if runs:
        a, b = max(runs, key=lambda r: r[1] - r[0])
        c = (a + b) / 2 * 0.01; info = 'silence %.2f-%.2f (%.2f s)' % (a * 0.01, b * 0.01, (b - a) * 0.01)
    else:
        best = min(range(i0, i1 - 15), key=lambda k: rms[k:k+15].mean()); c = (best + 7.5) * 0.01; info = 'no silence run, quietest 150 ms'
    old = d[h]['cuts'][idx]
    print(label, '| chunk', pre, 'cut', old, '->', round(c, 3), info, '| rms around new cut max %.4f' % rms[int(c/0.01)-5:int(c/0.01)+5].max())
    new.setdefault(h, list(d[h]['cuts']))[idx] = round(c, 3)
os.makedirs('../hint_new', exist_ok=True)
for h, cuts in new.items():
    json.dump({'cuts': cuts, 'checked': True}, open('../hint_new/' + h + '.cuts.json', 'w'))
    print(h[:10], cuts)
