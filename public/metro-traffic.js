// Regional reports are a map overlay. Only matching city events affect the scorecard.
import {roadEventTiming} from './logic.js?v=dev';
const labels={closed:'Closure listed',restriction:'Road restriction',work:'Road work',workClosure:'Work closure',incident:'Traffic incident'};
export function visibleTraffic(feed,now=Date.now()){
  if(!Number.isFinite(feed?.checked)||feed.checked>now+60000||now-feed.checked>45*60000||!Array.isArray(feed.traffic))return null;
  return feed.traffic.filter(e=>e&&Object.hasOwn(labels,e.kind)&&typeof e.name==='string'&&
    Array.isArray(e.parts)&&e.parts.length&&e.parts.every(part=>Array.isArray(part)&&part.length&&part.every(q=>
      Array.isArray(q)&&q.length===2&&q.every(Number.isFinite)&&Math.abs(q[0])<=180&&Math.abs(q[1])<=90))&&
    (!e.kind.startsWith('work')||roadEventTiming(e,now)==='active'));
}
export function mountTraffic({map,L}){
  const host=document.getElementById('traffic');
  if(!host)return {update(){}};
  host.innerHTML='<button type="button" aria-pressed="false">Traffic</button><span role="status">Checking reports…</span><a href="https://maps.pagregion.com/transview/map.aspx" target="_blank" rel="noopener">TransView ↗</a>';
  const button=host.querySelector('button'),caption=host.querySelector('span');
  const layer=L.layerGroup();
  let feed,visible=false;
  function draw(){
    layer.clearLayers();
    const rows=visibleTraffic(feed);
    if(!rows){
      caption.textContent='Traffic unavailable';
      return;
    }
    const stamp=new Date(feed.checked).toLocaleTimeString('en-US',{timeZone:'America/Phoenix',hour:'numeric',minute:'2-digit'});
    const partial=feed.work&&feed.incidents?'':' · Partial';
    caption.textContent=rows.length+' area reports · '+stamp+partial;
    if(!visible)return;
    for(const e of rows){
      const style=e.kind==='incident'?'incident':['closed','workClosure'].includes(e.kind)?'closure':'work';
      const color={closure:'#912042',incident:'#502e91',work:'#a95400'}[style];
      for(const part of e.parts){
        const path=part.map(([lon,lat])=>[lat,lon]);
        const label=labels[e.kind]+' · '+e.name;
        const text=document.createElement('span');
        text.textContent=label;
        if(path.length>1)L.polyline(path,{color,weight:4,opacity:.85,dashArray:'8 4'}).bindPopup(text.cloneNode(true)).addTo(layer);
        const icon=L.divIcon({className:'metro-traffic-pin '+style,iconSize:[20,20],html:style==='closure'?'×':style==='incident'?'!':'≡'});
        L.marker(path[Math.floor(path.length/2)],{icon,title:label,alt:label,keyboard:true}).bindPopup(text).addTo(layer);
      }
    }
  }
  button.onclick=()=>{
    visible=!visible;
    button.setAttribute('aria-pressed',String(visible));
    if(visible)layer.addTo(map);else map.removeLayer(layer);
    draw();
  };
  return {update(value){feed=value;draw();}};
}
