import argparse
import json
from time import perf_counter, sleep
from .runtime import Pipeline


class Mock:
    size = 50

    def encode(self, key, obs):
        sleep(.006)
        return key

    def decode(self, key, token, old, delay, horizon):
        if token != key:
            raise ValueError("wrong observation")
        sleep(.020)
        raw = [key * 1000 + i for i in range(self.size)]
        return raw, [-x for x in raw]


def replay(path, ticks, prompt):
    import numpy as np
    with np.load(path, allow_pickle=False) as data:
        frames = {k: data[k] for k in ('image', 'wrist', 'state')}
    for name in ('image', 'wrist'):
        a = frames[name]
        if a.dtype != np.uint8 or a.shape[1:] != (256, 256, 3):
            raise ValueError("expected uint8 RGB [N,256,256,3]")
    state = frames['state']
    if state.shape[1:] != (8,) or not np.isfinite(state).all():
        raise ValueError("expected finite state [N,8]")
    if any(len(v) < ticks for v in frames.values()):
        raise ValueError("insufficient frames")
    return lambda t: dict(prompt=prompt, **{k: v[t].copy() for k, v in frames.items()})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['demo', 'inspect', 'replay'])
    parser.add_argument('--model')
    parser.add_argument('--input')
    parser.add_argument('--prompt')
    parser.add_argument('--ticks', type=int, default=100)
    parser.add_argument('--delay', type=int, default=16)
    parser.add_argument('--horizon', type=int, default=24)
    parser.add_argument('--stride', type=int, default=22)
    parser.add_argument('--parallel', action='store_true')
    parser.add_argument('--rtc', choices=['on','off'], default='on')
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--period-ms', type=float, default=0, help="0: untimed, wait at swaps")
    parser.add_argument('--output', help="new JSON file")
    a = parser.parse_args()
    if a.command == 'inspect':
        from .backend import inspect_env
        inspect_env()
        return
    if a.ticks <= 0 or a.period_ms < 0:
        parser.error("invalid timing")
    if a.command == 'demo':
        backend, observe = Mock(), lambda t: t
    else:
        if not (a.model and a.input and a.prompt):
            parser.error("replay requires --model --input --prompt")
        from .backend import Libero
        observe = replay(a.input, a.ticks, a.prompt)
        backend = Libero(a.model, a.horizon, a.rtc == 'on', a.parallel, a.verify)
    actions = []
    start = perf_counter()
    with Pipeline(backend, a.delay, a.horizon, a.stride, a.parallel) as pipe:
        for t in range(a.ticks):
            if t and a.period_ms:
                sleep(max(0, epoch + t*a.period_ms/1000 - perf_counter()))
            value = pipe.step(observe, wait=not a.period_ms)
            actions.append(value.tolist() if hasattr(value, 'tolist') else value)
            if not t:
                epoch = perf_counter()
    spans = pipe.trace
    overlap = sum(max(0, min(x['end'], y['end']) - max(x['start'], y['start']))
                  for x in spans if x['stage'] == 'vlm'
                  for y in spans if y['stage'] == 'ae' and y['tick'] < x['tick'])
    summary = dict(backend=a.command, ticks=a.ticks, jobs=len(spans)//2,
                   elapsed_ms=round((perf_counter()-start)*1000, 3),
                   host_overlap_ms=round(overlap*1000, 3), parallel=a.parallel,
                   delay=a.delay, horizon=a.horizon, stride=a.stride,
                   period_ms=a.period_ms, rtc=a.rtc if a.command=='replay' else None)
    if a.output:
        with open(a.output, 'x') as f:
            json.dump(dict(summary=summary, actions=actions, trace=spans), f, allow_nan=False)
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
