// Builds ampeli-long.json (hand-written long script for the grapevine pruning article) from narration.cjs
// plus one photo per scene (kNNN ids from cand_raw.txt, every one looked at on the contact sheets).
const fs = require('fs'), path = require('path');
const here = __dirname;
const cands = {};
fs.readFileSync(path.join(here, 'cand_raw.txt'), 'utf8').trim().split(/\r?\n/).forEach((l) => { const [n, id] = l.split(' '); cands[n] = 'photo-' + id; });

const PHOTOS = [
  'k009', 'k027', 'k007', 'k008', 'k020', 'k005', 'k305', 'k183', 'k019', 'k036', // 0-9
  'k281', 'k021', 'k274', 'k205', 'k191', 'k028', 'k085', 'k301', 'k016', 'k079', // 10-19
  'k115', 'k058', 'k003', 'k291', 'k092', 'k272', 'k030', 'k015', 'k309', 'k090', // 20-29
  'k247', 'k018', 'k186', 'k089', 'k160', 'k098', 'k117', 'k120', 'k257', 'k022', // 30-39
  'k096', 'k267', 'k248', 'k232', 'k233', 'k153', 'k284', 'k069', 'k034', 'k057', // 40-49
  'k273', 'k170', 'k049', 'k046', 'k041', // 50-54
];
const S = require('./narration.cjs').map(([head, text], i) => [PHOTOS[i], head, text]);

// ---- checks -------------------------------------------------------------------------------
let total = 0; const used = {}; const problems = [];
if (S.length !== PHOTOS.length) problems.push('scenes ' + S.length + ' but photos ' + PHOTOS.length);
S.forEach(([ph, head, text], i) => {
  if (!cands[ph]) problems.push('scene ' + i + ': unknown photo ' + ph);
  if (/[A-Za-z]/.test(text)) problems.push('scene ' + i + ': Latin letters in speech: ' + (text.match(/[A-Za-z]+/g) || []).join(','));
  if (/[()«»%+°0-9]|\.\./.test(text)) problems.push('scene ' + i + ': symbol or digit in speech');
  if (/γι' αυτό|γι’ αυτό/.test(text)) problems.push('scene ' + i + ': γι αυτό');
  if (text.length > 460) problems.push('scene ' + i + ': too long ' + text.length);
  if (i > 0 && S[i - 1][0] === ph) problems.push('scene ' + i + ': same photo as the previous scene');
  used[ph] = (used[ph] || 0) + 1; total += text.length;
});
Object.entries(used).forEach(([k, v]) => { if (v > 1) problems.push('photo ' + k + ' used ' + v + ' times'); });
console.log('scenes', S.length, 'chars', total, 'est seconds', Math.round(total / 15), 'photos', Object.keys(used).length);
if (problems.length) { console.log('PROBLEMS:\n' + problems.join('\n')); process.exit(1); }

const photoUrl = (n) => 'https://images.unsplash.com/' + cands[n] + '?w=2400&q=85&fit=max';
const out = {
  slug: 'kladema-ampeliou-klimataria-ximonas-pote-pos-posa-matia-20261212',
  youtubeTitle: 'Κλάδεμα Αμπελιού και Κληματαριάς: Πότε, Πώς και Πόσα Μάτια Αφήνεις',
  scenes: S.map(([ph, head, text]) => ({ tag: 'SMARTGARDEN.GR', onScreenText: head, voiceover: text, photo: photoUrl(ph), photoName: ph })),
};
fs.writeFileSync(path.join(here, 'ampeli-long.json'), JSON.stringify(out, null, 1), 'utf8');
fs.mkdirSync(path.join(here, '..', '..', '..', 'public', 'video-scripts'), { recursive: true });
fs.writeFileSync(path.join(here, '..', '..', '..', 'public', 'video-scripts', 'ampeli-long.json'), JSON.stringify(out, null, 1), 'utf8');
console.log('written ampeli-long.json');
