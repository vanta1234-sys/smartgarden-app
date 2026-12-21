// prints every μη/μην occurrence with context and flags the ones that break the ν rule; also lists risky strings
const fs=require('fs');const t=fs.readFileSync(process.argv[2],'utf8');
const keep=/^(?:[αεηιουωάέήίόύώΐΰϊϋ]|κ|π|τ|ξ|ψ|γκ|μπ|ντ|τσ|τζ|Κ|Π|Τ|Ξ|Ψ)/;
let bad=0;
for(const m of t.matchAll(/(^|[^\p{L}])([Μμ]ην?)(?=[^\p{L}])\s+(?:\*\*)?([\p{L}]+)/gu)){
  const word=m[2], next=m[3]; const hasN=/ν$/.test(word); const needN=keep.test(next);
  if(hasN!==needN){bad++;console.log('CHECK',word,next,'...',t.slice(Math.max(0,m.index-20),m.index+50).replace(/\n/g,' '));}
}
console.log('mi/min problems:',bad);
for(const r of [/γι' αυτό/g,/Γι' αυτό/g,/κι αν/g,/[Σσ]ε σένα/g,/το χειμώνα/g,/του χειμώνα/g,/τη χειμώνα/g,/\bτον πρόβλημα/g,/\.\./g,/ [,.;]/g]){const n=(t.match(r)||[]).length;if(n)console.log('found',r,n);}
