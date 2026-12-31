# autodrrt Performance Acceleration Scheduler

This repository is a sub-repository of [AutoDRRT](https://github.com/IEIAuto/AutoDRRT).

[中文说明](README.zh-CN.md)

This repository contains two independent AutoDRRT scheduling components.

- [`pi05-async/`](pi05-async/) provides the π0.5 two-level asynchronous inference runtime. It overlaps VLM prefix construction and Action Expert denoising, then keeps the current action chunk running while a future chunk is prepared.
- [`cpu-schedul/`](cpu-schedul/) provides CPU scheduling examples for Autoware Universe. It applies CPU affinity and Linux `SCHED_FIFO` or `SCHED_RR` policies to NDT, EKF, point-cloud, planning, and control processes.

The two components have separate dependencies and test boundaries. Model weights, tokenizers, datasets, robot drivers, and safety controllers are not included.

## π0.5 two-level asynchronous inference

```bash
cd pi05-async
python -m pip install .
python -m unittest -v
python -m pi05_async demo --parallel --stride 12
```

See [`pi05-async/README.md`](pi05-async/README.md) for model requirements, replay commands, timing semantics, and reproducibility limits.

## Autoware CPU scheduling

The CPU component is an Autoware Universe source-level example. It sets process scheduling policy and CPU affinity at node or component-container startup. Build it in the matching ROS 2 and Autoware workspace. See [`cpu-schedul/README.md`](cpu-schedul/README.md) and [`cpu-schedul/docs/AUTOWARE_CPU_SCHEDULING.md`](cpu-schedul/docs/AUTOWARE_CPU_SCHEDULING.md).

Real-time scheduling may require root or `CAP_SYS_NICE`. Verify the effective policy, affinity, CPU topology, node periods, deadline misses, and latency distribution on the target platform before deployment.

## License

The project is Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Review upstream licenses for model, LeRobot, tokenizer, dataset, and simulator components before redistribution.
