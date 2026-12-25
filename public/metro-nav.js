import {rankRoutes,probes,viaPoint} from './metro-detours.js?v=dev';
export {routeChecks} from './metro-detours.js?v=dev';
// Optional Metro route preview. No routing requests on page load or weather refresh.
const valid=p=>Number.isFinite(p?.lat)&&Number.isFinite(p?.lon)&&Math.abs(p.lat)<=90&&Math.abs(p.lon)<=180;
const latLon=p=>[+p.lat.toFixed(5),+p.lon.toFixed(5)];
export function directions(to,from,via){
  if(!valid(to))return null;
  const query=new URLSearchParams({api:'1',destination:latLon(to).join(','),travelmode:'driving'});
  if(valid(from)&&!from.device)query.set('origin',latLon(from).join(','));
  if(valid(via))query.set('waypoints',latLon(via).join(','));
  return 'https://www.google.com/maps/dir/?'+query;
}
export function previewUrl(from,to,via){
  if(!valid(from)||!valid(to))return null;
  const path=(via?[from,via,to]:[from,to]).map(p=>latLon(p).reverse().join(',')).join(';');
  return 'https://router.project-osrm.org/route/v1/driving/'+path+'?overview=full&geometries=geojson&alternatives=3&radiuses='+(via?'150;400;150':'150;150');
}
export function readRoutes(data){
  if(data?.code!=='Ok'||!Array.isArray(data.routes))return [];
  return data.routes.filter(r=>{
    const line=r?.geometry?.coordinates;
    return Array.isArray(line)&&line.length>=2&&line.every(p=>Array.isArray(p)&&valid({lon:p[0],lat:p[1]}))
      &&Number.isFinite(r.duration)&&r.duration>=0&&Number.isFinite(r.distance)&&r.distance>0;
  });
}

export function mountNavigation({map,L,points}){
  const root=document.getElementById('navigation');
  root.innerHTML=`<details class="nav-panel">
    <summary>Plan a drive · Flood detours</summary>
    <p data-ends></p>
    <div class="nav-buttons"><button data-from>Pick start</button><button data-here>Use my location</button><button data-to>Pick destination</button></div>
    <p class="sub">Select a crossing or tap the map to set your destination. We check routes against reported closures, road cautions and 1-hour forecasts. Finding routes sends both locations and possible detour points to OSRM.</p>
    <div class="nav-buttons"><button data-preview>Find route</button><a data-directions target="_blank" rel="noopener noreferrer" hidden>Google Maps ↗</a><button data-clear>Clear</button></div>
    <p role="status" data-note></p><div data-report></div>
    <small>Routing by <a href="https://project-osrm.org/">OSRM</a> · © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a></small>
  </details>`;
  const el=key=>root.querySelector('[data-'+key+']');
  const layer=L.layerGroup().addTo(map);
  const panel=root.querySelector('details');
  const container=map.getContainer();
  let start,end,selected,events=null,routes=[],stroke,coverage={},request,mode='',sequence=0,last=-Infinity;
  function updateReport(fit=false){
    const report=el('report');report.replaceChildren();
    el('directions').hidden=true;
    el('directions').removeAttribute('href');
    if(stroke){layer.removeLayer(stroke);stroke=null;}
    if(!routes.length||request)return;
    if(coverage.loading){report.textContent='Updating traffic and forecast checks…';return;}
    const {base,pick,count}=rankRoutes(routes,start,end,points,events);
    const add=(text,tag='p')=>{
      const node=document.createElement(tag);node.textContent=text;report.append(node);
    };
    const missing=[!events&&'traffic',coverage.partial&&'some traffic reports',!coverage.county&&'county status',!coverage.weather&&'weather'].filter(Boolean);
    if(!pick){
      add('No detour found that avoids every flagged location.','b');
      add('Checked '+count+' route'+(count===1?'':'s')+'. Try another destination or wait for conditions to change.');
      for(const h of base.check.hazards.slice(0,4))add(h.reason);
      if(missing.length)add('Missing · '+missing.join(', '));
      add('Follow barricades. Never enter floodwater.');
      return;
    }
    const {route,check}=pick;
    const detour=base!==pick;
    const via=viaPoint(base,pick);
    const line=route.geometry.coordinates;
    stroke=L.polyline(line.map(([x,y])=>[y,x]),{weight:5,color:detour?'#087974':'#3157bc',opacity:.9,interactive:false}).addTo(layer);
    stroke.bringToBack();
    if(fit)map.fitBounds(stroke.getBounds(),{padding:[22,22],maxZoom:16});
    const delta=Math.round((route.duration-base.route.duration)/60);
    add((detour?'Detour · ':'')+(route.distance/1609.344).toFixed(1)+' mi · '+Math.ceil(route.duration/60)+' min without traffic'+(delta>0?' (+'+delta+' min)':''),'strong');
    if(detour){
      add(base.check.hazards.length?'Avoiding '+base.check.hazards.map(h=>h.reason).slice(0,3).join(' • '):'Alternative selected for traffic or forecast coverage.');
    }
    if(missing.length)add('Limited check · Missing '+missing.join(', '),'b');
    if(check.noForecast)add(check.noForecast+' crossing'+(check.noForecast===1?'':'s')+' without a 1-hour estimate.','b');
    if(route.duration>3600)add('Drive extends beyond the forecast hour.','b');
    add(count+' route'+(count===1?'':'s')+' checked · '+check.nearby+' mapped crossings within 150 ft on this route.');
    for(const e of check.traffic)add('Nearby traffic · '+e.name);
    add('Coverage is incomplete. Follow barricades and never enter floodwater.');
    if(!detour||via){
      el('directions').href=directions(end,start,via);
      el('directions').hidden=false;
      el('directions').textContent=via?'Maps via detour ↗':'Google Maps ↗';
      add('Maps recalculates directions and may change the route. Compare before leaving.');
    }else add('This detour cannot be transferred to Maps.');
  }
  function draw(){
    layer.clearLayers();
    for(const [p,label,color] of [[start,'Start','#3157bc'],[end,'Destination','#143e43']]){
      if(p)L.circleMarker(latLon(p),{radius:9,weight:3,fillOpacity:1,fillColor:color,color:'#fff',interactive:false}).bindTooltip(label).addTo(layer);
    }
    el('ends').textContent=(start?.name||'Choose start')+' → '+(end?.name||'Choose destination');
    el('preview').disabled=!start||!end||!!mode||!!request;
    el('to').textContent=mode==='end'?'Cancel pick':'Pick destination';
    el('from').textContent=mode==='start'?'Cancel pick':'Pick start';
    container.classList.toggle('nav-pick',!!mode);
    updateReport();
  }
  function reset(){
    sequence++;request?.abort();request=null;mode='';routes=[];el('note').textContent='';
  }
  function choose(key){
    const cancel=mode===key;reset();
    if(!cancel){
      mode=key;el('note').textContent='Tap the map for your '+(mode==='start'?'start.':'destination.');
      container.scrollIntoView({block:'nearest'});
    }
    draw();
  }
  el('from').onclick=()=>choose('start');
  el('to').onclick=()=>choose('end');
  panel.ontoggle=()=>{if(!panel.open&&mode){reset();draw();}};
  container.addEventListener('click',e=>{
    if(!mode||e.target.closest('.leaflet-control'))return;
    e.preventDefault();e.stopPropagation();
    const {lat,lng}=map.mouseEventToLatLng(e);
    if(mode==='start')start={lat,lon:lng,name:'Map start'};
    else end={lat,lon:lng,name:'Map destination'};
    reset();draw();
  },true);
  el('clear').onclick=()=>{start=end=null;reset();draw();};
  el('here').onclick=()=>{
    reset();start=null;draw();
    const id=sequence;
    const fail=()=>{if(id===sequence)el('note').textContent='Location unavailable. Pick a start on the map.';};
    if(!navigator.geolocation)return fail();
    el('note').textContent='Finding your location…';
    navigator.geolocation.getCurrentPosition(({coords})=>{
      if(id!==sequence)return;
      start={lat:coords.latitude,lon:coords.longitude,device:true,name:'My location'};
      el('note').textContent='';draw();
    },fail,{timeout:10000,maximumAge:30000});
  };
  el('preview').onclick=async()=>{
    if(!start||!end||request)return;
    if(Date.now()-last<1100){el('note').textContent='Wait a second before trying again.';return;}
    reset();const id=sequence;
    const controller=new AbortController();
    request=controller;
    const timer=setTimeout(()=>controller.abort(),25000);
    el('note').textContent='Comparing driving routes…';draw();
    const load=async via=>{
      const pause=1100-(Date.now()-last);
      if(pause>0)await new Promise(resolve=>setTimeout(resolve,pause));
      if(id!==sequence||controller.signal.aborted)return [];
      last=Date.now();
      const res=await fetch(previewUrl(start,end,via),{signal:controller.signal,referrerPolicy:'no-referrer',cache:'no-store'});
      if(res.status===400)return [];
      if(!res.ok)throw Error();
      return readRoutes(await res.json());
    };
    try{
      const initial=await load();
      if(id!==sequence)return;
      if(!initial.length)throw Error();
      const found=[...initial];
      const rank=()=>rankRoutes(found,start,end,points,events);
      const first=rank();
      if(!first.pick){
        for(const via of probes(first.base,start,end)){
          el('note').textContent='Flag ahead. Looking for a detour…';
          const extra=await load(via);
          if(id!==sequence)return;
          found.push(...extra);
          if(rank().pick)break;
        }
      }
      routes=found;el('note').textContent='';
    }catch{
      if(id===sequence)el('note').textContent='Could not finish checking routes. Try again.';
    }finally{
      clearTimeout(timer);
      if(id===sequence){request=null;el('preview').disabled=false;updateReport(true);}
    }
  };
  draw();
  return {
    select(p){
      if(selected===p||(!p&&!selected))return;
      if(p||selected===end){reset();end=p;draw();}
      selected=p;
      panel.querySelector('summary').textContent=p?'Route to crossing · Flood detours':'Plan a drive · Flood detours';
    },
    update(next,state={}){
      events=next;coverage=state;updateReport();
    }
  };
}
