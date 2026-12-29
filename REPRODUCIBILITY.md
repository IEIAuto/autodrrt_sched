# Reproducibility and release notes

## CPU-only checks

```bash
python -m pip install .
python -m unittest -v
pi05-async demo --parallel --stride 12
```

The demo validates queue scheduling and error propagation. It does not load a model.

## Real inference checks

Use an existing Python environment with CUDA PyTorch, NumPy, a compatible LeRobot π0.5 checkout, tokenizer files, and a complete local model directory. Keep model and cache paths outside this repository. Run `pi05-async inspect` before replay. The adapter checks the SHA256 of `modeling_pi05.py` and refuses an unknown revision.

Generate deterministic shape-test input with `python examples/synthetic.py`. Synthetic input is for software checks only and must not be sent to a robot.

## Reported Orin evidence

Internal validation used an AGX Orin, PyTorch 2.11.0, CUDA 12.6, a local π0.5 LIBERO checkpoint, and the LeRobot modeling source SHA256 recorded in `backend.py`. A5.1 measured six serial/parallel pairs for each RTC setting. Mean replay reduction was 22.145% for RTC OFF and 22.072% for RTC ON. A5.2 confirmed GPU time-range overlap for an OFF sample with Nsight Systems 2024.5.4. A5.3 compared a real captured observation pair and raw RTC leftover with zero serial/parallel action difference. A6 ran five LIBERO-Spatial tasks with one seed and one initial state. OFF succeeded on 5/5 and ON on 4/5. These are small-sample measurements with fixed hardware, checkpoint, task set, and scheduling parameters.

## Scope and safety

This package is an experimental inference scheduler. It does not provide robot drivers, emergency stops, safety limits, calibration, or task-success guarantees. Review model, LeRobot, tokenizer, dataset, and simulator licenses before redistribution.
