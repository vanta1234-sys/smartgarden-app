const fs=require('fs');const t=fs.readFileSync(process.argv[2],'utf8');
const lines=t.split('\n');
// τη/στη before words starting with vowel or κπτξψ γκ μπ ντ τσ τζ must be την/στην; την/στην before other consonants must be τη/στη
const keepN=/^(?:[αεηιουωάέήίόύώ]|[κπτξψ]|γκ|μπ|ντ|τσ|τζ)/i;
let n=0;
lines.forEach((l,i)=>{const re=/(^|[^α-ωά-ώΑ-Ω])((?:σ)?τ[ηή]ν?)\s+([α-ωά-ώ]+)/gi;let m;while((m=re.exec(l))){const art=m[2].toLowerCase(),w=m[3].toLowerCase();if(!/^(στην|στη|την|τη)$/.test(art))continue;const hasN=art.endsWith('ν');const need=keepN.test(w);if(hasN!==need){n++;console.log((i+1)+': '+m[2]+' '+m[3]);}}});
console.log('problems',n);
