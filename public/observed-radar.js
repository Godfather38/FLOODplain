// Observed composite only. This display does not feed road risk or model time.
import {getJson} from './network.js?v=dev';
const FEED='https://api.rainviewer.com/public/weather-maps.json';
const MAX_AGE=30*60000;
export function mountObservedRadar(L,map,toggle,status){
 const pane=map.createPane('observedRadar');pane.style.zIndex='250';pane.style.pointerEvents='none';
 let active=false,reason='',layer=null,busy=false,refresh=null,expiry=null,frame=null;
 const clear=()=>{if(layer)map.removeLayer(layer);layer=null;clearTimeout(expiry);};
 const stop=()=>{clear();clearInterval(refresh);refresh=null;};
 const label=()=>new Date(frame.time*1000).toLocaleString('en-US',{timeZone:'America/Phoenix',month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})+' MST';
 async function update(){
  if(!active||!toggle.checked||busy)return;
  busy=true;status.textContent='Loading observed radar…';
  try{
   const data=await getJson(FEED);
   const now=Date.now();
   frame=data.radar?.past?.filter(f=>Number.isFinite(f.time)&&now-f.time*1000>=0&&now-f.time*1000<=MAX_AGE).sort((a,b)=>b.time-a.time)[0];
   if(!frame||!/^https:\/\/tilecache\.rainviewer\.com$/.test(data.host)||!/^\/v2\/radar\/[a-zA-Z0-9_-]+$/.test(frame.path))throw Error('No fresh radar frame');
   if(!active||!toggle.checked)return;
   clear();
   const stamp=label();
   layer=L.tileLayer(`${data.host}${frame.path}/512/{z}/{x}/{y}/2/1_0.png`,{
    pane:'observedRadar',opacity:.55,tileSize:512,zoomOffset:-1,maxNativeZoom:8,maxZoom:19,
    attribution:`Observed radar: <a href="https://www.rainviewer.com/" target="_blank" rel="noopener">RainViewer</a> · composite ${stamp} (scan times vary)`,
   });
   const current=layer;
   layer.on('tileerror',()=>{if(layer!==current)return;clear();status.textContent='Observed radar unavailable: tile download failed. No radar shown.';});
   layer.addTo(map);
   status.textContent=`Observed radar rain · RainViewer · composite ${stamp}. Individual scan times vary. Not flood depth; independent of the model clock.`;
   expiry=setTimeout(()=>{clear();status.textContent='Observed radar is stale. No radar shown.';},Math.max(0,frame.time*1000+MAX_AGE-Date.now()));
  }catch{
   clear();status.textContent='Observed radar unavailable or stale. No radar shown.';
  }finally{busy=false;}
 }
 function sync(){
  stop();
  if(!toggle.checked){status.textContent='Radar rain, not flood depth. Off.';return;}
  if(!active){status.textContent=reason;return;}
  void update();refresh=setInterval(update,5*60000);
 }
 toggle.addEventListener('change',sync);
 return {context(on,why){reason=why;if(active===on)return;active=on;sync();}};
}
