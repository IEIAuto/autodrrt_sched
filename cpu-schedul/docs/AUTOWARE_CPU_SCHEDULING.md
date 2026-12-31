# Autoware Universe CPU 调度方案说明

## 1. 调度对象

方案覆盖定位、感知、规划和控制链路中的代表性 ROS 2 进程或组件容器。

- NDT Scan Matcher：点云扫描匹配和定位计算。
- EKF Localizer：多源状态估计和定位融合。
- Pointcloud Container：点云相关组件的进程级容器。
- Motion Planning Container：运动规划组件容器。
- Behavior Planning Container：行为规划组件容器。
- Control Container：控制组件容器。

## 2. 调度动作

每个目标进程在启动阶段执行两类资源控制。

1. 设置 Linux 调度策略和优先级。
2. 设置进程 CPU affinity，限制其可运行的 CPU 集合。

这类策略的价值在于减少关键任务在 CPU 集合间迁移，降低与普通后台线程的无序争用，并为定位、规划和控制链路提供更稳定的执行窗口。

## 3. 当前示例的工程实现

调度逻辑位于各节点或组件容器的入口代码中，使用 `sched_setscheduler` 和 `sched_setaffinity`。NDT 与 EKF 采用 `SCHED_RR`，点云和控制容器采用 `SCHED_FIFO`，规划容器采用 `SCHED_RR`。所有当前示例的优先级参数为 60，CPU 集合按 README 中的配置表固定。

## 4. 需要补充的工程化能力

当前代码适合作为节点级调度示例。为了形成可公开复用的 CPU Schedul 组件，还需要补充以下能力。

- 将 affinity、策略、优先级和 deadline 放入 YAML 或 TOML 配置。
- 检查并报告 `sched_setscheduler`、`sched_setaffinity` 的返回值和 `errno`。
- 启动后读取 `/proc/<pid>/sched`、`taskset` 或等价接口，验证实际生效状态。
- 区分进程 affinity 和线程 affinity，避免多线程 executor 只设置主线程。
- 记录节点周期、执行时间、deadline miss、调度延迟和 CPU 迁移次数。
- 对共享 CPU 集合的任务做冲突检查，特别是 EKF/控制和双规划容器。
- 在不同 Orin 核数、容器权限和后台负载下重复测量。

## 5. 结果表述边界

原有实践以降低 Autoware Universe 整体链路延迟和抖动为目标。公开报告应同时给出基线、CPU 配置、节点版本、容器权限、采样窗口、P50/P95/P99、最大值和 deadline miss，避免只展示单次最优结果。
