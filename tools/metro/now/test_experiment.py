import unittest
import numpy as np
from experiment import INPUT, MANIFEST, budget, digest, forward, gradient, preflight, calibration
from prepare import asof
from verify import verified
from experiment import split_results,scorecard

class Checks(unittest.TestCase):
    def test_independent(self):
        from independent import observations,select
        with self.assertRaises(ValueError): observations('missing.csv')
        ix,labels=select({1001:(1,.3),2001:(0,0),3001:(1,.1)},np.array([1,2]),np.array([1,2]))
        self.assertEqual(ix.tolist(),[0])
        self.assertEqual(labels.tolist(),[[1,.3]])

    def test_labels(self):
        times=np.array([0,100,300,400,500,11300,11301])
        self.assertEqual(asof([(100,1),(400,0),(500,2)],times).tolist(),[0,1,1,0,2,2,-1])
        self.assertEqual(asof([(100,2),(100,0)],times)[1],2)

    def test_ties(self):
        r=budget(np.array([1,0,0,1]),np.array([2,1,1,1]),2)
        self.assertAlmostEqual(r['expected_hits'],1+1/3)

    def test_attribution(self):
        y=np.array([1.,0.,0.,1.])
        ranks={'test':np.array([1.,1.,1.,0.])}
        totals=scorecard(y,ranks)
        part=split_results(y,ranks,np.array([0,0,9,9]),totals)
        self.assertAlmostEqual(sum(group['test'][0]['hits'] for group in part.values()),1/3)
        self.assertAlmostEqual(sum(group['test'][0]['flags'] for group in part.values()),1)

    def test_metrics(self):
        self.assertAlmostEqual(calibration(np.array([1.,0.]),np.array([.8,.2]))['brier'],.04)

    def test_analytic_derivative(self):
        # Numerical check only, no fitted weights.
        rng=np.random.default_rng(8)
        x=rng.normal(size=(13,10))
        y=rng.integers(0,2,len(x))
        w=rng.normal(size=14)/4
        def loss(v):
            p=forward(np,x,v)[0]
            return -(y*np.log(p)+(1-y)*np.log1p(-p)).mean()
        ref=np.array([(loss(w+d)-loss(w-d))/2e-6 for d in np.eye(14)*1e-6])
        np.testing.assert_allclose(gradient(np,x,y,w),ref,atol=5e-9)

    def test_partitions(self):
        groups=set()
        last=0
        for name in ['train','validation','test']:
            path=INPUT/(name+'.npz')
            summary=MANIFEST['splits'][name]
            self.assertTrue(verified(path,summary['sha256']))
            with np.load(path) as a:
                t=a['scan']
                g=a['storm']
                current=set(np.unique(g))-{0}
                self.assertTrue(current.isdisjoint(groups))
                groups.update(current)
                self.assertEqual(len(current),summary['storms'])
                self.assertGreater(t.min()-last,86400)
                last=t.max()
                self.assertTrue(np.all(np.diff(t*1000+a['pin'])>0))
                self.assertEqual(a['x'].shape,(summary['rows'],6))
                self.assertTrue(np.isfinite(a['x']).all())
                self.assertTrue(np.all(a['x'][:,2]+1e-4>=a['x'][:,0]+a['x'][:,1]))
                self.assertEqual(int((a['y']>0).sum()),summary['reported_hours'])

if __name__=='__main__':unittest.main()
