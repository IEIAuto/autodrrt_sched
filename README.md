# autodrrt Two-Level Asynchronous Inference

This repository is a sub-repository of [AutoDRRT](https://github.com/IEIAuto/AutoDRRT).

[中文说明](README.zh-CN.md)

**Research preview**. This package provides an experimental tick-aligned scheduler for PI0.5 VLM prefix encoding, action-expert denoising, and guided RTC. It is intended for developers who already have a compatible LeRobot PI0.5 environment. It does not include model weights, tokenizers, datasets, robot drivers, or safety controls.

## Installation and CPU check

Use Python 3.10 or newer.

```bash
python -m pip install .
python -m unittest -v
pi05-async demo --parallel --stride 12
```

The CPU demo validates queue scheduling and error propagation. It does not load a neural network.

## Real model requirements

Real inference requires CUDA PyTorch, NumPy, a compatible LeRobot PI0.5 checkout, tokenizer files, and a complete local model directory with configuration, weights, processors, and normalization statistics. The package never downloads or bundles these assets.

Run the environment check before replay.

```bash
pi05-async inspect
```

The adapter verifies the SHA256 fingerprint of `modeling_pi05.py`. An unknown LeRobot revision must be ported and revalidated before use.

## Replay

```bash
python examples/synthetic.py
pi05-async replay --model /path/to/model \
  --input synthetic.npz --prompt "pick up the bowl" \
  --ticks 100 --stride 12 --parallel
```

Synthetic observations validate software paths only. Never send synthetic actions to a robot.

For serial and parallel comparison, use the same observations, prompt, stride, RTC setting, and noise seeds. `--verify` checks numerical equivalence against the native PI0.5 path and adds inference work, so do not use it for performance timing.

## Scheduling model

The first asynchronous level separates VLM prefix construction from action-expert denoising. Parallel mode uses separate model objects with shared frozen parameters and separate CUDA streams. Prefix caches are bound to the observation tick and model owner.

The second asynchronous level keeps consuming the current action chunk while a future chunk is generated. A chunk submitted at tick `t` switches at `t + delay`. Guided RTC receives the remaining raw normalized action trajectory. Postprocessed actions are exposed to the caller.

The runtime rejects invalid cache ownership, stale ticks, unsupported relative actions, and memory-enabled configurations that require additional re-anchoring.

## Reproducibility and limits

See [REPRODUCIBILITY.md](REPRODUCIBILITY.md) for environment requirements and measured research evidence. Host-thread overlap does not prove GPU kernel overlap. Confirm GPU overlap with Nsight Systems or an equivalent timeline tool. Offline replay has no environment feedback and cannot provide task success rates.

This is experimental research software. It provides no robot safety controller, emergency stop, calibration, or production guarantee. Review the licenses for the model, LeRobot, tokenizer, datasets, and simulator before redistribution.

## License

The project is Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Adapted PI0.5 sampler code retains the upstream copyright and license notice.
