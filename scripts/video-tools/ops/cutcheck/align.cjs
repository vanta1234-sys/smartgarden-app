// usage (cwd = run folder holding words.json and out/durs.json): node align.cjs <scriptName e.g. apple-long> [runFolder]
// aligns whisper word timestamps with the script and reports every scene boundary where the cut falls inside speech
const fs=require('fs');const root=require('path').resolve(__dirname,'../../../..');
const S=process.argv[3]||process.cwd();
const words=JSON.parse(fs.readFileSync(S+'/words.json','utf8'));
const durs=JSON.parse(fs.readFileSync(S+'/out/durs.json','utf8'));
const script=JSON.parse(fs.readFileSync(root+'/public/video-scripts/'+(process.argv[2]||'apple-long')+'.json','utf8')).scenes;
const norm=(s)=>s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'').replace(/ς/g,'σ').replace(/[^\p{L}\p{N}\s]/gu,' ').split(/\s+/).filter(Boolean);
const starts=[];let t=0;durs.forEach(d=>{starts.push(t);t+=d});
// script tokens with scene index (digits dropped on both sides)
const sTok=[];script.forEach((s,i)=>norm(s.voiceover).forEach(w=>{if(!/^\d+$/.test(w))sTok.push({w,i})}));
const wTok=[];words.forEach(([a,b,w])=>norm(w).forEach(x=>{if(!/^\d+$/.test(x))wTok.push({w:x,a,b})}));
// simple fuzzy equality: equal, or edit distance <=1 for words >=5 chars
const lev=(a,b)=>{const m=a.length,n=b.length;const d=Array.from({length:m+1},(_,i)=>[i]);for(let j=1;j<=n;j++)d[0][j]=j;for(let i=1;i<=m;i++)for(let j=1;j<=n;j++)d[i][j]=Math.min(d[i-1][j]+1,d[i][j-1]+1,d[i-1][j-1]+(a[i-1]===b[j-1]?0:1));return d[m][n]};
const eq=(a,b)=>a===b||(a.length>=5&&b.length>=5&&lev(a,b)<=1)||(a.length>=7&&b.length>=7&&lev(a,b)<=2);
// greedy forward alignment with a small lookahead window
const match=new Array(sTok.length).fill(-1);let j=0;
for(let i=0;i<sTok.length;i++){let found=-1;for(let k=j;k<Math.min(wTok.length,j+12);k++){if(eq(sTok[i].w,wTok[k].w)){found=k;break;}}if(found>=0){match[i]=found;j=found+1;}}
const first=new Array(script.length).fill(null),last=new Array(script.length).fill(null);
sTok.forEach((s,i)=>{if(match[i]<0)return;const wt=wTok[match[i]];if(first[s.i]===null)first[s.i]=wt;last[s.i]=wt;});
let bad=0;
for(let i=1;i<script.length;i++){
  const T=starts[i];const te=last[i-1]?last[i-1].b:null, ts=first[i]?first[i].a:null;
  let msg=[];
  if(te!==null&&te>T+0.15)msg.push('CUT EARLY: previous scene still speaking until '+te.toFixed(2)+' ('+(te-T).toFixed(2)+' s after the cut)');
  if(ts!==null&&ts<T-0.15)msg.push('CUT LATE: scene '+i+' first word at '+ts.toFixed(2)+' ('+(T-ts).toFixed(2)+' s before the cut)');
  const gap=(ts!==null&&te!==null)?ts-te:null;
  if(msg.length){bad++;console.log('boundary',i-1,'|',i,'cut at',T.toFixed(2),'prevEnd',te&&te.toFixed(2),'nextStart',ts&&ts.toFixed(2),msg.join('; '));}
}
console.log('boundaries with a cut inside speech:',bad,'of',script.length-1);
const matched=match.filter(x=>x>=0).length;console.log('script words matched',matched,'of',sTok.length);
fs.writeFileSync(S+'/boundaries.json',JSON.stringify(script.map((_,i)=>({scene:i,start:+starts[i].toFixed(2),firstWord:first[i]&&first[i].a,lastWord:last[i]&&last[i].b}))));
