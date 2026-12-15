# DROID-100 Isaac Sim 项目指引

本指引以《RoboUniverse-10K》为方法依据，目标是将已有 DROID-100 迁移场景做成可运行、可判分、可复查的机器人 Agent 任务，并从通过验收的交互中采集训练数据。首个里程碑是在服务器上用 `droid_006` 跑通单任务，再用同一个任务验证 Harbor 批跑入口。

## 1. 论文方法如何落地

| 论文方法 | 当前项目入口 | 本项目的实施要求 |
| --- | --- | --- |
| 从真实操作视频重建可交互场景 | [数据索引与抽帧](../isaac_backend/prepare.py)、[场景定义](../isaac_backend/scenes/)、[USD 构建](../isaac_backend/scene.py) | 对照原视频核查任务相关物体、初始关系、操作过程和目标状态。现有场景可作为重建起点。修改尺寸、碰撞体、质量、摩擦或关节后，重新渲染并验证物理行为。 |
| Builder Agent 结合渲染和仿真反馈反复修正场景 | [Isaac Sim 运行时](../isaac_backend/runtime.py) | 为每类任务建立参考动作，用来证明场景可解。参考运行保存来源和配置，供场景诊断与判分回归。 |
| 用程序化 verifier 判定任务完成 | [物理判分](../isaac_backend/verify.py)、[Harbor 打包](../isaac_backend/package_harbor.py) | 每项任务写出可观察的判分条件，并用成功例与近似失败例验证。Isaac Sim 中的 verifier 读取物理状态，Harbor 的独立容器核对任务编号后把结果映射为奖励。 |
| 让 Agent 在环境中交互，采集轨迹用于监督微调（SFT），在留出任务上评测 | [控制接口](../isaac_backend/robot_api.py)、[Harbor 任务](../jobs/harbor-isaac/) | 固定 Agent 的可见信息、动作接口和预算。采集真实 Agent 决策及动作，完成判分与回放核对后再导出。训练和留出评测按任务来源分组。 |

论文还介绍了用于辅助重建的 SAM 3.1、DA3 和资产检索。当前目录的入口是既有场景 JSON 到 USD 的迁移链路。可以先用多视角证据修正已有场景，等人工瓶颈明确后再针对性接入自动重建工具。论文中的 SFT 是后续实验依据，强化学习可在采集与评测稳定后另设实验。见[论文正文](https://arxiv.org/html/2611.31002v1)及[附录中的 Builder Agent 提示词](https://arxiv.org/html/2611.31002v1#S9.SS2)。

## 2. 在服务器上跑通首个任务

以下命令从项目根目录执行。运行端使用项目按 Isaac Sim 5.1 API 编写的入口。抽帧解释器需要 PyArrow 和 FFmpeg。

### 2.1 核对真实演示

```bash
python isaac_backend/prepare.py --episode 5 --out jobs/droid_006-source
```

脚本写出全量 episode 索引 `manifest.json`，以及 `droid_006` 三路视频的起、中、末关键帧。任务编号等于原始 `episode_index + 1`。先核对绿色方块和黑碗的位置、桌面支撑和末端落点，再按索引回看完整操作，确认关键帧之间的接触、移动与松手过程。

### 2.2 启动仿真并查看相机

在第一个终端启动服务器。把安装路径替换为实际路径。使用 Python 包安装时，设置 `ISAAC_PYTHON` 为对应解释器。

```bash
ISAAC_SIM_ROOT=/path/to/isaac-sim ./isaac_backend/run.sh \
  --task droid_006 --out jobs/droid_006-direct
```

在同一服务器的另一个终端运行以下命令。启动日志应出现 `Ready droid_006`，相机命令应返回 PNG 路径。

```bash
python isaac_backend/robot_api.py describe
python isaac_backend/robot_api.py observe \
  --camera exterior_image_1_left --camera wrist_image_left \
  --images jobs/droid_006-direct/images
```

控制动作包含 9 个关节位置目标，前 7 个手臂关节以弧度表示，后 2 个夹指以米表示。以 `describe` 返回的顺序和限位为准。Python 客户端的 `step(action)` 和 `step_chunk(actions)` 推进仿真，单批最多 60 步。默认上限是 4500 个控制步和 420 秒，可通过启动参数调整。每次试验使用独立输出目录，重新启动以重置场景。

### 2.3 查验参考运行与判分

1. 用参考控制通过公开接口完成接近、夹取、搬运和释放。记录动作，保留相机画面。检查方块确实随夹持移动，释放后留在碗旁并得到支撑。
2. `droid_006` 的现有 `near` 条件要求方块相对黑碗的局部水平坐标距配置目标偏移不超过 5 厘米，方块比初始状态靠近黑碗超过 2.5 厘米，同时满足支撑与高度条件。最后连续 15 个控制步都须满足完整任务判分。
3. 在动作完成并维持条件后运行 `python isaac_backend/robot_api.py finish`。检查输出目录中的 `result.json` 和 `trajectory.json`。参考运行应得到 `success: true`，轨迹应包含初始本体观测及每步动作后的本体观测。
4. 重新启动一局做负例。先试原地提交，再试把方块放到目标区外或只靠近但未获得支撑。分别确认失败条目与预期对应。检查回放中的穿模、瞬移、悬空和误接触。

### 2.4 用 Harbor 运行一次 Codex Agent

按 [README 的 Harbor 入口](../README.md#使用-harbor-批跑)检查 Docker 服务、Compose 和容器内 GPU，再跑 `droid_006` 的 `nop` 和 Codex 试验。

修改场景任务描述、公开接口或打包模板后，使用 `python isaac_backend/package_harbor.py --out jobs/harbor-isaac-next` 生成到一个尚不存在的目录，然后让 `-p` 指向新包中的任务。检查仿真容器就绪、Agent 能取图和推进动作、提交后能收集 `simulation-result.json` 与 `simulation-trajectory.json`，以及 verifier 的奖励与结果一致。

## 3. 按里程碑扩大覆盖

| 阶段 | 任务 | 进入下一阶段的验收条件 |
| --- | --- | --- |
| M1 单任务闭环 | `droid_006` | 直接启动与 Harbor 均能取图和执行动作。参考正例通过，负例失败。真实 Agent 的结果和轨迹可以追溯，失败时可定位到环境、控制、判分或策略。 |
| M2 代表任务 | 在碗旁放置、容器内放置、关节操作和布料中各挑一例。容器可用 `droid_003`，布料可用 `droid_051`。 | 每个代表任务有实拍对照、参考正例、边界负例和完整回放。布料单独核验服务器的 PhysX surface deformable 接口及顶点判分。 |
| M3 DROID-100 批跑 | 冻结场景和 verifier 版本，先小批量试跑，再扩大并发与覆盖。 | 每次运行记录任务、模型、配置、耗时、结果和失败原因。对 `droid_042`、`077`、`080`、`084` 保留源证据阻塞状态，直到得到足以定义任务的证据。 |
| M4 轨迹导出与评测 | 采集真实 Codex Agent 的 DROID 任务交互，做小规模 SFT 或作为 Agent 评测基线。 | 导出的每条成功样本通过判分、逐步回放与观测对齐检查。冻结训练与留出清单，在相同控制协议及预算下报告结果。 |

## 4. 轨迹验收与实验记录

- **关联两种轨迹。** Harbor 的 Agent 交互记录用于还原模型看到的消息、图像和工具调用。仿真的 `trajectory.json` 记录动作及本体观测，`observe` 返回的相机图片需要另行留存并关联到调用时的控制步。保存任务 ID、试验 ID、场景版本、运行时版本和初始配置。
- **逐步回放。** 用相同任务和初始配置重启，把动作按原顺序通过公开接口重放，核对控制步、观测顺序、关键物理事件及最终判分。检查 `len(observations) == len(actions) + 1`。为连续数值声明容差，并记录最大偏差。训练导出只收录通过验收的真实 DROID Agent 样本，参考控制记录用于诊断。
- **防止数据泄漏。** 按源场景或演示来源划分训练集与留出集，把同源扰动、重试和回放放在同一组。先冻结留出清单，再开展采集和模型调参。
- **报告分母。** 同时记录总任务数、源证据阻塞数、基础设施失败数、完成判分试验数以及成功数。报告全计划口径与完成判分口径，在适用任务上另列抓取、搬运、释放及稳定通过数，并写明每项的分母。对重复试验一并记录每个任务的试验次数。
- **处理常见故障。** 服务未就绪时先看 Isaac Sim 启动日志及资产加载，画面为空时检查相机名与渲染后端。参考动作完成但得分为零时，查看 `failures`、最后 15 步的物理条件与回放。结果仍显示 `episode unfinished` 时，检查 `finish` 是否在时间预算内执行。

2026 年 12 月 13 日的 `droid_006` 服务器试跑已保存相机画面、动作轨迹与判分结果，记录位于 `jobs/droid_006-server-smoke/`。该次试跑判分为失败，M1 仍需验证参考正例、边界负例和 Harbor Agent 运行。运行入口见[项目 README](../README.md)。
