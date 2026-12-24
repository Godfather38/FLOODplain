// 1-hour predictor. Build a complete checkpoint before replacing the last good file.
import fs from 'node:fs';
import {valid,fillHistory,top,H} from '../public/storm-history.js';
const now=Date.now(), path=process.argv[2]??'history.json';
const previous=fs.existsSync(path)?JSON.parse(fs.readFileSync(path)):null;
// Additional city sites need real hourly history before this archive can advance.
const old=valid(previous,now)?previous:JSON.parse(fs.readFileSync(new URL('../public/storm-seed.json',import.meta.url)));
const read=async url=>{
  for(let i=0;i<3;i++){
    try{
      const res=await fetch(url,{signal:AbortSignal.timeout(35000)});
      if(res.ok || i===2)return res;
    }catch(e){if(i===2)throw e;}
    await new Promise(resolve=>setTimeout(resolve,1500));
  }
};
const state=await fillHistory(old,top(now)-H,now,read);
fs.writeFileSync(path+'.new',JSON.stringify(state)+'\n');
fs.renameSync(path+'.new',path);
console.log('1-hour predictor through',new Date(state.frames.at(-1).at).toISOString());
