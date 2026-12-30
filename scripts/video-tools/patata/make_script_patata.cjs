// Builds patata-long.json (hand-written long script for the potato article) from narration.cjs
// plus one photo per scene (kNNN ids from cand_raw.txt, every one looked at on the contact sheets).
const fs = require('fs'), path = require('path');
const here = __dirname;
const cands = {};
fs.readFileSync(path.join(here, 'cand_raw.txt'), 'utf8').trim().split(/\r?\n/).forEach((l) => { const [n, id] = l.split(' '); cands[n] = 'photo-' + id; });

const PHOTOS = [
  'k010', 'k030', 'k020', 'k002', 'k106', 'k211', 'k014', 'k099', 'k097', 'k199',
  'k230', 'k232', 'k037', 'k074', 'k065', 'k032', 'k071', 'k129', 'k179', 'k237',
  'k003', 'k041', 'k005', 'k011', 'k134', 'k245', 'k242', 'k017', 'k098', 'k177',
  'k157', 'k127', 'k140', 'k058', 'k051', 'k203', 'k068', 'k040', 'k191', 'k176',
  'k042', 'k015', 'k001', 'k228', 'k039', 'k103', 'k057', 'k031', 'k047', 'k055',
  'k045', 'k083', 'k024',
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
  slug: 'patates-fyteysi-kipos-sakos-pote-pos-ianouarios-martios-20261204',
  youtubeTitle: 'Πατάτες: Πότε και Πώς τις Φυτεύεις σε Κήπο, Σακί ή Γλάστρα',
  scenes: S.map(([ph, head, text]) => ({ tag: 'SMARTGARDEN.GR', onScreenText: head, voiceover: text, photo: photoUrl(ph), photoName: ph })),
};
fs.writeFileSync(path.join(here, 'patata-long.json'), JSON.stringify(out, null, 1), 'utf8');
fs.mkdirSync(path.join(here, '..', '..', '..', 'public', 'video-scripts'), { recursive: true });
fs.writeFileSync(path.join(here, '..', '..', '..', 'public', 'video-scripts', 'patata-long.json'), JSON.stringify(out, null, 1), 'utf8');
console.log('written patata-long.json');
