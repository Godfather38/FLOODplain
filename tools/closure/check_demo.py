"""Check the standalone demo's embedded scoring functions against Python. Requires Node."""
from pathlib import Path
from math import log1p
import json
import subprocess
import numpy as np
from tiny_1h import design, forward
from train_app_model import walk

html = Path(__file__).with_name("tiny_demo.html").read_text()
script = html.split('<script>')[1].split('</script>')[0]
model = json.loads(script.split("const model=")[1].split(";")[0])
model["baseline"] = model["bias"]
rng = np.random.default_rng(3)
random_rows = (rng.random((100, 11))*[60,80,4,4,200,8000,2000,1,15,25,1]).tolist()
js = (script.split('const controls=')[0] + 'const sig=' +
      script.split('const sig=')[1].split('const pct=')[0] +
      'const rows=scenarios.concat('+json.dumps(random_rows)+');' +
      'console.log(JSON.stringify(rows.map(x=>[x,score(x)])))')
cases = json.loads(subprocess.check_output(['node'], input=js.encode()))
for (r,v,c,old,f,q,d,s,b,k,m), (p,t,*_) in cases:
    x = np.array([r,v+r,c,c-old,f,log1p(q),log1p(d),s,b,k,m],np.float32)
    np.testing.assert_allclose(t, walk(model,x), atol=1e-12)
    np.testing.assert_allclose(p, forward(np.array(model['w']),*design(x[None,:]))[0], atol=1e-7)
print(len(cases), 'cases passed')
