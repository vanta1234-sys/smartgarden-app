// Collects the "CAND <query> <unsplash id>" strings the browser returned (from the session log) into cand_raw.txt.
const fs = require('fs'), path = require('path');
const log = process.argv[2], f = path.join(__dirname, 'cand_raw.txt');
const have = fs.existsSync(f) ? fs.readFileSync(f, 'utf8').trim().split(/\r?\n/).filter(Boolean) : [];
const ids = new Set(have.map((l) => l.split(' ')[1]));
let n = have.length; const add = [];
const size = fs.statSync(log).size, len = Math.min(size, 3000000), buf = Buffer.alloc(len), fd = fs.openSync(log, 'r');
fs.readSync(fd, buf, 0, len, size - len); fs.closeSync(fd); // only the tail: the log is hundreds of MB
const OK = /^(potato|potatoes|potato-.*|sprouted-potatoes|garden-soil|compost|watering|raised-bed|digging|frost|beetle|dishes|sack|container)$/;
for (const m of buf.toString('utf8').matchAll(/CAND ([a-z-]+) (\d{10,}-[0-9a-f]{8,})/g)) {
  if (!OK.test(m[1])) continue;
  if (ids.has(m[2])) continue; ids.add(m[2]); n++;
  add.push('k' + String(n).padStart(3, '0') + ' ' + m[2] + ' # ' + m[1]);
}
fs.writeFileSync(f, have.concat(add).join('\n'));
console.log('added', add.length, 'total', n);
