"""Single episode. The caller owns the clock and all queue mutations."""
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter as clock


class Pipeline:
    def __init__(self, backend, delay=16, horizon=24, stride=22, overlap=False):
        if not (0 < delay < horizon <= backend.size - stride and stride > 0):
            raise ValueError("require 0 < D < H <= chunk - stride and stride > 0")
        if 2 * stride < delay:
            raise ValueError("only one pending predecessor supported")
        self.backend = backend
        self.d, self.h, self.s = delay, horizon, stride
        self.vlm = ThreadPoolExecutor(1)
        self.ae = ThreadPoolExecutor(1) if overlap else self.vlm
        self.jobs = {}
        self.raw, self.actions = [], []
        self.tick = 0
        self.trace = []
        self.completed_chunks = {}
        self.failed = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.failed = True
        self.vlm.shutdown()
        self.ae.shutdown()
        if exc[0] is None:
            for key, job in self.jobs.items():
                self.completed_chunks[key] = tuple(list(x) for x in job.result())

    def _call(self, stage, key, fn, *args):
        start = clock()
        try:
            import torch
            torch.cuda.nvtx.range_push(f"pi05.{stage}.tick_{key}")
        except Exception:
            pass
        try:
            result = fn(*args)
        finally:
            try:
                import torch
                torch.cuda.nvtx.range_pop()
            except Exception:
                pass
        self.trace.append(dict(stage=stage, tick=key, start=start, end=clock()))
        return result

    def _decode(self, key, prefix, old, pending):
        token = prefix.result()
        if pending is not None:
            # At this observation the previous plan has not switched yet.
            # Reconstruct the committed timeline from this tick onwards.
            raw, _ = pending.result()
            old = old[:self.d - self.s] + raw[self.d:]
        if old and len(old) < self.h:
            raise RuntimeError("insufficient normalized prefix")
        raw, actions = self._call("ae", key, self.backend.decode, key, token,
                                  old, self.d, self.h)
        if len(raw) != self.backend.size or len(actions) != len(raw):
            raise ValueError("invalid chunk")
        return list(raw), list(actions)

    def _submit(self, key, obs):
        f = self.vlm.submit(self._call, "vlm", key, self.backend.encode, key, obs)
        self.jobs[key] = self.ae.submit(self._decode, key, f, self.raw[:],
                                        self.jobs.get(key - self.s))

    def _switch(self, key, skip, wait):
        job = self.jobs[key]
        if not wait and not job.done():
            raise TimeoutError(f"missed deadline at tick {self.tick}, job {key}")
        raw, actions = job.result()
        self.completed_chunks[key] = (list(raw), list(actions))
        self.raw, self.actions = raw[skip:], actions[skip:]
        del self.jobs[key]

    def step(self, observe, *, wait=False):
        """Return one processed action. observe(tick) must return owned data."""
        if self.failed:
            raise RuntimeError("closed or failed episode")
        self.failed = True
        t = self.tick
        if t == 0:
            self._submit(0, observe(0))
            self._switch(0, 0, True)
        if t - self.d in self.jobs:
            self._switch(t - self.d, self.d, wait)
        if t and t % self.s == 0:
            self._submit(t, observe(t))
        self.raw.pop(0)
        action = self.actions.pop(0)
        self.tick += 1
        self.failed = False
        return action
