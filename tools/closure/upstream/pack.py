"""1-HOUR PREDICTOR (percent chance, never the 1-5 scorecard). Pack the frozen trees and the site tables live.py needs into model.npz."""
import json,pickle,sys
import numpy as np,xgboost as xgb
import feats
M=pickle.load(open('final_models.pkl','rb'));names=json.load(open('names.json'));out={};meta={}
def flat(raws):
    F,C,L,V,root=[],[],[],[],[]
    for raw in raws:
        for T in json.loads(raw)['learner']['gradient_booster']['model']['trees']:
            b=len(F);root.append(b)
            for i,(l,r) in enumerate(zip(T['left_children'],T['right_children'])):
                leaf=l<0;F.append(-1 if leaf else T['split_indices'][i]);C.append(T['split_conditions'][i]);V.append(0 if leaf else T['default_left'][i]);L.append(0 if leaf else b+l)
                assert leaf or r==l+1
    return np.array(F,'i1'),np.array(C,'f4'),np.array(L,'i4'),np.array(V,'i1'),np.array(root,'i4')
for k in('D_log','U_log','C'):
    raws=M[k];b=float(str(json.loads(raws[0])['learner']['learner_model_param']['base_score']).strip('[]'))
    base=[float(str(json.loads(r)['learner']['learner_model_param']['base_score']).strip('[]')) for r in raws]
    meta[k]=dict(n=len(raws),base=float(np.mean([np.log(x/(1-x)) for x in base])))
    for n,a in zip('fclvr',flat(raws)): out[f'{k}_{n}']=a
for sx,fn in(('','basins.txt'),('_wide','basins16.txt')):
    A,tot,area,mz,dm,zo=feats.basins(fn);r=[(s,c,k,v) for k,a in enumerate(A) if a is not None for s,c,v in zip(*a.nonzero(),a.data)]
    r=np.array(r);out['basin_site'+sx],out['basin_cell'+sx],out['basin_bin'+sx]=r[:,0].astype('i2'),r[:,1].astype('u2'),r[:,2].astype('i1');out['basin_km2'+sx]=r[:,3].astype('f4');out['area'+sx]=area
    for n,v in(('reach',np.log1p(dm)),('drop',mz-zo),('slope',(mz-zo)/np.maximum(dm,30))): out['s_'+n+sx]=v.astype('f4')
    out['s_area'+sx]=np.log(area).astype('f4')
from design import expo,hours
last=expo[-1].astype('i2');z=feats.cl
out['rr'],out['cc']=feats.rr.astype('i2'),feats.cc.astype('i2')
out['lat']=np.array([z[s[0]]['lat'] if s[0] in z else s[1] for s in feats.SITES]);out['lon']=np.array([z[s[0]]['lon'] if s[0] in z else s[2] for s in feats.SITES])
out['terrain']=np.array([s[3:6] for s in feats.SITES],'f4')
# heavy-rain days (an hour of 10 mm or more) per county site, by Arizona day, since Oct 2020
from design import rn,dayH
g=np.nan_to_num(rn)>=10;d=np.unique(np.stack([np.repeat(dayH[:,None],526,1)[g],np.repeat(np.arange(526)[None],len(dayH),0)[g]],1),axis=0);out['wet_day'],out['wet_site']=d[:,0].astype('i4'),d[:,1].astype('i2')
out['names']=np.array(names);out['meta']=np.array(json.dumps(meta));out['calibration']=np.array(json.load(open('frozen.json'))['calibration'])
np.savez_compressed('model.npz',**out);print(meta,{k:v.shape for k,v in out.items()})
