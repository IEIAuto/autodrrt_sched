# AutoDRRT CPU Schedul

AutoDRRT 的 CPU 异构资源调度子工程，来源于基于 Autoware Universe 的 CPU 调度实践。该子工程与 `pi05-async/` 两级异步推理调度工程并列，用于对自动驾驶感知、定位、规划和控制链路中的关键 ROS 2 进程进行 CPU 资源编排。

## 功能概述

在 Autoware Universe 中，NDT Scan Matcher、EKF Localizer、点云处理、规划和控制节点会同时争用 CPU。原有调度方案在节点或组件容器启动阶段设置 Linux 线程调度策略和 CPU affinity，将关键任务固定到指定 CPU 集合，并按任务实时性选择 `SCHED_FIFO` 或 `SCHED_RR`。通过减少关键节点之间的无序迁移和资源争用，降低感知到控制链路中的调度抖动，提升端到端响应的稳定性。

当前导入的代码是可复现的 Autoware Universe 修改版示例，包含 NDT、EKF 和三个自定义组件容器。它展示了 CPU 绑核与调度策略注入的位置，后续可以继续扩展为通用 CPU 调度器和统一配置接口。

## 当前调度配置

| 任务或容器 | 调度策略 | 优先级 | CPU affinity | 作用 |
|---|---|---:|---|---|
| `ndt_scan_matcher` | `SCHED_RR` | 60 | `{1,2}` | 点云定位与扫描匹配 |
| `ekf_localizer` | `SCHED_RR` | 60 | `{5,6}` | 状态估计与定位融合 |
| `custom_pointcloud_container` | `SCHED_FIFO` | 60 | `{3,4}` | 点云组件容器 |
| `custom_motion_planning_container` | `SCHED_RR` | 60 | `{7}` | 运动规划组件容器 |
| `custom_behavior_planning_container` | `SCHED_RR` | 60 | `{7}` | 行为规划组件容器 |
| `custom_control_container` | `SCHED_FIFO` | 60 | `{5,6}` | 控制组件容器 |

当前配置中，EKF 与控制容器共享 CPU `{5,6}`，两个规划容器共享 CPU `{7}`。这些共享关系是原有示例的一部分，发布前应结合实际核数、线程数和周期 deadline 重新评估，不能直接视为所有平台的最佳配置。

## 目录结构

```text
cpu-schedul/
├── autoware_universe_cpu/       # 导入的 Autoware Universe 调度示例
│   ├── ndt_scan_matcher/
│   ├── ekf_localizer/
│   ├── custom_pointcloud_container/
│   ├── custom_planning_container/
│   └── custom_control_container/
├── configs/                     # 通用 CPU 调度配置预留
├── docs/                        # 架构和设计文档
├── examples/                    # 最小使用示例预留
├── runs/                        # 调度实验日志和结果
├── src/cpu_schedul/             # 通用调度器实现预留
│   ├── core/
│   ├── policies/
│   ├── backends/
│   └── telemetry/
├── tests/
└── tools/
```

## 调度实现方式

当前示例在 ROS 2 进程启动后调用 Linux 调度接口。

```cpp
sched_setscheduler(0, SCHED_FIFO, &sched_param);
sched_setaffinity(0, sizeof(cpuset), &cpuset);
```

其中，`SCHED_FIFO` 适合对连续执行和低调度抖动敏感的容器，`SCHED_RR` 适合需要在相同优先级任务之间轮转的容器。当前示例直接在节点进程中设置策略和绑核，后续通用化时建议抽取为配置驱动的资源后端，并检查系统调用返回值、记录失败原因和输出实际生效的 affinity 与调度策略。

## 构建与运行边界

`autoware_universe_cpu/` 下的包是 ROS 2/Autoware Universe 代码，应该在对应的 Autoware 工作空间和容器中构建。当前本机项目只完成源码归档和架构整理，没有在本目录中重新编译、启动 Autoware 或修改真实车辆进程。

实时调度策略通常需要 root 权限或 `CAP_SYS_NICE`。在没有相应权限时，`sched_setscheduler` 可能失败。正式实验应记录硬件型号、CPU 在线状态、容器权限、实际 affinity、调度策略、优先级、节点周期、端到端延迟和抖动统计。

## 与 pi05-async 的关系

- `cpu-schedul/` 负责 AutoDRRT 的通用 CPU 资源管理和 Autoware 节点调度。
- `pi05-async/` 负责 π0.5 VLA 模型的 VLM、Prefix Cache、Action Expert 和动作队列两级异步调度。
- 两者保持独立目录和独立测试边界，后续可通过 CPU 资源接口与模型运行时接口进行系统级集成。

