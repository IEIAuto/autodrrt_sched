"""Generate deterministic shape-test data only. Never send outputs to hardware."""
import numpy as np
rng = np.random.default_rng(77)
with open("synthetic.npz", "xb") as f:
    np.savez_compressed(f, image=np.broadcast_to(np.arange(100,dtype=np.uint8)[:,None,None,None],
                                                (100,256,256,3)),
                        wrist=np.zeros((100,256,256,3),np.uint8),
                        state=rng.normal(0,.01,(100,8)).astype('float32'))
