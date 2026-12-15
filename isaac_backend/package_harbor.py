"""Package all migrated DROID episodes for Harbor Docker Compose."""
import argparse
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent

COMPOSE = """services:
  main:
    build:
      context: .
      args:
        AGENT_BASE_IMAGE: ${HARBOR_ISAAC_AGENT_IMAGE:-docker.io/library/node:22-bookworm-slim}
    environment:
      ROBOT_API_URL: http://simulation:8000
    networks: [default, robot]
    depends_on:
      simulation:
        condition: service_healthy
  simulation:
    image: ${ISAAC_IMAGE:?Set ISAAC_IMAGE to the installed Isaac Sim container image}
    entrypoint: ["/isaac-sim/python.sh", "/backend/run.py"]
    command: ["--task", "TASK_ID", "--host", "0.0.0.0", "--out", "/state", "--seconds", "600", "--disable-health-endpoint"]
    environment:
      ACCEPT_EULA: "Y"
      PRIVACY_CONSENT: "N"
    volumes:
      - type: bind
        source: ${ISAAC_BACKEND_DIR:?Set ISAAC_BACKEND_DIR to the absolute isaac_backend path}
        target: /backend
        read_only: true
        bind:
          create_host_path: false
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
    networks: [robot, assets]
    healthcheck:
      test: [CMD, bash, -c, "exec 3<>/dev/tcp/127.0.0.1/8000"]
      interval: 5s
      timeout: 3s
      retries: 90
networks:
  robot:
    internal: true
  assets: {}
"""

CONFIG = """schema_version = "1.4"

[[artifacts]]
source = "/state/result.json"
destination = "simulation-result.json"
service = "simulation"

[[artifacts]]
source = "/state/trajectory.json"
destination = "simulation-trajectory.json"
service = "simulation"

[metadata]
task = "TASK_ID"

[agent]
timeout_sec = 420

[verifier]
environment_mode = "separate"
timeout_sec = 30

[environment]
build_timeout_sec = 900
"""

DOC = """
用 `python -m robot_api describe` 查看关节顺序、限位、控制周期与相机。每步输入 9 个关节位置目标，手臂为弧度，两侧夹指为米。

- `python -m robot_api observe --camera exterior_image_1_left --images /tmp/robot` 保存画面。
- Codex 仅通过五个公共 API 与仿真交互：`describe()`、`observe(cameras)`、`step(action)`、`step_chunk(actions)` 和 `finish()`。可用 `save_images(obs, directory)` 把观测返回的图像保存到本地。
- 一批最多 60 步。通过发送动作推进物理，观察返回已测量关节值。
- 完成后先执行足够的控制步让物体稳定，再调用 `python -m robot_api finish`。提交后判分器会检查真实仿真结果。
"""

TEST = """#!/bin/sh
set -eu
mkdir -p /logs/verifier
python - <<'GRADE'
import json
from pathlib import Path

state = Path("/state")
result = json.loads((state / "result.json").read_text())
trajectory = json.loads((state / "trajectory.json").read_text())
if result.get("task") != "TASK_ID" or trajectory.get("task") != "TASK_ID":
    raise ValueError("Unexpected simulation task in collected artifacts")
if result.get("reason") == "simulator exception":
    raise RuntimeError("Simulator failed before submission")
if type(result.get("success")) is not bool:
    raise ValueError("Simulation verdict is missing a boolean success field")

actions = trajectory["actions"]
observations = trajectory["observations"]
if not isinstance(actions, list) or not isinstance(observations, list):
    raise ValueError("Invalid simulation trajectory")
if result.get("reason") == "episode unfinished":
    if result["success"] or actions or observations:
        raise ValueError("Inconsistent unfinished episode")
elif result.get("steps") != len(actions) or len(observations) != len(actions) + 1:
    raise ValueError("Simulation verdict and trajectory step counts disagree")

Path("/logs/verifier/reward.txt").write_text(f"{int(result['success'])}\\n")
GRADE
"""


def package(output):
    output.mkdir(parents=True, exist_ok=False)
    for specfile in sorted((ROOT / "scenes").glob("droid_*.json")):
        name = specfile.stem
        spec = json.loads(specfile.read_text())
        task = output / name
        env = task / "environment"
        verifier = task / "tests"
        env.mkdir(parents=True)
        verifier.mkdir()
        (task / "instruction.md").write_text(f"# {name}\n\n{spec['task']['instruction']}\n{DOC}")
        (task / "task.toml").write_text(CONFIG.replace("TASK_ID", name))
        (env / "docker-compose.yaml").write_text(COMPOSE.replace("TASK_ID", name))
        (env / "Dockerfile").write_text(
            "ARG AGENT_BASE_IMAGE=docker.io/library/node:22-bookworm-slim\n"
            "FROM ${AGENT_BASE_IMAGE}\n"
            "RUN apt-get update && apt-get install -y --no-install-recommends python3 git "
            "&& rm -rf /var/lib/apt/lists/*\n"
            "WORKDIR /app\nCOPY robot_api.py /app/robot_api.py\n"
            "ENV PYTHONPATH=/app\n"
        )
        shutil.copyfile(ROOT / "robot_api.py", env / "robot_api.py")
        test = verifier / "test.sh"
        test.write_text(TEST.replace("TASK_ID", name))
        test.chmod(0o755)
        (verifier / "Dockerfile").write_text(
            "ARG VERIFIER_BASE_IMAGE=docker.io/library/python:3.12-slim\n"
            "FROM ${VERIFIER_BASE_IMAGE}\n"
            "COPY test.sh /tests/test.sh\n"
        )
        (verifier / "docker-compose.yaml").write_text(
            "services:\n  main:\n    build:\n      context: .\n      args:\n"
            "        VERIFIER_BASE_IMAGE: ${HARBOR_ISAAC_VERIFIER_IMAGE:-docker.io/library/python:3.12-slim}\n"
        )
        oracle_dir = ROOT / "oracle"
        actions = oracle_dir / f"{name}.json"
        if actions.is_file():
            solution = task / "solution"
            solution.mkdir()
            shutil.copy2(oracle_dir / "solve.sh", solution / "solve.sh")
            shutil.copyfile(oracle_dir / "replay.py", solution / "replay.py")
            shutil.copyfile(actions, solution / "actions.json")
    print(f"Packaged {len(list(output.iterdir()))} tasks at {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("jobs/harbor-isaac"))
    package(parser.parse_args().out)
