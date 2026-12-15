# DROID-100 Isaac Sim

## 项目介绍

DROID-100 Isaac Sim 是一个面向具身智能 Agent 的桌面操作仿真与评测项目。项目以本地 DROID-100 的 100 段真实机器人演示为任务来源，将已有场景定义迁移到 Isaac Sim。Agent 根据任务指令和相机观测控制 Franka 机械臂，仿真端用 PhysX 状态检查操作结果。场景涵盖物体抓放、容器内放置、关节操作和布料操作。

同一套场景可以在服务器上单独调试，也可以打包成 Harbor 任务批量评测。每次试验保存判分结果与逐步控制轨迹。通过 Harbor 判分和控制回放的 Agent 交互记录（ATIF）可导出为监督微调（SFT）样本。

```mermaid
flowchart LR
    A["DROID-100 演示"] -->|"核对视频与任务目标"| B["场景与判分条件"]
    B --> C["Isaac Sim · USD / PhysX"]
    C <-->|"观测与关节动作"| D["Agent"]
    C --> E["判分结果与控制轨迹"]
    D --> F["Harbor Agent 交互记录"]
    E --> G["验证与逐步回放"]
    F --> G
    G --> H["SFT JSONL"]
```

## 目录与入口

| 路径 | 用途 |
| --- | --- |
| [`data/datasets/droid_100/`](data/datasets/droid_100/) | 源数据与元信息。任务编号为 `episode_index + 1`。 |
| [`isaac_backend/scenes/`](isaac_backend/scenes/) | `droid_001` 至 `droid_100` 的初始场景、任务目标与判分条件。 |
| [`isaac_backend/`](isaac_backend/) | USD 场景构建、仿真运行、Agent 控制接口、物理判分和 Harbor 打包。 |
| [`tasks/`](tasks/) | 按任务编号组织的自然语言指令。 |
| `jobs/` | 本地生成的 Harbor 任务包、源视频关键帧和服务器试跑产物。 |
| [`training/`](training/) | 逐步回放仿真动作并把合格的 Agent 交互导出为 SFT 数据。 |

[项目指引](docs/project-guide.md)按《RoboUniverse-10K》的方法梳理场景验收、Harbor 批跑和轨迹采集。

## 课堂快速启动

### 1. 从自己的电脑登录

使用教师分配的学生账号和端口。第 1 组在能访问校内网的终端执行以下命令。校外通常需要先连接学校 VPN。首次连接时，请和教师核对 SSH 主机指纹。

```bash
ssh -p 2201 class01@10.62.25.137
```

第 2 至 8 组依次使用账号 `class02` 至 `class08`，端口 `2202` 至 `2208`。登录后运行 `hostname` 和 `whoami`，第 1 组应分别显示 `class-group-01` 和 `class01`。看到 `class01@class-group-01` 提示符后可以直接进入下一步。Podman 启停由服务器管理账号负责。

### 2. 在容器内激活共享环境

每次打开新终端，按完整路径激活环境。登录时如果看到 `EnvironmentNameNotFound: lab`，也可以直接执行以下命令。容器的 Conda 搜索路径未包含共享环境所在目录。

```bash
conda activate /home/ycpy/miniconda3/envs/lab && cd /workspace/rl_training/RoboUniverse
command -v python
python -c 'import torch; print("PyTorch", torch.__version__); print("CUDA available", torch.cuda.is_available()); print("GPU count", torch.cuda.device_count())'
```

Python 应指向 `/home/ycpy/miniconda3/envs/lab/bin/python`，CUDA 应显示 `True`，GPU 数量应为 `1`。课堂依赖已装在共享只读环境中。

### 3. 启动单个仿真任务

在已激活环境的项目根目录执行。默认以无界面模式运行，保留这个终端给仿真进程。

```bash
ISAAC_PYTHON="$(command -v python)" bash isaac_backend/run.sh --task droid_006 --out "jobs/droid_006-direct-$(date +%Y%m%d-%H%M%S)"
```

在同一容器另开一个 SSH 终端，重复第 2 步后检查控制接口。接口默认监听 `127.0.0.1:8000`。

```bash
python isaac_backend/robot_api.py describe
python isaac_backend/robot_api.py observe --camera exterior_image_1_left
```

Agent 可调用 `step` 和 `step_chunk` 推进仿真，再调用 `finish` 提交。关节顺序和单位由 `describe` 返回，输出目录保存 `trajectory.json` 和 `result.json`。

自行部署时，也可以用 `ISAAC_SIM_ROOT` 指向 Isaac Sim 5.1 独立安装目录，或用 `ISAAC_PYTHON` 指定对应的解释器。可用 `ROBOT_API_URL` 配置客户端连接地址。

## 使用 Harbor 批跑

在已配置 NVIDIA Container Toolkit 的 GPU Docker 主机上，从项目根目录执行。需要 Harbor 0.28.0 和 Docker Compose。用 `nvidia-smi -L` 查看显卡，并将 `GPU_UUID` 设为分配给你的显卡 UUID。镜像许可接受后再启动仿真。

```bash
export PATH="$HOME/.local/bin:$PATH"
harbor --version
docker version
docker compose version
nvidia-smi -L
export ISAAC_IMAGE=nvcr.io/nvidia/isaac-sim:5.1.0
export ISAAC_BACKEND_DIR="$PWD/isaac_backend"
export GPU_UUID='GPU-替换为分配卡的UUID'
docker run --rm --gpus "device=$GPU_UUID" --entrypoint nvidia-smi "$ISAAC_IMAGE" -L
docker compose -f jobs/harbor-isaac/droid_006/environment/docker-compose.yaml config
```

先用 `nop` 检查容器启动、产物收集和独立判分。由于它不提交动作，预期奖励为 0。随后用已配置凭据和模型的 Codex 运行同一任务。

```bash
harbor run -p jobs/harbor-isaac/droid_006 -e docker -a nop -n 1
harbor run -p jobs/harbor-isaac/droid_006 -e docker -a codex -n 1
```

将 `-p` 指向 `jobs/harbor-isaac` 可遍历全部任务。每个 trial 启动一个 Isaac Sim 实例，单卡先用 `-n 1`。更新源任务后，可用 `python isaac_backend/package_harbor.py --out jobs/harbor-isaac-next` 打包到新目录。可通过 `HARBOR_ISAAC_AGENT_IMAGE`、`HARBOR_ISAAC_VERIFIER_IMAGE` 指定兼容的 Node 22 Debian、Python 3.12 镜像或镜像站地址。

已有 Oracle 的任务及逐项验收见 [Oracle 状态](docs/oracle-status.md)。仿真容器可用时，可用以下命令跑参考策略并收集独立 verifier 的奖励。

```bash
harbor run -p jobs/harbor-isaac/droid_006 -e docker -a oracle -n 1
```

Codex 通过 `describe`、`observe`、`step`、`step_chunk` 和 `finish` 与仿真交互。Harbor 从仿真容器收集 `simulation-result.json` 与 `simulation-trajectory.json`，独立 verifier 核对任务 ID、结果和轨迹步数后写奖励。仿真异常或产物不一致时，verifier 报错。

截至 2026 年 12 月 13 日，当前课堂 SSH 会话的 Docker CLI 无法连接 Docker 服务。课堂环境可用上一节的共享 Python 直接运行场景。Harbor GPU 试跑需要可访问的 Docker 服务和已配置 GPU 的容器环境。共享多卡主机的选卡方式见 [Docker 运行手册](docs/docker-agent-runbook.md)。

## 导出 SFT 数据

在项目根目录用 Isaac Sim 的 Python 对通过 Harbor 独立验证的 trial 逐步回放。下例中的 `TRIAL` 和 `JOB` 分别指实际的试验目录和批跑结果目录。

```bash
"${ISAAC_PYTHON:-${ISAAC_SIM_ROOT}/python.sh}" -m training.replay_isaac "$TRIAL"
python -m training.train_sft "$JOB" -o data/sft/isaac_droid_atif.jsonl
```

转换脚本只需要 Python 标准库。它把通过验证和回放的 Agent ATIF 转成 `messages` JSONL，保留工具调用、返回结果和媒体引用。回放核对初始与每步的关节位置和速度，以及终局判分。当前环境的回放覆盖物理控制，Agent 工具调用到控制步的映射与相机画面仍需单独核对。

## 评分与验收

- 判分使用 PhysX 位姿、接触、关节状态和布料顶点。完成状态需要连续维持 15 个控制步。
- `droid_042`、`droid_077`、`droid_080`、`droid_084` 的原演示缺少清晰终点或所需操作证据。场景与任务定义已迁移，判分返回具体的阻塞原因。
- 布料场景 `droid_051`、`droid_072`、`droid_091` 使用 PhysX surface deformable，需要服务器运行时提供相关接口。
- 当前目录包含 100 个场景配置和 100 个生成的 Harbor 任务包。2026 年 12 月 13 日的 `droid_006` 服务器试跑完成了取图、控制与提交，保存了 479 步动作和 480 条本体观测。该次试跑未满足方块靠近黑碗及终局连续 15 步稳定条件，判分为失败。记录位于 `jobs/droid_006-server-smoke/`。
- 代表任务的参考正例、布料行为、Harbor GPU 容器和真实 Agent 的端到端评测仍需验收。

可用带 PyArrow 和 FFmpeg 的解释器运行 `python isaac_backend/prepare.py --episode 5`，生成源数据索引和选定场景的三路视频关键帧。
