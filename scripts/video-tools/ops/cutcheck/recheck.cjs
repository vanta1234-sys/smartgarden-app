// re-transcribes given scenes with a second model and prints recall + text; usage (cwd = run folder with out/durs.json and out/<name>_base.mp4): node recheck.cjs <model> scene,scene,... [scriptName=apple-long] [name=apple]
const fs=require('fs'),path=require('path'),{execSync,spawnSync}=require('child_process');
const root=require('path').resolve(__dirname,'../../../..'), S=process.cwd();
const [model,list,scriptName='apple-long',name='apple']=process.argv.slice(2); const scenes=list.split(',').map(Number);
const durs=JSON.parse(fs.readFileSync(S+'/out/durs.json','utf8'));
const script=JSON.parse(fs.readFileSync(root+'/public/video-scripts/'+scriptName+'.json','utf8')).scenes;
const norm=(s)=>s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'').replace(/ς/g,'σ').replace(/[^\p{L}\p{N}\s]/gu,' ').split(/\s+/).filter(Boolean).filter(w=>!/^\d+$/.test(w));
const starts=[];let t=0;durs.forEach(d=>{starts.push(t);t+=d});
const tmp=path.join(require('os').tmpdir(),'sg_recheck.mp3');
const sleep=(ms)=>Atomics.wait(new Int32Array(new SharedArrayBuffer(4)),0,0,ms);
for(const i of scenes){
  spawnSync('ffmpeg',['-loglevel','error','-y','-ss',starts[i].toFixed(2),'-t',durs[i].toFixed(2),'-i',S+'/out/'+name+'_base.mp4','-vn','-ac','1','-ar','24000','-b:a','48k',tmp]);
  fs.writeFileSync(tmp+'.json',JSON.stringify({audioBase64:fs.readFileSync(tmp).toString('base64'),mime:'audio/mpeg',model}));
  let text='',err='';
  for(let a=0;a<4&&!text;a++){try{const r=JSON.parse(execSync('curl -s -m 110 -X POST -H "Content-Type: application/json" -H "X-Cron-Key: smartgarden_cron_x7K9pQ2026" --data-binary @"'+tmp+'.json" https://smartgarden.gr/asr-check.php',{encoding:'utf8'}));if(r.success)text=r.text;else{err=JSON.stringify(r).slice(0,100);sleep(8000);}}catch(e){err=String(e.message).slice(0,80);sleep(8000);}}
  const want=norm(script[i].voiceover),got=norm(text);const m=new Map();got.forEach(w=>m.set(w,(m.get(w)||0)+1));let hit=0;want.forEach(w=>{if(m.get(w)>0){hit++;m.set(w,m.get(w)-1)}});
  console.log('--- scene',i,'recall',(hit/want.length).toFixed(2),'t='+starts[i].toFixed(1),'dur='+durs[i].toFixed(1),err);
  console.log('HEARD:',text);
}
