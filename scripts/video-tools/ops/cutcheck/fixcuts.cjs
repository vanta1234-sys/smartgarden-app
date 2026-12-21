// For every chunk: DP-align the script tokens of its scenes with the Whisper words of the chunk wav (wav time), find the real gap
// between the last word of scene k and the first word of scene k+1, and put the cut in the centre of the longest silence of that gap.
// usage (cwd = run folder): node fixcuts.cjs [scriptName]   reads fix/chunkfull.json, prep/narration_work/*.wav, prep_final.log
const fs = require('fs');
const script = process.argv[2] || 'tomato-long';
const sc = JSON.parse(fs.readFileSync('C:/Users/me/Desktop/smartgarden.gr_fixed/public/video-scripts/' + script + '.json', 'utf8')).scenes;
const cf = JSON.parse(fs.readFileSync('fix/chunkfull.json', 'utf8'));
const log = fs.readFileSync('prep_final.log', 'utf8');
const chunks = [...log.matchAll(/chunk (\d+) - (\d+) ([0-9a-f]{10})/g)].map(m => ({ a: +m[1], b: +m[2], pre: m[3] }));
const norm = (s) => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/ς/g, 'σ').replace(/[^\p{L}\p{N}\s]/gu, ' ').split(/\s+/).filter(Boolean).filter(w => !/^\d+$/.test(w));
const lev = (a, b) => { const m = a.length, n = b.length; const d = Array.from({ length: m + 1 }, (_, i) => [i]); for (let j = 1; j <= n; j++) d[0][j] = j; for (let i = 1; i <= m; i++) for (let j = 1; j <= n; j++) d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] !== b[j - 1])); return d[m][n]; };
const sim = (a, b) => { if (a === b) return 3; const L = Math.max(a.length, b.length); const e = lev(a, b); if (L >= 4 && e <= 1) return 2; if (L >= 7 && e <= 2) return 2; if (L >= 5 && e / L <= 0.4) return 1; return -2; };
function readWav(p) { const b = fs.readFileSync(p); const sr = b.readUInt32LE(24); let o = 12; while (o < b.length - 8) { const id = b.toString('ascii', o, o + 4), sz = b.readUInt32LE(o + 4); if (id === 'data') { const n = Math.min(sz, b.length - o - 8) / 2; const x = new Float32Array(n); for (let i = 0; i < n; i++) x[i] = b.readInt16LE(o + 8 + 2 * i) / 32768; return { x, sr }; } o += 8 + sz + (sz & 1); } throw new Error('no data chunk'); }
const out = {};
for (const ch of chunks) {
  const h = Object.keys(cf).find(k => k.startsWith(ch.pre)); if (!h) { console.log('chunk', ch.pre, 'missing in chunkfull.json'); continue; }
  const W = []; cf[h].words.forEach(([a, e, w]) => norm(w).forEach(t => W.push({ t, a, e })));
  const S = []; for (let i = ch.a; i <= ch.b; i++) norm(sc[i].voiceover).forEach(t => S.push({ t, i }));
  const n = S.length, m = W.length, GAP = -1;
  const D = Array.from({ length: n + 1 }, () => new Float32Array(m + 1)); const P = Array.from({ length: n + 1 }, () => new Int8Array(m + 1));
  for (let i = 1; i <= n; i++) { D[i][0] = i * GAP; P[i][0] = 1; } for (let j = 1; j <= m; j++) { D[0][j] = j * GAP; P[0][j] = 2; }
  for (let i = 1; i <= n; i++) for (let j = 1; j <= m; j++) { const d = D[i - 1][j - 1] + sim(S[i - 1].t, W[j - 1].t), u = D[i - 1][j] + GAP, l = D[i][j - 1] + GAP; if (d >= u && d >= l) { D[i][j] = d; P[i][j] = 0; } else if (u >= l) { D[i][j] = u; P[i][j] = 1; } else { D[i][j] = l; P[i][j] = 2; } }
  const map = new Array(n).fill(-1); let i = n, j = m; while (i > 0 || j > 0) { const p = P[i][j]; if (i > 0 && j > 0 && p === 0) { if (sim(S[i - 1].t, W[j - 1].t) > 0) map[i - 1] = j - 1; i--; j--; } else if (i > 0 && (j === 0 || p === 1)) i--; else j--; }
  const matched = map.filter(x => x >= 0).length;
  const { x, sr } = readWav('prep/narration_work/' + h + '.wav'); const hop = Math.floor(sr * 0.01); const rms = []; for (let k = 0; k + hop <= x.length; k += hop) { let s = 0; for (let q = 0; q < hop; q++) s += x[k + q] * x[k + q]; rms.push(Math.sqrt(s / hop)); }
  const old = cf[h].cuts; const nc = [];
  console.log('== chunk', ch.a + '-' + ch.b, h.slice(0, 10), 'tokens', n, 'matched', matched, 'dur', cf[h].dur.toFixed(1));
  for (let s = ch.a; s < ch.b; s++) {
    const k = s - ch.a; const lastTok = S.map((q, z) => ({ q, z })).filter(o => o.q.i === s && map[o.z] >= 0).pop(); const firstTok = S.map((q, z) => ({ q, z })).filter(o => o.q.i === s + 1 && map[o.z] >= 0)[0];
    if (!lastTok || !firstTok) { console.log('  cut', s + '|' + (s + 1), 'NO ANCHOR keep', old[k]); nc.push(old[k]); continue; }
    const te = W[map[lastTok.z]].e, ts = W[map[firstTok.z]].a;
    // longest silence run (rms < 0.03) inside [te, ts]
    // Whisper word times are imprecise by ~0.1-0.2 s and a zero-length gap (te>=ts) means it merged the words: widen the window then
    const pad = (ts - te) < 0.15 ? 0.5 : 0.1;
    const i0 = Math.max(0, Math.floor((te - pad) / 0.01)), i1 = Math.min(rms.length, Math.ceil((Math.max(ts, te) + pad) / 0.01)); let best = null, run = null;
    for (let z = i0; z < i1; z++) { if (rms[z] < 0.03) { if (run === null) run = z; } else { if (run !== null && (!best || z - run > best[1] - best[0])) best = [run, z]; run = null; } }
    if (run !== null && (!best || i1 - run > best[1] - best[0])) best = [run, i1];
    const centre = best ? (best[0] + best[1]) / 2 * 0.01 : (te + ts) / 2;
    const o = old[k]; const sil = (t) => { const z = Math.round(t / 0.01); let mx = 0; for (let q = z - 5; q <= z + 5; q++) mx = Math.max(mx, rms[q] || 0); return mx; };
    const inGap = o >= Math.min(te, ts) - pad && o <= Math.max(te, ts) + pad; const quiet = sil(o) < 0.03;
    // the old cut counts as OK only if it is quiet, inside the gap AND not hugging the edge of its silence run (< 0.10 s from the edge)
    let ra = Math.round(o / 0.01), rb = ra; while (ra > 0 && rms[ra - 1] < 0.03) ra--; while (rb < rms.length - 1 && rms[rb + 1] < 0.03) rb++;
    const edgeHug = quiet && (rb - ra) * 0.01 >= 0.35 && Math.min(o - ra * 0.01, rb * 0.01 - o) < 0.10;
    const ok = inGap && quiet && !edgeHug;
    const nw = ok ? o : (edgeHug && inGap && quiet ? +(((ra + rb) / 2) * 0.01).toFixed(3) : +centre.toFixed(3));
    console.log('  cut', s + '|' + (s + 1), 'old', o, 'gap', te.toFixed(2), '-', ts.toFixed(2), best ? ('sil ' + (best[0] * 0.01).toFixed(2) + '-' + (best[1] * 0.01).toFixed(2)) : 'no silence', ok ? 'OK (kept)' : ('FIX -> ' + nw + (edgeHug ? ' (hugging the edge of its silence)' : inGap ? ' (in gap, not quiet)' : ' (outside gap by ' + (o < te ? (te - o).toFixed(2) + ' early' : (o - ts).toFixed(2) + ' late') + ')')));
    nc.push(nw);
  }
  out[h] = { old, new: nc, changed: nc.some((v, q) => v !== old[q]) };
}
fs.mkdirSync('hint_new', { recursive: true });
let nchg = 0; for (const [h, v] of Object.entries(out)) if (v.changed) { fs.writeFileSync('hint_new/' + h + '.cuts.json', JSON.stringify({ cuts: v.new, checked: true })); nchg++; console.log('WROTE hint_new/' + h.slice(0, 10), JSON.stringify(v.new)); }
console.log('chunks changed:', nchg, 'of', Object.keys(out).length);
