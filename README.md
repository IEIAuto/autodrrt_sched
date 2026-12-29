# PI05 Async · π0.5 两级异步推理

Experimental Python runtime for tick-aligned PI0.5 LIBERO replay. Two workers
pipeline observation encoding and action decoding. Guided RTC uses normalized
actions while the caller consumes postprocessed actions. CPU demo has no ML
dependencies. Real inference requires a compatible LeRobot checkout and CUDA.

**0.2.0a1 研究预览**。面向已能运行兼容 LeRobot π0.5 的开发者。提供离线回放及进程内接口，不包含实机驱动或控制保护。CPU demo 不调用神经网络和 RTC。禁止把合成输入产生的动作下发给设备。Orin 上的验证结果属于固定模型、输入和环境的小样本研究证据，不构成通用性能保证。

## 1 先验证安装

在仓库根目录运行，Python 3.10+，建议与原模型环境一致使用 3.12。

```bash
python -m pip install -e .
python -m unittest -v
pi05-async demo --stride 12 --parallel
```

不安装也可执行 `python -m pi05_async demo --stride 12 --parallel`。默认 100 tick、9 个任务（stride 12）。输出包括收尾等待时间。host_overlap_ms 是两个工作线程时间区间的交集，含等待和 CPU 工作，无法证明 CUDA kernel 同时运行。

## 2 在自己的机器上接入真实模型

使用本机已跑通基线的 Python 环境。需要 NVIDIA CUDA、对应设备的 PyTorch、NumPy、LeRobot 的 pi 依赖、可用的 tokenizer 资源、完整本地 pi05_libero_finetuned_v044 目录（配置、权重、前后处理器与归一化统计）。模型目录名可变。单独的权重文件不足。仓库不下载模型。可用 CUDA_VISIBLE_DEVICES 选择一张卡。没有绑定 Docker、Jetson 或宿主目录。

原实验 LeRobot 短提交号为 4aaff99。它与权重目录中的 v044 含义不同。若从零准备，先安装设备匹配的 PyTorch，在已有对应提交的 LeRobot 源码仓库中检出该版本并安装其 pi 依赖。以下命令适用于新建副本，公开上游是否包含该提交尚未确认。

```bash
git clone https://github.com/huggingface/lerobot.git ../lerobot-pi05
git -C ../lerobot-pi05 checkout --detach 4aaff99 && python -m pip install -e '../lerobot-pi05[pi]'
python -m pip install -e .
pi05-async inspect
```

若 checkout 失败，使用原实验环境对应的完整 LeRobot 源码副本。发布者可在原 LeRobot 仓库运行 `git rev-parse HEAD`、`git status --short`、`python -m pip freeze`，核对可公开访问的完整版本、工作区修改和依赖，发布前清除私有地址。inspect 检查导入、modeling_pi05.py 的 SHA256 和 CUDA，不检查权重。指纹不同需移植 split.py 和 backend.py 并重新校验。不要直接移除检查。其他 LeRobot 版本、OpenPI/JAX、TensorRT 暂无现成适配。

## 3 回放与验收

从根目录运行。替换 MODEL。合成数据只验证张量形状和代码路径。输出文件必须不存在。

```bash
export MODEL=/path/to/pi05_libero_finetuned_v044
python examples/synthetic.py
args=(replay --model "$MODEL" --input synthetic.npz --prompt "pick up the bowl" --ticks 100)
pi05-async "${args[@]}" --stride 22 --verify
pi05-async "${args[@]}" --stride 12 --parallel --verify
for rtc in off on; do
  pi05-async "${args[@]}" --stride 12 --rtc "$rtc" --output "serial-$rtc.json"
  pi05-async "${args[@]}" --stride 12 --rtc "$rtc" --parallel --output "parallel-$rtc.json"
  python examples/compare.py "serial-$rtc.json" "parallel-$rtc.json"
done
```

--verify 对每个任务用同一噪声和引导条件调用原生 predict_action_chunk，比较归一化动作，绝对与相对容差均为 1e-4。此模式增加推理量，不能用于测速。compare.py 比较最终动作。失败时先检查模型、精度、预处理和缓存交接。四组使用相同输入、步长、任务和噪声，固定噪声种子为 42 + 观测 tick。RTC off 仍使用相同换块策略。

真实数据为单任务 NPZ，每行对应一个控制 tick，N 不小于 ticks。image、wrist 均为与训练方向一致的 uint8 RGB [N,256,256,3]，分别对应主相机和腕部。state 为有限浮点 [N,8]，按该 LIBERO 策略的状态顺序和单位提供。prompt 全程固定。输出 JSON 中 actions 为后处理后的 [ticks,7]，trace 为单调时钟秒。回放没有环境反馈，任务成功率需单独跑仿真。

## 4 时序与移植

- 一级由两个单线程执行器驱动。并行模式下 VLM 和 AE 各用一条 CUDA stream，独立模型对象共享冻结参数。编码结束同步生产流，按 tick 和模型身份核对后交给该任务的 AE。严禁训练、热更新权重、跨任务复用缓存。显存不足先去掉 --parallel。
- 二级由调用线程消费动作。第 0 步等待种子块，以后每 S 步取一次新观测，旧块继续执行。第 t 步提交的块在 t+D 步切换并从索引 D 开始。RTC 使用尚未执行的归一化轨迹，控制端只收到后处理结果。若前一任务尚未换块，引导序列拼接旧块的 D-S 步和前一任务索引 D 以后的动作。
- 默认 D=16、H=24、S=22，50 步块剩余 28 步时提交。新实验 S=12 时，第 12 步提交的块第 28 步切换，第 24 步即可编码下一帧。重叠机会只有 4 步，实际能否重叠取决于 AE 时长。更高请求频率可能造成积压。要求 0<D<H≤50-S 且 2S≥D。
- 默认离线模式在换块时等待。加 --period-ms 50 可按 20 Hz 尝试回放，种子后计时，到换块点仍未完成就报 TimeoutError 并终止本轮。Python 时钟无硬实时保证。根据实际周期和测得的延迟调整 D/H/S，检查超时和动作连续性。性能对比要排除预热、验证和收尾，用 GPU profiler 确认实际重叠。历史局部收益不代表本版性能。
- 进程内调用如下。observe(t) 在调用线程返回独占的单帧字典 image、wrist、state、prompt。调用方负责节拍和仿真反馈。每个 episode 新建 Pipeline。异常后关闭本轮，退出上下文会等待后台工作结束。

```python
from pi05_async.backend import Libero
from pi05_async.runtime import Pipeline

model = Libero(model_path, horizon=24, rtc=True, parallel=True, verify=False)
with Pipeline(model, delay=16, horizon=24, stride=12, overlap=True) as pipeline:
    for tick in range(100):
        action = pipeline.step(observe, wait=True)
        simulator.step(action)
```

其他模型可实现 size、encode(key, obs)、decode(key, token, old, delay, horizon)。decode 返回两条等长序列 (raw, processed)，old 是按当前观测对齐的 raw 列表。后台必须在返回前确保设备数据可读。相对动作需要重新锚定，现有适配器拒绝这种配置。

## 发布前

运行 CPU CI 和目标卡四组测试，记录完整依赖版本、硬件、显存峰值和误差。核实模型来源和使用条件，确认项目代码的授权与 Apache-2.0 选择。仅提交本目录源码和文档。详见 LICENSE 与 NOTICE。
