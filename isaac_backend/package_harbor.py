"""Package all migrated DROID episodes for Harbor Docker Compose."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
SIMULATION_IMAGE = "nvcr.io/nvidia/isaac-sim@sha256:f3563cb2ba0c18af0b2fb321360dcb73a917b899f879e3213623d6bee484fa54"
AGENT_BASE = "public.ecr.aws/docker/library/node@sha256:bb1bfa8eeb0ecbb463fc52f1b689d147b73f53cc57ab6cf0d22eb27504e27070"
VERIFIER_BASE = "public.ecr.aws/docker/library/python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"

AGENT_DOCKERFILE = """FROM BASE_IMAGE_REF
RUN if ! (git --version && python3 -c "import numpy, scipy" && python -c "import numpy, scipy"); then \\
        apt-get update && apt-get install -y --no-install-recommends \\
            python3 python-is-python3 python3-numpy python3-scipy git ca-certificates \\
        && rm -rf /var/lib/apt/lists/*; \\
    fi && python -c "import numpy, scipy"
WORKDIR /app
COPY robot_api.py /app/robot_api.py
ENV PYTHONPATH=/app
RUN npm install -g @openai/codex@0.177.4 && codex --version
"""

VERIFIER_DOCKERFILE = """FROM BASE_IMAGE_REF
COPY --chmod=755 test.sh /tests/test.sh
"""

COMPOSE = """services:
  main:
    image: AGENT_IMAGE_REF
    pull_policy: never
    environment:
      ROBOT_API_URL: http://simulation:8000
    networks: [default, robot]
    depends_on:
      simulation:
        condition: service_healthy
  simulation:
    image: ${ISAAC_IMAGE:-SIMULATION_IMAGE_REF}
    pull_policy: missing
    entrypoint: ["/isaac-sim/python.sh", "/backend/run.py"]
    command: ["--task", "TASK_ID", "--host", "0.0.0.0", "--out", "/state", "--seconds", "1200", "--disable-health-endpoint"]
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
timeout_sec = 1020

[verifier]
environment_mode = "separate"
timeout_sec = 30

[verifier.env]
DROID_TASK_ID = "TASK_ID"

[verifier.environment]
docker_image = "VERIFIER_IMAGE_REF"

[environment]
docker_image = "AGENT_IMAGE_REF"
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
import os
from pathlib import Path

state = Path("/state")
result = json.loads((state / "result.json").read_text())
trajectory = json.loads((state / "trajectory.json").read_text())
task = os.environ["DROID_TASK_ID"]
if result.get("task") != task or trajectory.get("task") != task:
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
else:
    if type(result.get("steps")) is not int or result["steps"] != len(actions) or len(observations) != len(actions) + 1:
        raise ValueError("Simulation verdict and trajectory step counts disagree")
    if result["success"] and len(actions) < 15:
        raise ValueError("Successful verdict lacks the final control window")
    if any(not isinstance(item, dict) or type(item.get("step")) is not int or item["step"] != index
           for index, item in enumerate(observations)):
        raise ValueError("Simulation observations are missing consecutive step numbers")

Path("/logs/verifier/reward.txt").write_text(f"{int(result['success'])}\\n")
GRADE
"""


def shared_image(role, base, dockerfile, filename, contents):
    if not base or any(character.isspace() for character in base):
        raise ValueError(f"Invalid Docker base image: {base!r}")
    dockerfile = dockerfile.replace("BASE_IMAGE_REF", base)
    recipe = json.dumps([dockerfile, filename, contents.hex()]).encode()
    image = f"rojo-harbor-{role}:{hashlib.sha256(recipe).hexdigest()[:24]}"
    cached = subprocess.run(
        ["docker", "image", "inspect", image],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if cached.returncode == 0:
        print(f"Reusing {image}", flush=True)
        return image

    with tempfile.TemporaryDirectory(prefix="rojo-harbor-image-") as context:
        context = Path(context)
        (context / "Dockerfile").write_text(dockerfile)
        (context / filename).write_bytes(contents)
        subprocess.run(
            ["docker", "build", "--tag", image, str(context)],
            check=True,
        )
    return image


def package(output):
    if output.exists():
        raise FileExistsError(output)
    agent_image = shared_image(
        "agent", os.environ.get("HARBOR_ISAAC_AGENT_IMAGE") or AGENT_BASE,
        AGENT_DOCKERFILE, "robot_api.py", (ROOT / "robot_api.py").read_bytes(),
    )
    verifier_image = shared_image(
        "verifier", os.environ.get("HARBOR_ISAAC_VERIFIER_IMAGE") or VERIFIER_BASE,
        VERIFIER_DOCKERFILE, "test.sh", TEST.encode(),
    )
    config = CONFIG.replace("AGENT_IMAGE_REF", agent_image).replace(
        "VERIFIER_IMAGE_REF", verifier_image
    )
    compose = COMPOSE.replace("AGENT_IMAGE_REF", agent_image).replace(
        "SIMULATION_IMAGE_REF", SIMULATION_IMAGE
    )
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
        (task / "task.toml").write_text(config.replace('"TASK_ID"', json.dumps(name)))
        (env / "docker-compose.yaml").write_text(compose.replace("TASK_ID", name))
        test = verifier / "test.sh"
        test.write_text(TEST)
        test.chmod(0o755)
        (verifier / "docker-compose.yaml").write_text(
            f"services:\n  main:\n    image: {verifier_image}\n    pull_policy: never\n"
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
