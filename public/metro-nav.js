// Optional Metro route preview. No routing requests on page load or weather refresh.
const valid=p=>Number.isFinite(p?.lat)&&Number.isFinite(p?.lon)&&Math.abs(p.lat)<=90&&Math.abs(p.lon)<=180;
const latLon=p=>[+p.lat.toFixed(5),+p.lon.toFixed(5)];
export function directions(to,from){
  if(!valid(to))return null;
  const query=new URLSearchParams({api:'1',destination:latLon(to).join(','),travelmode:'driving'});
  if(valid(from)&&!from.device)query.set('origin',latLon(from).join(','));
  return 'https://www.google.com/maps/dir/?'+query;
}
export function previewUrl(from,to){
  if(!valid(from)||!valid(to))return null;
  const path=[from,to].map(p=>latLon(p).reverse().join(',')).join(';');
  return 'https://router.project-osrm.org/route/v1/driving/'+path+'?overview=full&geometries=geojson&radiuses=150;150';
}
// Distances in local metres. Include crossings between line vertices as well as point events.
const xy=([x,y])=>[x*94000,y*111000];
function nearPoint([x,y],[a,b],[c,d]){
  const dx=c-a,dy=d-b;
  const t=Math.max(0,Math.min(1,((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy||1)));
  return (a+t*dx-x)**2+(b+t*dy-y)**2<=45**2;
}
const side=([x,y],[a,b],[c,d])=>(a-x)*(d-y)-(b-y)*(c-x);
function nearSegment(a,b,c,d){
  return (side(a,b,c)*side(a,b,d)<0&&side(c,d,a)*side(c,d,b)<0)
    ||nearPoint(c,a,b)||nearPoint(d,a,b)||nearPoint(a,c,d)||nearPoint(b,c,d);
}
export function routeChecks(line,points,events){
  const vertices=line.map(xy);
  const segments=vertices.slice(1).map((b,i)=>[vertices[i],b]);
  const nearby=points.filter(p=>{
    const pos=xy([p.lon,p.lat]);
    return segments.some(([a,b])=>nearPoint(pos,a,b));
  });
  const warnings=nearby.filter(p=>p.result?.score>=3).sort((a,b)=>b.result.score-a.result.score);
  const unknown=nearby.filter(p=>!Number.isFinite(p.result?.score)).length;
  const traffic=(events??[]).filter(e=>e.parts?.some(part=>{
    const path=part.map(xy);
    return path.some((c,i)=>segments.some(([a,b])=>i?nearSegment(a,b,path[i-1],c):nearPoint(c,a,b)));
  }));
  return {nearby:nearby.length,unknown,warnings,traffic,blocked:traffic.some(e=>['closed','work'].includes(e.kind))||warnings.some(p=>p.result.score===5)};
}
export function mountNavigation({map,L,points}){
  const root=document.getElementById('navigation');
  root.innerHTML=`<details class="nav-panel">
    <summary>Plan a drive</summary>
    <p data-ends></p>
    <div class="nav-buttons"><button data-from>Pick start</button><button data-here>Use my location</button><button data-to>Pick destination</button></div>
    <p class="sub">Select a crossing or tap the map to set your destination. Preview sends both locations to OSRM. Google Maps calculates its own route with traffic.</p>
    <div class="nav-buttons"><button data-preview>Preview drive</button><a data-directions target="_blank" rel="noopener noreferrer" hidden>Google Maps ↗</a><button data-clear>Clear</button></div>
    <p role="status" data-note></p><div data-report></div>
    <small>Routing by <a href="https://project-osrm.org/">OSRM</a> · © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a></small>
  </details>`;
  const el=key=>root.querySelector('[data-'+key+']');
  const layer=L.layerGroup().addTo(map);
  const panel=root.querySelector('details');
  const container=map.getContainer();
  let start,end,selected,events=null,route,request,mode='',sequence=0,last=-Infinity;
  function updateReport(){
    const report=el('report');report.replaceChildren();
    if(!route)return;
    const check=routeChecks(route.geometry.coordinates,points,events);
    const add=(text,tag='p')=>{
      const node=document.createElement(tag);node.textContent=text;report.append(node);
    };
    add((route.distance/1609.344).toFixed(1)+' mi · '+Math.ceil(route.duration/60)+' min without traffic','strong');
    if(check.blocked)add('Closure near this route. Check for a detour before heading out.','b');
    if(!events)add('Traffic reports unavailable.');
    add('Within 150 ft · '+check.nearby+' mapped crossings · '+check.unknown+' unrated');
    for(const event of check.traffic)add('Traffic · '+event.name);
    for(const p of check.warnings)add(p.result.score+'/5 · '+p.name);
    add('The preview does not reroute around floods. Nearby roads may be separate. Follow barricades and never enter floodwater.');
    route.stroke.setStyle({color:check.blocked?'#bc3025':'#3157bc'});
  }
  function draw(){
    layer.clearLayers();
    for(const [p,label,color] of [[start,'Start','#3157bc'],[end,'Destination','#143e43']]){
      if(p)L.circleMarker(latLon(p),{radius:9,weight:3,fillOpacity:1,fillColor:color,color:'#fff',interactive:false}).bindTooltip(label).addTo(layer);
    }
    el('ends').textContent=(start?.name||'Choose start')+' → '+(end?.name||'Choose destination');
    el('directions').hidden=!end;
    if(end)el('directions').href=directions(end,start);
    else el('directions').removeAttribute('href');
    el('preview').disabled=!start||!end||!!mode||!!request;
    el('to').textContent=mode==='end'?'Cancel pick':'Pick destination';
    el('from').textContent=mode==='start'?'Cancel pick':'Pick start';
    container.classList.toggle('nav-pick',!!mode);
    updateReport();
  }
  function reset(){
    sequence++;request?.abort();request=null;mode='';route=null;el('note').textContent='';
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
    reset();last=Date.now();const id=sequence;
    request=new AbortController();const timer=setTimeout(()=>{if(id===sequence)request?.abort();},15000);
    el('note').textContent='Finding a driving route…';draw();
    try{
      const res=await fetch(previewUrl(start,end),{signal:request.signal,referrerPolicy:'no-referrer',cache:'no-store'});
      if(!res.ok)throw Error();
      const data=await res.json(),r=data.routes?.[0],line=r?.geometry?.coordinates;
      if(data.code!=='Ok'||!Array.isArray(line)||line.length<2||!line.every(([lon,lat])=>valid({lat,lon}))||![r.duration,r.distance].every(Number.isFinite))throw Error();
      if(id!==sequence)return;
      const stroke=L.polyline(line.map(([x,y])=>[y,x]),{weight:5,opacity:.85,interactive:false}).addTo(layer);
      stroke.bringToBack();
      map.fitBounds(stroke.getBounds(),{padding:[22,22],maxZoom:16});
      route={...r,stroke};el('note').textContent='';updateReport();
    }catch{
      if(id===sequence)el('note').textContent='No route preview available. Try another point or check Google Maps.';
    }finally{
      clearTimeout(timer);
      if(id===sequence){request=null;el('preview').disabled=false;}
    }
  };
  draw();
  return {
    select(p){
      if(selected===p||(!p&&!selected))return;
      if(p||selected===end){reset();end=p;draw();}
      selected=p;
      panel.querySelector('summary').textContent=p?'Directions to crossing':'Plan a drive';
    },
    update(next){events=next;updateReport();}
  };
}
