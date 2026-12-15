"""读取同一 Harbor 试验的 Isaac Sim 产物和 Agent 轨迹。"""
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re


SCENES = Path(__file__).resolve().parents[1] / "isaac_backend" / "scenes"


@dataclass
class TrialEvidence:
    task: str
    atif: dict
    actions: list
    observations: list
    hashes: dict


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_trial(trial):
    result_path = trial / "result.json"
    if not result_path.is_file():
        return None
    result = json.loads(result_path.read_bytes())
    reward = ((result.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    task = result.get("task_name")
    if (not isinstance(task, str) or not re.fullmatch(r"droid_(?:00[1-9]|0[1-9][0-9]|100)", task)
            or not result.get("finished_at") or result.get("exception_info")
            or result.get("reward_valid") is False or type(reward) not in (int, float) or reward != 1):
        return None

    paths = (
        "agent/trajectory.json",
        "artifacts/simulation-result.json",
        "artifacts/simulation-trajectory.json",
    )
    if not all((trial / path).is_file() for path in paths):
        return None
    data = [(trial / path).read_bytes() for path in paths]
    atif, verdict, simulation = map(json.loads, data)
    if not atif.get("schema_version", "").startswith("ATIF-"):
        raise ValueError("Agent 轨迹缺少 ATIF schema")
    if atif["agent"]["name"].lower() == "oracle":
        return None
    actions, observations = simulation["actions"], simulation["observations"]
    if (verdict.get("task") != task or verdict.get("success") is not True
            or simulation.get("task") != task or not actions or verdict.get("steps") != len(actions)
            or len(observations) != len(actions) + 1):
        raise ValueError("任务、判分结果或控制轨迹步数不匹配")
    for action in actions:
        _check_joints(action)
    for step, observation in enumerate(observations):
        if observation["step"] != step:
            raise ValueError(f"本体观测的步号不匹配，第 {step} 步")
        _check_joints(observation["joint_positions"])
        _check_joints(observation["joint_velocities"])
    return TrialEvidence(task, atif, actions, observations, dict(zip(paths, map(sha256, data))))


def _check_joints(values):
    if not isinstance(values, list) or len(values) != 9 or any(
        type(value) not in (int, float) or not math.isfinite(value) for value in values
    ):
        raise ValueError("控制指令与本体观测均需要 9 个有限数值")
