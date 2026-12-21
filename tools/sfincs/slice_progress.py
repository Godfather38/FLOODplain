"""Measured progress and time left for a sliced subgrid build, from the block start times each slice records."""
import json,sys,time
from pathlib import Path
import h5py,numpy as np

def block_weights(mesh,nrcb=333):
    """Cells per builder block, per level, numbered the way the builder numbers blocks."""
    with h5py.File(mesh) as f:level=f['level'][:]-1;n=f['n'][:]-1;m=f['m'][:]-1
    out={}
    for lev in np.unique(level):
        s=level==lev;n0,n1,m0,m1=n[s].min(),n[s].max(),m[s].min(),m[s].max();nrbn=int(np.ceil((n1-n0+1)/nrcb));nrbm=int(np.ceil((m1-m0+1)/nrcb))
        ib=((m[s]-m0)//nrcb)*nrbn+(n[s]-n0)//nrcb;out[int(lev)]=np.bincount(ib,minlength=nrbn*nrbm)
    return out

def status(folder,mesh,slices,now=None):
    folder=Path(folder);now=now or time.time();cache=folder/'block-weights.json'
    if cache.exists():w={int(k):np.array(v) for k,v in json.loads(cache.read_text()).items()}
    else:w=block_weights(mesh);cache.write_text(json.dumps({k:v.tolist() for k,v in w.items()}))
    started=float((folder/'started.txt').read_text());total=2*sum(int(v.sum()) for v in w.values());total_blocks=2*sum(len(v) for v in w.values())
    spent={'z':0.,'uv':0.};work={'z':0,'uv':0};done_w=0;done_b=0;remaining=[];current=[];finished=0
    per=[]
    for i in range(slices):
        p=folder/f'slice-{i}'/'progress.jsonl';ev=[json.loads(l) for l in p.read_text().splitlines()] if p.exists() else []
        fin=bool(ev and ev[-1].get('done'));blocks=[e for e in ev if 'ib' in e];ends=[e['t'] for e in ev[1:]]
        closed=blocks if fin else blocks[:-1]
        for e,end in zip(closed,ends):
            weight=int(w[e['lev']][e['ib']]);spent[e['kind']]+=end-e['t'];work[e['kind']]+=weight;done_w+=weight
        seen={(e['lev'],e['kind'],e['ib']) for e in closed}
        mine=[(lev,k,ib) for lev in sorted(w) for k in ('z','uv') for ib in range(len(w[lev])) if ib%slices==i]
        done_b+=len(seen);finished+=fin
        per.append({'slice':i,'finished':fin,'started':bool(ev),'left':[x for x in mine if x not in seen],'now':blocks[-1] if blocks and not fin else None})
    rate={k:(spent[k]/work[k] if work[k] else None) for k in spent}  # seconds per cell
    fallback=next((r for r in rate.values() if r),None);eta=None
    if fallback and all(s['started'] for s in per):
        eta=max(sum(int(w[lev][ib])*(rate[k] or fallback) for lev,k,ib in s['left']) for s in per)
    for s in per:
        if s['now']:current.append(f"level {s['now']['lev']+1} of {len(w)}, {'cell tables' if s['now']['kind']=='z' else 'edge tables'}")
    done_t=(folder/'finished.txt');elapsed=(float(done_t.read_text()) if done_t.exists() else now)-started
    return {'asOf':now,'started':started,'elapsedSeconds':elapsed,'slices':slices,'slicesFinished':finished,'blocksDone':done_b,'blocksTotal':total_blocks,
            'cellTablesDone':done_w,'cellTablesTotal':total,'percent':100*done_w/total,'etaSeconds':eta,'cellsPerSecond':(done_w/elapsed if elapsed>0 else None),'working':sorted(set(current)),
            'rateNote':'Time left = each slice\'s unfinished blocks x measured seconds per cell so far; the slowest slice sets it.'}

if __name__=='__main__':
    s=status(sys.argv[1],sys.argv[2],int(sys.argv[3]));eta=s['etaSeconds']
    print(json.dumps(s) if '--json' in sys.argv else f"Terrain tables: {s['percent']:.1f}% ({s['blocksDone']} of {s['blocksTotal']} blocks), {s['elapsedSeconds']/60:.0f} min elapsed, "+(f"about {eta/60:.0f} min left" if eta is not None else 'time left not measurable yet')+f"; on {', '.join(s['working']) or 'starting up'}")
