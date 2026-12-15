# DROID-100 Isaac Sim 服务器 Docker 运行方案

> 交给接手 Agent 的指令：在已授权的服务器上按下文启动一个 `droid_006` 仿真实例，读取任务说明和相机画面，通过公开 API 操作机械臂并提交。保存本次的截图、判分、轨迹和容器日志。汇报实际判分及产物路径。如果用户要求独立判分或 ATIF，走第 5 节。

## 1. 确认执行位置和 GPU

在拥有 Docker 访问权限、已配置 NVIDIA Container Toolkit 的 Linux x86_64 GPU 宿主机上执行。当前项目 README 中的课堂 SSH 入口会进入预先分配的课堂容器。若接手 Agent 只有该入口，使用 [README 的课堂启动命令](../README.md#课堂快速启动)。要执行下文的 Docker 路线，需要使用已获授权的宿主机执行入口。

进入服务器上的项目根目录。若项目尚未同步，首跑需要 `isaac_backend/`、`tasks/droid_006/` 和本文件。Harbor 路线还需要同步 `jobs/harbor-isaac/droid_006/`。直接仿真从 `isaac_backend/scenes/droid_006.json` 读取场景，无需传输 DROID 原始视频或安装项目的 pip 版 Isaac Sim。

```bash
hostname
whoami
uname -m
docker version
docker compose version
nvidia-smi -L
nvidia-smi --query-gpu=index,uuid,name,memory.used,memory.total,utilization.gpu --format=csv
test -f isaac_backend/scenes/droid_006.json
test -f isaac_backend/robot_api.py
```

挂载路径必须能由运行 Docker 的主机访问。将 `GPU_UUID` 设为上一步查到的已分配显卡 UUID。使用 NVIDIA 镜像前先确认接受其许可条款。服务器已有同版本镜像时直接复用。

```bash
export ISAAC_IMAGE=nvcr.io/nvidia/isaac-sim:5.1.0
export GPU_UUID='GPU-替换为分配卡的UUID'

docker image inspect "$ISAAC_IMAGE" >/dev/null || docker pull "$ISAAC_IMAGE"
docker run --rm --gpus "device=$GPU_UUID" --entrypoint nvidia-smi "$ISAAC_IMAGE" -L
```

GPU 检查应只列出分配给本次任务的卡。镜像拉取失败时记录 NGC 的报错，检查服务器出网或使用服务器已经提供的 Isaac Sim 5.1 镜像。GPU 检查失败时记录宿主机和容器的 `nvidia-smi` 输出，交给服务器管理员核对驱动和 NVIDIA 容器运行时。

## 2. 启动单个 Docker 仿真

以下命令以服务器同一主机上的 Agent 为例，宿主机用 `127.0.0.1:18000` 访问仿真。端口被占用时换一个空闲端口。首跑给 Agent 留 1800 秒，计时从仿真初始化完成开始。每次重跑重新执行本节，生成独立目录。

```bash
export ROBOT_PORT=18000
export ROBOT_API_URL="http://127.0.0.1:$ROBOT_PORT"
export NO_PROXY="127.0.0.1,localhost${NO_PROXY:+,$NO_PROXY}"
export no_proxy="$NO_PROXY"
mkdir -p "$PWD/jobs"
export RUN_DIR="$(mktemp -d "$PWD/jobs/droid_006-docker-XXXXXXXX")"
test -n "$RUN_DIR" || exit 1
export SIM_CONTAINER="isaac-$(basename "$RUN_DIR")"

mkdir "$RUN_DIR/state" "$RUN_DIR/images"

docker run -d --name "$SIM_CONTAINER" \
  --gpus "device=$GPU_UUID" \
  -e ACCEPT_EULA=Y -e PRIVACY_CONSENT=N -e NVIDIA_DRIVER_CAPABILITIES=all \
  --mount "type=bind,source=$PWD/isaac_backend,target=/backend,readonly" \
  --mount "type=bind,source=$RUN_DIR/state,target=/state" \
  -p "127.0.0.1:$ROBOT_PORT:8000" \
  --entrypoint /isaac-sim/python.sh "$ISAAC_IMAGE" \
  /backend/run.py --task droid_006 --host 0.0.0.0 --out /state --seconds 1800

printf '容器=%s\n产物=%s\nAPI=%s\n' "$SIM_CONTAINER" "$RUN_DIR" "$ROBOT_API_URL"
curl --noproxy '*' --fail --silent --show-error \
  --retry 120 --retry-delay 5 --retry-connrefused --max-time 3 \
  "$ROBOT_API_URL/health"
```

就绪响应为 `{"ready": true}`。等待期间可另开终端用 `docker logs --tail 100 <容器名>` 检查初始化。若日志显示 Franka 或 USD 资源加载失败，检查容器到 NVIDIA 资产端点的网络，以及服务器是否有预置资产缓存。若容器已经退出，查看 `docker inspect --format '{{json .State}}' <容器名>` 和日志。

## 3. 让接手 Agent 操作并提交

打开 `tasks/droid_006/instruction.md` 核对目标。该任务要求把绿色方块移到黑碗旁的桌面。使用宿主机的 Python 3 运行项目自带客户端，它只依赖标准库。另开终端时，从第 2 节打印的值恢复 `ROBOT_API_URL` 和 `RUN_DIR`，并把回环地址加入代理例外。

```bash
python3 isaac_backend/robot_api.py describe | tee "$RUN_DIR/describe.json"
python3 isaac_backend/robot_api.py observe \
  --camera exterior_image_1_left --camera exterior_image_2_left --camera wrist_image_left \
  --images "$RUN_DIR/images/before" | tee "$RUN_DIR/before.json"
```

- 用 `describe` 返回的关节顺序和限位生成动作。每步为 9 个关节位置目标，7 个臂关节用弧度，2 个夹指关节用米。
- 接手 Agent 生成动作后，可执行 `python3 isaac_backend/robot_api.py step-chunk "$RUN_DIR/actions.json"`。文件内容是动作数组，每批最多 60 步。Agent 也可在项目根目录导入 `isaac_backend.robot_api`，调用 `describe()`、`observe(cameras)`、`step(action)`、`step_chunk(actions)` 和 `finish()`。
- 操作期间保存抓取、抬起和放置的画面。释放方块后继续发控制步并观察稳定性。判分要求任务条件在终局连续维持 15 个控制步，等待时间本身不会推进物理。
- 在终局提交一次 `finish`。若失败，读取判分中的原因。需要再试时，收集现有试验产物后用新容器启动新回合。

```bash
python3 isaac_backend/robot_api.py observe \
  --camera exterior_image_1_left --camera exterior_image_2_left --camera wrist_image_left \
  --images "$RUN_DIR/images/after" > "$RUN_DIR/after.json"
python3 isaac_backend/robot_api.py finish
python3 -m json.tool "$RUN_DIR/state/result.json"
```

## 4. 验收和清理

用 `result.json` 的 `success` 字段判定任务成功，报告 `failures` 或 `reason`。检查动作非空、步数一致、观测包含初始状态。若还没提交，文件会显示 `episode unfinished`，此时轨迹可能仍为空。

```bash
python3 - "$RUN_DIR/state" <<'PY'
import json
import sys
from pathlib import Path

state = Path(sys.argv[1])
result = json.loads((state / "result.json").read_text())
trajectory = json.loads((state / "trajectory.json").read_text())
steps = len(trajectory["actions"])
observations = len(trajectory["observations"])
print(result)
print(f"actions={steps}, observations={observations}")
if steps <= 0 or steps != result.get("steps") or observations != steps + 1:
    raise SystemExit("轨迹缺失或步数不一致")
PY
docker logs "$SIM_CONTAINER" > "$RUN_DIR/sim.log" 2>&1
docker stop "$SIM_CONTAINER" && docker rm "$SIM_CONTAINER"
```

汇报容器是否就绪、三路图像是否可读、控制是否推进、判分是否成功、动作和观测条数、失败原因及产物目录。项目已有的 `jobs/droid_006-server-smoke/` 记录显示取图和控制走通，479 步动作对应 480 条观测，任务因方块距黑碗过远及终局稳定条件未满足而失败。本次结果以新目录内的文件为准。

## 5. 用 Harbor 跑其他 Agent

需要 Harbor 独立 verifier、Agent ATIF 或后续 SFT 时，用已生成的 Harbor 任务包。如果前面启动过直接仿真实例，先按第 4 节收集日志并释放 GPU。先在服务器上运行 `harbor run --help`，确认该版本支持接手 Agent 的名字或自定义适配器。按该 Agent 的方式提前配置凭据。

```bash
export ISAAC_IMAGE=nvcr.io/nvidia/isaac-sim:5.1.0
export ISAAC_BACKEND_DIR="$PWD/isaac_backend"
export HARBOR_AGENT='替换为实际Agent名'

docker compose -f jobs/harbor-isaac/droid_006/environment/docker-compose.yaml config
harbor run -p jobs/harbor-isaac/droid_006 -e docker -a "$HARBOR_AGENT" -n 1 -o jobs/harbor-agent-runs
```

Compose 默认请求一张 GPU。在共享多卡宿主机上，把任务副本的 Compose 配置中的 `count: 1` 替换为 `device_ids: ["已分配 GPU 的 UUID"]`，再对副本执行配置检查和运行。用 `-n 1` 先跑单个试验。任务包给 Agent 420 秒，仿真命令设为 600 秒。延长试验时，在任务包副本里一起调整 `[agent].timeout_sec` 和 `--seconds`，并留出 Agent 初始化时间。

Harbor 将导出仿真结果和轨迹，独立 verifier 负责写奖励。采集 SFT 时应保存接手 Agent 实际产出的 ATIF，并按 [项目 README 的回放与导出步骤](../README.md#导出-sft-数据)验收。直接 Docker 路线记录的是 API 控制动作与本体观测。

参考 [NVIDIA Isaac Sim 5.1 容器文档](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/installation/install_container.html)和 [Docker Compose GPU 文档](https://docs.docker.com/compose/how-tos/gpu-support/)。
