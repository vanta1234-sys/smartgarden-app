// Uploads a reviewed held Short to YouTube. Part two of the daily review: run review_short.cjs first, LOOK at its two frame sheets, then run this.
// usage (cwd = repo root):  node scripts/video-tools/ops/upload_short.cjs <jobId> <public|private> [--dry]
// Refuses unless review_short.cjs wrote a report.json for this job in the last 36 hours with autoPass=true, so a failed or skipped check cannot be uploaded by accident.
// Title and description come from the job's own job.json (script.youtubeTitle / youtubeDescription); a summary line cut off with "…" is ended at its last comma instead.
// On success it writes uploaded_<job>.json next to the video folder (the marker review_short.cjs uses to know the Short is done) and appends a line to NIGHTLY-LOG.txt.
const fs = require('fs'), path = require('path'), { execSync } = require('child_process');
// youtube-publish.php asks for the X-Internal secret; it goes to curl on stdin (-H @-), so it is never on a command line or in a file of this repository.
const INTERNAL = (fs.readFileSync(path.join(__dirname, '..', '..', '..', '.env.deploy'), 'utf8').match(/^\s*INTERNAL_SECRET\s*=\s*["']?(.*?)["']?\s*$/m) || [])[1];
if (!INTERNAL) { console.log('INTERNAL_SECRET missing in .env.deploy'); process.exit(1); }
const SHORTS = 'C:/Users/me/Desktop/smartgarden-videos/shorts';
const K = 'smartgarden_cron_x7K9pQ2026';
let [job, privacy] = process.argv.slice(2).filter((a) => !a.startsWith('--'));
// "latest" = the job review_short.cjs reviewed last (shorts/latest/job.txt): lets the nightly task use one fixed command line every night
if (job === 'latest') { try { job = fs.readFileSync(path.join(SHORTS, 'latest', 'job.txt'), 'utf8').trim(); } catch (e) { console.log('no latest job: run review_short.cjs first'); process.exit(1); } }
const dry = process.argv.includes('--dry');
if (!job || !['public', 'private'].includes(privacy)) { console.log('usage: node upload_short.cjs <jobId> <public|private> [--dry]'); process.exit(1); }
const marker = path.join(SHORTS, 'uploaded_' + job + '.json');
if (fs.existsSync(marker)) { console.log('ALREADY UPLOADED', fs.readFileSync(marker, 'utf8')); process.exit(0); }
const dir = path.join(SHORTS, job);
const repFile = path.join(dir, 'report.json');
if (!fs.existsSync(repFile)) { console.log('REFUSED: no report.json, run review_short.cjs first'); process.exit(2); }
const rep = JSON.parse(fs.readFileSync(repFile, 'utf8'));
// --owner-ok "<his words>": the owner has read what the automatic check flagged and said to upload anyway (the nightly task never passes this; only the main session does, on his word).
// The override is written to the log and into the marker; every other guard (report present, for this job, not older than 36 hours) still applies.
const ownerOkIdx = process.argv.indexOf('--owner-ok');
const ownerOk = ownerOkIdx >= 0 ? String(process.argv[ownerOkIdx + 1] || '').trim() : '';
if (ownerOkIdx >= 0 && !ownerOk) { console.log('--owner-ok needs his words in quotes'); process.exit(1); }
if (rep.job !== job || !(rep.autoPass || ownerOk)) { console.log('REFUSED: the automatic checks did not pass for this job'); process.exit(2); }
if (!rep.autoPass && ownerOk) console.log('automatic checks had flagged this job; uploading on the owner\'s word: ' + ownerOk);
if (Date.now() - new Date(rep.when).getTime() > 36 * 3600 * 1000) { console.log('REFUSED: the report is older than 36 hours, run review_short.cjs again'); process.exit(2); }
const j = JSON.parse(fs.readFileSync(path.join(dir, 'job.json'), 'utf8'));
const description = String(j.script.youtubeDescription).split('\n').map((line) => {
  const i = line.lastIndexOf('…');
  if (i < 0) return line;
  const head = line.slice(0, i), c = head.lastIndexOf(',');
  return (c > 40 ? head.slice(0, c) : head.replace(/[\s,;:·-]+$/, '')) + '.';
}).join('\n');
const body = { job, key: K, title: j.script.youtubeTitle, description, privacyStatus: privacy, isShort: true };
console.log(body.title + '\n\n' + description + '\n\nprivacy:', privacy);
if (dry) { console.log('(dry run, nothing sent)'); process.exit(0); }
const bodyFile = path.join(dir, 'ytbody.json');
fs.writeFileSync(bodyFile, JSON.stringify(body));
const out = execSync('curl -s -m 290 -X POST -H @- -H "Content-Type: application/json; charset=utf-8" --data-binary @"' + bodyFile + '" https://smartgarden.gr/youtube-publish.php', { encoding: 'utf8', input: 'X-Internal: ' + INTERNAL + '\n' });
console.log(out.slice(0, 500));
let r = {};
try { r = JSON.parse(out); } catch (e) { /* printed above */ }
const stamp = new Date().toISOString();
if (r.success && r.privacyStatusActual === privacy) {
  fs.writeFileSync(marker, out);
  fs.appendFileSync(path.join(SHORTS, 'NIGHTLY-LOG.txt'), stamp + ' UPLOADED ' + privacy + ' ' + r.url + ' ' + body.title + (!rep.autoPass && ownerOk ? ' [after a flagged check, on the owner\'s word: ' + ownerOk + ']' : '') + '\n');
  console.log('UPLOADED', privacy, r.url);
  // proof from the outside that the video exists and answers
  try {
    const o = JSON.parse(execSync('curl -s -m 30 "https://www.youtube.com/oembed?url=' + encodeURIComponent(r.url) + '&format=json"', { encoding: 'utf8' }));
    console.log('OEMBED OK:', o.title);
  } catch (e) { console.log('OEMBED NOT YET ANSWERING, check the link by hand'); }
} else {
  fs.appendFileSync(path.join(SHORTS, 'NIGHTLY-LOG.txt'), stamp + ' UPLOAD FAILED ' + job + ' ' + out.slice(0, 200) + '\n');
  console.log('UPLOAD DID NOT COMPLETE AS REQUESTED'); process.exit(4);
}
