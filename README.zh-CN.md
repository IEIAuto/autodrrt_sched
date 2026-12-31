# autodrrt两级异步调度与 CPU 调度

本仓库为 [AutoDRRT](https://github.com/IEIAuto/AutoDRRT) 的子仓库。

[English README](README.md)

本仓库包含两个相互独立的 AutoDRRT 调度组件。

- [`pi05-async/`](pi05-async/) 提供 π0.5 两级异步推理运行时，实现 VLM Prefix 编码、Action Expert 去噪和动作队列的异步调度。
- [`cpu-schedul/`](cpu-schedul/) 提供面向 Autoware Universe 的 CPU 调度示例，对 NDT、EKF、点云、规划和控制进程设置 CPU 绑核以及 Linux `SCHED_FIFO` 或 `SCHED_RR` 策略。

两个组件保持独立依赖和测试边界。仓库不包含模型权重、tokenizer、数据集、实机驱动和安全控制器。

## π0.5 两级异步推理

```bash
cd pi05-async
python -m pip install .
python -m unittest -v
python -m pi05_async demo --parallel --stride 12
```

详细模型要求、回放命令、时序语义和复现边界见 [`pi05-async/README.md`](pi05-async/README.md)。

## Autoware CPU 调度

CPU 子工程是 Autoware Universe 的源码级调度示例，在节点或组件容器启动时设置进程调度策略和 CPU affinity。请在匹配的 ROS 2 与 Autoware 工作空间中构建。详细说明见 [`cpu-schedul/README.md`](cpu-schedul/README.md) 和 [`cpu-schedul/docs/AUTOWARE_CPU_SCHEDULING.md`](cpu-schedul/docs/AUTOWARE_CPU_SCHEDULING.md)。

实时调度通常需要 root 或 `CAP_SYS_NICE` 权限。部署前应在目标平台核对实际生效的调度策略、CPU affinity、CPU 拓扑、节点周期、deadline miss 和延迟分布。

## 许可证

项目采用 Apache-2.0 许可证，见 [LICENSE](LICENSE) 和 [NOTICE](NOTICE)。重新分发前请分别核对模型、LeRobot、tokenizer、数据集和仿真器的上游许可证。
