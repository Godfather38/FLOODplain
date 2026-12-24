"""Small deterministic checks, independent of any data downloads."""
import unittest

import numpy as np
from scipy.optimize import check_grad

from tiny_1h import START, design, forward, objective, split
from tiny_score import metrics


class TinyDemo(unittest.TestCase):
    def test_exact_mixture_and_gradient(self):
        x = np.array([[12, 25, .2, .1, 30, 3, 1, 0, 1, 2, 1],
                      [0, 10, .3, -.2, 0, 0, 0, 1, 0, 0, 0],
                      [np.nan]*7 + [0]*4], dtype=float)
        h, c = design(x)
        self.assertEqual(h[-1, -2:].tolist(), [1., 1.])
        p, g, a, b = forward(START, h, c)
        self.assertTrue(np.all((p > 0) & (p < 1)))
        np.testing.assert_allclose(p, a+g*(b-a))
        def loss(w):
            return objective(w, h, c, np.array([True, False, False]), np.array([1., 10., 10.]))
        self.assertLess(check_grad(lambda w: loss(w)[0], lambda w: loss(w)[1], START), 1e-4)

    def test_split(self):
        y = np.repeat(np.arange(2021, 2027), 2)
        folds = list(split(y))
        for tr, te in folds:
            self.assertFalse(set(y[tr]) & set(y[te]))
            self.assertLess(max(y[tr]), 2025)
        self.assertEqual(set(y[folds[-1][1]]), {2025, 2026})
        self.assertEqual(sorted(np.concatenate([te for _, te in folds])), list(range(len(y))))

    def test_false_day_deduplication(self):
        m = metrics(np.array([False, False, False, True]), np.array([.3, .4, .9, .1]),
                    np.array([1, 1, 2, 2]), .2, .25)
        self.assertEqual((m['hits'], m['alarm_days'], m['false_days']), (0, 2, 1))


if __name__ == '__main__':
    unittest.main()
