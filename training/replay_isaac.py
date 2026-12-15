"""使用 Isaac Sim 解释器重放单个 Harbor 试验，核对每步本体观测与终局。"""
import argparse
import json
import math
from pathlib import Path
from tempfile import NamedTemporaryFile

from .isaac_trial import SCENES, read_trial, sha256

POSITION_TOLERANCE = 1e-4  # 手臂 rad，夹指 m
VELOCITY_TOLERANCE = 1e-3  # 手臂 rad/s，夹指 m/s


def replay(episode, evidence):
    for step, expected in enumerate(evidence.observations):
        actual = episode.step_chunk([evidence.actions[step - 1]]) if step else episode.proprioception()
        if actual["step"] != step:
            raise ValueError(f"回放步号不匹配，第 {step} 步")
        for field, tolerance in (
            ("joint_positions", POSITION_TOLERANCE),
            ("joint_velocities", VELOCITY_TOLERANCE),
        ):
            errors = [abs(a - b) for a, b in zip(actual[field], expected[field], strict=True)]
            if any(not math.isfinite(error) or error > tolerance for error in errors):
                raise ValueError(f"回放第 {step} 步 {field} 超出容差 {tolerance}，最大偏差 {max(errors)}")
    if episode.verdict()["success"] is not True:
        raise ValueError("回放终局未通过判分")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", type=Path, help="含 result.json 和 agent/trajectory.json 的 Harbor trial")
    args = parser.parse_args()
    try:
        evidence = read_trial(args.trial)
        if evidence is None:
            raise ValueError("试验未通过独立验证或缺少 Isaac Sim 产物")
        scene = SCENES / f"{evidence.task}.json"
        scene_data = scene.read_bytes()

        from isaacsim import SimulationApp

        app = SimulationApp({"headless": True})
        try:
            from isaac_backend.runtime import Episode

            replay(Episode(json.loads(scene_data), 4500), evidence)
        finally:
            app.close()

        report = {
            "schema_version": 1,
            "task": evidence.task,
            "sha256": evidence.hashes,
            "replay_scene_sha256": sha256(scene_data),
            "actions": len(evidence.actions),
            "observations": len(evidence.observations),
            "position_tolerance": POSITION_TOLERANCE,
            "velocity_tolerance": VELOCITY_TOLERANCE,
            "success": True,
        }
        with NamedTemporaryFile(mode="w", dir=args.trial, encoding="utf-8", delete=False) as output:
            pending = Path(output.name)
        try:
            pending.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            pending.replace(args.trial / "isaac-replay.json")
        finally:
            pending.unlink(missing_ok=True)
    except (ValueError, KeyError, TypeError, OSError, ImportError) as exc:
        parser.exit(1, f"{args.trial}: {exc}\n")
    print(f"{evidence.task} 回放 {len(evidence.actions)} 步通过")


if __name__ == "__main__":
    main()
