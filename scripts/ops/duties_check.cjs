// Prints every recurring duty of the smartgarden.gr operation and whether it is OVERDUE.
// Run it FIRST in every session and after every pause (AGENTS.md rule). Read-only: it changes nothing.
//   node scripts/ops/duties_check.cjs            (uses public/latest_articles.json; sync from live first)
//   node scripts/ops/duties_check.cjs --live     (downloads the live latest_articles.json into memory, no file written)
// Exit code 0 = nothing overdue, 1 = at least one duty overdue.
const fs = require('fs');
const path = require('path');
const https = require('https');

const root = path.resolve(__dirname, '..', '..');
const LOG_DIRS = ['C:/Users/me/Desktop/smartgarden-videos/shorts'];
const today = new Date();
const dayStr = (d) => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
const daysSince = (iso) => Math.floor((Date.parse(dayStr(today) + 'T00:00:00') - Date.parse(String(iso).slice(0, 10) + 'T00:00:00')) / 86400000);

function fetchLive() {
  return new Promise((resolve, reject) => {
    https.get('https://smartgarden.gr/latest_articles.json', (res) => {
      let b = '';
      res.setEncoding('utf8');
      res.on('data', (c) => (b += c));
      res.on('end', () => { try { resolve(JSON.parse(b)); } catch (e) { reject(e); } });
    }).on('error', reject);
  });
}

(async () => {
  const out = [];
  let overdue = 0;
  const flag = (bad, line) => { if (bad) overdue++; out.push((bad ? 'OVERDUE  ' : 'ok       ') + line); };

  let data;
  if (process.argv.includes('--live')) data = await fetchLive();
  else data = JSON.parse(fs.readFileSync(path.join(root, 'public/latest_articles.json'), 'utf8'));
  const articles = Array.isArray(data) ? data : data.articles || [];
  const liveSlugs = articles.map((a) => String(a.slug || a.id || ''));
  const toISO = (v) => { const t = Date.parse(String(v)); return isNaN(t) ? '' : dayStr(new Date(t)); };
  const newest = articles.map((a) => toISO(a.date)).filter(Boolean).sort().pop();

  // 1. new article published every day
  const ageArt = daysSince(newest);
  flag(ageArt >= 2, 'Newest article ' + newest + ' (' + ageArt + ' days old, ' + articles.length + ' articles). The cron publishes one a day at 22:00 UTC.');

  // 2. topic pool lead
  const php = fs.readFileSync(path.join(root, 'public/cron-publish.php'), 'utf8');
  const start = php.indexOf('$topicPool = array(');
  const end = php.indexOf('\n);', start);
  const poolSlugs = [...php.slice(start, end).matchAll(/"slug"\s*=>\s*"([^"]+)"/g)].map((m) => m[1]);
  const isPublished = (base) => liveSlugs.some((s) => s === base || (s.startsWith(base + '-') && /^\d{8}$/.test(s.slice(base.length + 1))));
  const unpub = poolSlugs.filter((s) => !isPublished(s));
  flag(unpub.length <= 7, 'Topic pool: ' + unpub.length + ' unpublished of ' + poolSlugs.length + ' (one goes out per day; refill needs a whole session, so refill when <= 7 remain). Last goes out in about ' + unpub.length + ' nights. Unpublished: ' + unpub.map((s) => s.slice(0, 28)).join(', '));

  // 3. long video every 3-4 days
  const lv = JSON.parse(fs.readFileSync(path.join(root, 'scripts/video-tools/LONG-VIDEOS.json'), 'utf8'));
  const last = lv.videos.map((v) => v.date).sort().pop();
  const ageLv = daysSince(last);
  const lastV = lv.videos.find((v) => v.date === last);
  flag(ageLv >= 4, 'Long video: last one ' + last + ' (' + lastV.topic + ', ' + lastV.id + '), ' + ageLv + ' days ago. Rule: one every 3-4 days, public after my own exhaustive checks.' + (lv.inProgress ? ' IN PROGRESS: ' + JSON.stringify(lv.inProgress) : ''));
  const queued = (lv.queue || []).filter((q) => isPublished(q.slug));
  out.push('         next long-video candidates with a LIVE article: ' + (queued.length ? queued.map((q) => q.slug.slice(0, 40)).join(' | ') : 'none (add some to LONG-VIDEOS.json queue)'));

  // 4. TikTok every 2nd day (posted by me in TikTok Studio via the 10:00 task)
  let tt = null;
  for (const d of LOG_DIRS) {
    const f = path.join(d, 'TIKTOK-LOG.txt');
    if (fs.existsSync(f)) {
      const lines = fs.readFileSync(f, 'utf8').split(/\r?\n/).filter((l) => /POSTED_WEB/.test(l));
      if (lines.length) tt = lines[lines.length - 1];
    }
  }
  if (tt) {
    const ageTt = daysSince(tt.slice(0, 10));
    flag(ageTt >= 3, 'TikTok: last post ' + tt.slice(0, 10) + ' (' + ageTt + ' days ago); every 2nd day. The 10:00 task posts it; if it did not, do it by hand and TELL THE OWNER what went out.');
  } else out.push('?        TikTok log not found');

  // 5. hosting renewal
  const daysToRenew = Math.floor((Date.parse('2027-01-08T00:00:00') - Date.parse(dayStr(today) + 'T00:00:00')) / 86400000);
  flag(daysToRenew <= 14, 'Hosting (DNHOST GROW) expires 2027-01-08: ' + daysToRenew + ' days left. The owner renews it, remind him.');

  console.log('DUTIES ' + dayStr(today));
  out.forEach((l) => console.log(l));
  console.log(overdue ? '=> ' + overdue + ' overdue: do them now, do not wait to be asked.' : '=> nothing overdue.');
  process.exit(overdue ? 1 : 0);
})().catch((e) => { console.error('duties_check failed:', e.message); process.exit(2); });
