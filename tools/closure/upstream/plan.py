import numpy as np,glob
D='/home/claude/research/tools/closure/data/'
P=[np.load(f) for f in sorted(glob.glob(D+'mrms-radar-*.npz'))];h=np.concatenate([p['hours'] for p in P]);r=np.nan_to_num(np.concatenate([p['rqpe1h_max3'] for p in P])).max(1)
o=np.argsort(h);h,r=h[o],r[o]
S=set(h.tolist()); lead=sorted({x-3600*k for x in h.tolist() for k in range(1,25)}-S)
wet={x for x,v in zip(h.tolist(),r) if v>=.2}
near=sorted(x for x in S if any(x-3600*k in wet for k in range(-1,7)))
w15=sorted(x for x in S if x in wet or x+3600 in wet)
print(len(h),'lead-in',len(lead),'wet',len(wet),'flow hours',len(near),'15m hours',len(w15))
np.savez('plan.npz',hours=h,lead=np.array(lead),flow=np.array(near),w15=np.array(w15))
