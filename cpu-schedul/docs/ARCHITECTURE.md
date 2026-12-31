# CPU Schedul 架构草案

## 目标

统一管理 AutoDRRT 运行时的 CPU 任务、线程、优先级、CPU affinity、时间片和 deadline，向上提供可观测的任务提交接口，向下适配 Linux/AGX Orin 的 CPU 资源控制能力。

## 分层

```text
应用 / 模型运行时
        │
任务提交与调度 API
        │
调度核心（任务、队列、时钟、状态机）
        ├── 策略层（Priority / RR / Deadline）
        ├── 资源层（Affinity / CPU Set / 线程属性）
        └── 观测层（事件 / 指标 / trace）
        │
Linux / Orin CPU 后端
```

## 计划接口

- `TaskSpec`：任务名称、优先级、周期、deadline、资源需求和回调。
- `Scheduler`：提交、取消、暂停、恢复和关闭任务。
- `Policy`：选择下一任务的策略接口。
- `ResourceBackend`：查询 CPU 资源并应用绑核和线程属性。
- `TelemetrySink`：输出任务提交、开始、完成、抢占和超时事件。

## 待接入文件

用户提供 CPU Schedul 现有代码后，先进行目录映射、依赖清单、接口边界和运行方式核对，再决定是否保留现有模块名称。不会直接覆盖 `pi05-async/` 或上游 LeRobot 代码。
