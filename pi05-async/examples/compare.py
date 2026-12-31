"""Compare matched serial and parallel JSON traces."""
import json
import sys
import numpy as np

def read(path):
    with open(path) as f:
        result = json.load(f)
    return result['summary'], np.array(result['actions'], dtype=float)

a, x = read(sys.argv[1])
b, y = read(sys.argv[2])
if a['parallel'] or not b['parallel'] or any(a[k]!=b[k] for k in
        ('backend','ticks','delay','horizon','stride','rtc','period_ms')):
    raise ValueError('expected matched serial then parallel')
if x.shape != y.shape or not np.isfinite(x).all() or not np.isfinite(y).all():
    raise ValueError('invalid actions')
print('max abs',abs(x-y).max(),'MAE',abs(x-y).mean())
np.testing.assert_allclose(x,y,atol=1e-4,rtol=1e-4)
