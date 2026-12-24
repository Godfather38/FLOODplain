"""Run with python -m unittest test_storm. Node is needed for the parity check."""
import json
from pathlib import Path
import subprocess
import unittest

import numpy as np
from evaluate import F
from storm_inputs import county, lag, rain_statistics, rain_bins, rain_table
from storm_1h import calibrate, predict
from storm_bench import fixed_budget

HERE = Path(__file__).resolve().parent


class StormTests(unittest.TestCase):
    def test_backdated_and_future_reports(self):
        h = dict(parent='x',time=1000,created=5400_000,event='Flooding',status='Proceed with Caution')
        out = county(['x'],np.arange(1,4)*3600,np.zeros((1,1)),
                     [h,dict(h,time=14400_000,created=1000,status='Closed')])
        self.assertEqual(out['caution'].ravel().tolist(),[0,1,1])
        self.assertEqual(out['recent_local'][0,0],0)
        self.assertEqual(out['prior_caution'].max(),0)

    def test_rain_labels_do_not_cross_gaps_or_seasons(self):
        hours = np.array([1,2,4,5,6,7])*3600
        years = np.array([2021,2021,2021,2022,2025,2025])
        now = np.array([[2.],[5.],[100.],[99.],[4.],[11.]])
        stats = rain_statistics(hours,years,np.zeros(now.shape,int),now)
        self.assertEqual(stats[2021][0].sum(),1)
        self.assertEqual(rain_table(stats,{2021})[0],5)
        self.assertTrue(np.isnan(lag(now,hours,1)[2,0]))

    def test_ties_and_wrong_hour(self):
        k = np.array([1,1,2,3])
        y = np.array([False,True,True,False])
        p = np.array([.9,0.,.5,.5])
        out = fixed_budget(k,y,p,2)
        self.assertEqual(out['expected_hits'],.5)
        self.assertEqual(out['false_days'],.5)

    def test_browser(self):
        rng=np.random.default_rng(7)
        n=500
        x=rng.uniform(0,5,(n,len(F))).astype('f')
        x[:,F['monsoon']]=rng.integers(0,2,n)
        x[:5,:7]=np.nan
        x[6,F['rain_1h_near']]=5
        h=1700002800//3600*3600+np.arange(n)*3600
        t={'X':x,'hour':h}
        z={k:rng.random(n) for k in
           'area area_prior rain_store crest_store fresh_caution recent_local recent_county closed_near caution_near prior_closed prior_caution relief valley'.split()}
        z['height']=rng.uniform(550,1200,n)
        z['caution']=rng.integers(0,2,n)
        z['rain_bin']=rain_bins(x[:,F['rain_1h_near']],x[:,F['rain_prev_1h_near']],z['area'])
        rows=[dict(hour=int(h[i]),**{k:float(v[i]) for k,v in z.items()},
                   **{k:float(x[i,j]) if np.isfinite(x[i,j]) else None for k,j in F.items()})
              for i in range(n)]
        model=json.loads((HERE/'storm_model.json').read_text())
        p=predict(t,z,np.arange(n),np.array(model['weights']),np.array(model['rainTableMm']))
        p=calibrate(p,model['calibration'])
        js="""import {predictStorm} from './storm_predict.mjs';
              import fs from 'node:fs';
              const model=JSON.parse(fs.readFileSync('storm_model.json'));
              const rows=JSON.parse(fs.readFileSync(0));
              console.log(JSON.stringify(rows.map(r=>predictStorm(model,r).closureNext60)));"""
        got=json.loads(subprocess.check_output(['node','--input-type=module','-e',js],
                                                cwd=HERE,input=json.dumps(rows).encode()))
        np.testing.assert_allclose(got,p,atol=1e-7,rtol=2e-6)
        self.assertTrue(np.all(np.diff(calibrate(np.linspace(0,1,1001),model['calibration']))>0))


if __name__=='__main__':
    unittest.main()
