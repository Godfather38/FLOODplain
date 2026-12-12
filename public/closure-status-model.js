// Selected 0.140 pilot. No retraining or larger-pool candidate weights.
export const CLOSURE_STATUS_MODEL = Object.freeze({
  "version": "closure-status-1h-20261212",
  "target": "County-reported Open/Closed status one hour ahead",
  "mean": [
    2.9953073689679837,
    0.711129116251382
  ],
  "scale": [
    2.4745164529836234,
    1.5950014015977625
  ],
  "coef": [
    0.9026409226797567,
    0.20162774746059628
  ],
  "intercept": -1.0870376255512377,
  "validation": {
    "training": {
      "rows": 46,
      "open": 33,
      "closed": 13,
      "groups": 14
    },
    "heldOut": {
      "rows": 23,
      "open": 14,
      "closed": 9,
      "groups": 10
    },
    "brier": 0.13999087597280133,
    "baselineBrier": 0.2499999999999999,
    "hits": 6,
    "falseAlarms": 0
  },
  "calibrated": false
});
