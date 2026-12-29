import unittest
from threading import Event
from pi05_async.runtime import Pipeline
from pi05_async.__main__ import Mock


class Probe(Mock):
    def __init__(self):
        self.history = {}

    def decode(self, key, token, old, d, h):
        self.history[key] = old
        return super().decode(key, token, old, d, h)


class Schedule(unittest.TestCase):
    def run_case(self, stride, overlap):
        backend = Probe()
        with Pipeline(backend, stride=stride, overlap=overlap) as p:
            return [p.step(int, wait=True) for _ in range(90)], backend.history

    def test_reference(self):
        actions, history = self.run_case(22, False)
        self.assertEqual(actions[37:39], [-37,-22016])
        self.assertEqual(history[44], list(range(22022,22050)))

    def test_pending(self):
        a, hist = self.run_case(12, True)
        self.assertEqual(hist[24], list(range(24,28))+list(range(12016,12050)))
        self.assertEqual(a[39:41], [-12027,-24016])
        self.assertEqual((a,hist), self.run_case(12, False))

    def test_overlap(self):
        ready = Event()
        class Gate(Probe):
            def encode(self, key, obs):
                if key == 24:
                    ready.set()
                return key

            def decode(self, key, *args):
                if key == 12 and not ready.wait(2):
                    raise AssertionError("no parallel submission")
                return super().decode(key,*args)
        with Pipeline(Gate(), stride=12, overlap=True) as p:
            for _ in range(42):
                p.step(int,wait=True)

    def test_deadline(self):
        release = Event()
        class Slow(Probe):
            def encode(self,key,obs):
                if key:
                    release.wait(2)
                return key
        with Pipeline(Slow()) as p:
            try:
                for _ in range(38):
                    p.step(int)
                with self.assertRaises(TimeoutError):
                    p.step(int)
                with self.assertRaises(RuntimeError):
                    p.step(int)
            finally:
                release.set()

    def test_invalid(self):
        for s in (0,7,27):
            with self.assertRaises(ValueError):
                Pipeline(Mock(),stride=s)

    def test_tail_error(self):
        class Fail(Mock):
            def encode(self,key,obs):
                if key:
                    raise ValueError("bad frame")
                return key
        with self.assertRaisesRegex(ValueError,"bad frame"):
            with Pipeline(Fail()) as p:
                for _ in range(23):
                    p.step(int,wait=True)
