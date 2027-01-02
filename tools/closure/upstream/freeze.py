"""Freeze the chosen 1-hour predictor (percent chance): mean of two tree margins and the live model's log chance, then a calibration line fit on held-out 2021-24 only. Writes the benchmark prediction file. Scores nothing."""
import hashlib,json
from devscore import *
DEVr=(M:=score.Area(t,np.arange(P))).build[hx]
s=S['trees+live'][hx,px];yy=t['closes'][hx,px]
# calibration: logit = a + b*s, weighted-exact logistic on held-out development rows
x=np.maximum(s[DEVr],-40).astype(float);yd=yy[DEVr].astype(float);b=np.array([0.,1.])
for _ in range(60):
    p=1/(1+np.exp(-(b[0]+b[1]*x)));w=p*(1-p);g1=np.array([(yd-p).sum(),((yd-p)*x).sum()]);Hh=np.array([[w.sum(),(w*x).sum()],[(w*x).sum(),(w*x*x).sum()]]);d=np.linalg.solve(Hh,g1);b+=d
    if abs(d).max()<1e-9:break
print('calibration',b,'expected',p.sum(),'seen',yd.sum())
pp=1/(1+np.exp(-(b[0]+b[1]*np.maximum(s,-40))));out=np.full((H,P),np.nan,'f4');out[hx,px]=pp
np.savez_compressed('pred.npz',ids=t['ids'],hours=t['hours'],p=out)
h=hashlib.sha256(open('final_models.pkl','rb').read()).hexdigest()
json.dump(dict(rule='trees+live: 0.25*closed + 0.25*(report * closed given report) + 0.5*live 47-weight model, in log odds/log chance',chosen_on='2021-24, each season held out',calibration=b.tolist(),models_sha256=h,predictions_sha256=hashlib.sha256(out.tobytes()).hexdigest()),open('frozen.json','w'),indent=1);print(open('frozen.json').read())
