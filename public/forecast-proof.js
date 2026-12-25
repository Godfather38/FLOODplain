// Historical 1-hour predictor comparison only. Independent of live ratings and routing.
const key='floodplain.metroProof.2026-12.v1';
let panel;
export function showForecastProof(target){
  if(!target)return;
  if(panel===undefined){
    panel=null;
    try{if(localStorage.getItem(key))return;}catch{}
    panel=document.createElement('aside');
    panel.dataset.angle='one-hour-predictor';
    panel.setAttribute('aria-label','Pima County closure forecast results');
    panel.style.cssText='display:block;margin:10px 0 12px;min-width:0';
    const root=panel.attachShadow({mode:'open'});
    root.innerHTML=`<style>
      section{border-radius:14px;background:#113f42;color:#f6fffc;position:relative;
        padding:13px 46px 13px 15px;font:14px/1.4 system-ui,sans-serif;text-align:left}
      small{color:#9ee3ce;font-weight:750;letter-spacing:.065em;text-transform:uppercase;font-size:11px}
      strong{display:block;margin:4px 0;font-size:clamp(16px,2vw,20px);line-height:1.18;letter-spacing:-.025em}
      b{font-weight:800;color:#fada85;font-variant-numeric:tabular-nums}
      button{position:absolute;top:2px;right:2px;width:44px;height:44px;color:white;background:transparent;
        border:none;font:25px system-ui;cursor:pointer;border-radius:12px}
      button:hover{background:#ffffff20}
      summary,a{cursor:pointer;color:#b1eddd;text-decoration:underline;text-underline-offset:3px}
      summary{font-weight:600;margin-top:5px;width:fit-content}p{margin:6px 0}
    </style><section>
      <button type="button" aria-label="Dismiss benchmark">×</button>
      <small>Pima County · 2025–26 replay</small>
      <strong>We beat fuckin’ NOAA’s FLASH CREST in a local test.</strong>
      FLOODplain flagged <b>77%</b> of closure reports in the preceding hour. Raw FLASH CREST flagged about <b>40%</b> with the same number of flags.
      <details><summary>See the numbers</summary>
      <p>220 of 286 reports versus roughly 115 at 367 county crossings on the Metro map. Each method got 16,291 flags, one per crossing per hour. Just 1.35% of our flags preceded a closure report.</p>
      <p>Our predictor uses FLASH plus other data. This tests one streamflow product. City streets, detours and NOAA warnings were outside this test.</p>
      <a href="https://github.com/Godfather38/FLOODplain/blob/main/docs/METRO.md#local-forecast-check" target="_blank" rel="noopener">Replay method ↗</a></details>
    </section>`;
    root.querySelector('button').onclick=()=>{panel.remove();panel=null;};
    try{localStorage.setItem(key,'seen');}catch{}
  }
  if(panel)target.after(panel);
}
