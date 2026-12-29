// Checks the statistics-cookies message (src/components/ConsentBanner.tsx + window.sgAnalytics in index.html) in a real headless Chrome:
// nothing goes to Google Analytics before "Αποδοχή", it does after, a returning visitor is not asked again, and /#cookies withdraws the choice.
// Requests to Analytics are blocked at the network layer, so a run adds no fake visits to the statistics.
// Local build: use http://127.0.0.2 (on localhost / 127.0.0.1 the page opens in admin mode, which is wider than a phone).
// usage (cwd = repo root): node scripts/ops/check_consent.mjs [--base https://smartgarden.gr] [--shots <folder>]
import { Browser, sleep } from './lib/cdp.mjs';

const arg = (n, d) => { const i = process.argv.indexOf('--' + n); return i > 0 ? process.argv[i + 1] : d; };
const base = arg('base', 'https://smartgarden.gr').replace(/\/$/, '');
const shots = arg('shots', '');
let bad = 0;

async function run(name, width, height, mobile) {
  const ok = (cond, what) => { if (!cond) bad++; console.log(`${cond ? 'ok  ' : 'FAIL'} [${name}] ${what}`); };
  const browser = await Browser.launch({ width, height });
  try {
    const page = await browser.newPage({ width, height, mobile });
    const lib = [], hits = [];
    browser.on(page.sessionId, 'Network.requestWillBeSent', (p) => {
      const u = p.request.url;
      if (u.includes('googletagmanager.com/gtag/js')) lib.push(u);
      if (/google-analytics\.com\/.*collect|analytics\.google\.com\/.*collect/.test(u)) hits.push(u);
    });
    await page.send('Network.enable');
    await page.send('Network.setBlockedURLs', { urls: ['*google-analytics.com/*', '*analytics.google.com/*'] });
    const shown = () => page.eval(() => !!document.querySelector('.sg-consent'));
    const click = (label) => page.eval((t) => { const b = [...document.querySelectorAll('.sg-consent button')].find((x) => x.textContent.trim() === t); b.click(); return true; }, label);
    const open = (path) => page.goto(base + path, { settleMs: 4500, timeoutMs: 40000 });

    await open('/');
    ok(await shown(), 'first visit: the message is shown');
    ok(!lib.length && !hits.length, `before an answer: nothing loaded or sent (${lib.length} library, ${hits.length} hits)`);
    const box = await page.eval(() => { const s = document.querySelector('.sg-consent'), r = s.getBoundingClientRect(); return { top: r.top, bottom: r.bottom, left: r.left, right: r.right, w: innerWidth, h: innerHeight, sw: document.documentElement.scrollWidth, btn: [...s.querySelectorAll('button')].map((b) => { const q = b.getBoundingClientRect(); return [Math.round(q.width), Math.round(q.height)]; }) }; });
    ok(box.left >= 0 && box.right <= width + 1 && box.bottom <= height + 1 && box.sw <= width + 1, `fits the screen, no sideways overflow (${Math.round(box.bottom - box.top)}px tall, buttons ${JSON.stringify(box.btn)})`);
    if (shots) await page.screenshot({ path: `${shots}/consent_${name}_home.jpg` });

    await click('Απόρριψη'); await sleep(1500);
    ok(!(await shown()) && !lib.length && !hits.length, 'reject: closes, still nothing sent');
    await open('/privacy');
    ok(!(await shown()) && !lib.length && !hits.length, 'after a rejection: not asked again, nothing sent');

    await open('/#cookies');
    ok(await shown(), '/#cookies reopens the message');
    await click('Αποδοχή');
    const t0 = Date.now();
    while (!hits.length && Date.now() - t0 < 20000) await sleep(250); // Analytics batches its first hit; on a busy machine it can take well over 5 s
    const took = ((Date.now() - t0) / 1000).toFixed(1);
    ok(lib.length === 1 && hits.length > 0, `accept: Analytics loads and sends (${hits.length} hits, after ${took} s)`);
    const q = hits.length ? new URL(hits[0]).searchParams : new URLSearchParams();
    ok(q.get('gcs') === 'G101', `the hit carries analytics consent only, ads denied (gcs=${q.get('gcs')}, event=${q.get('en')})`);
    ok(await page.eval(() => document.cookie.includes('_ga') && location.hash === ''), 'the _ga cookie is set and the address is clean again');

    hits.length = 0; lib.length = 0;
    await open('/privacy');
    await sleep(2500);
    ok(!(await shown()) && lib.length === 1 && hits.some((h) => new URL(h).searchParams.get('gcs') === 'G101'), `returning visitor: not asked, counted (${hits.length} hits)`);

    await open('/#cookies');
    await click('Απόρριψη');
    await sleep(6000); // events from before the withdrawal, made under consent, leave in one last batch within ~5 s
    hits.length = 0; lib.length = 0;
    ok(await page.eval(() => !document.cookie.includes('_ga')), 'withdrawal deletes the _ga cookies');
    await open('/');
    ok(!lib.length && !hits.length, 'after the withdrawal nothing is sent' + [...lib, ...hits].map((u) => { const p = new URL(u).searchParams; return `\n       ${u.split('?')[0]} gcs=${p.get('gcs')} en=${p.get('en')} page=${p.get('dl')}`; }).join(''));

    if (shots) {
      await page.eval(() => localStorage.removeItem('smartgarden_analytics_consent'));
      await open(arg('article', '/article/aloi-vera-frontida-potisma-malaka-fylla-krymos-ilios-20261227'));
      await page.screenshot({ path: `${shots}/consent_${name}_article.jpg` });
    }
  } catch (e) { bad++; console.log(`FAIL [${name}] ${e.message}`); } finally { await browser.close(); }
}
await Promise.all([run('desktop', 1440, 900, false), run('phone', 390, 844, true)]);
console.log(bad ? `\n${bad} FAILED` : '\nall consent checks passed');
process.exit(bad ? 1 : 0);
