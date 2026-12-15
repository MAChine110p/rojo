"""Replay a verified Isaac Sim motion using the public robot API."""

import argparse
import json
import math
from pathlib import Path

import robot_api


def replay(actions):
    description = robot_api.describe()
    limits = description["limits"]
    if not 0 < len(actions) <= description["budget"]:
        raise ValueError("Oracle trajectory exceeds the control budget or is empty")
    for action in actions:
        if len(action) != len(limits) or any(
            not math.isfinite(value) or not low <= value <= high
            for value, (low, high) in zip(action, limits)
        ):
            raise ValueError("Oracle trajectory contains an invalid joint target")

    if robot_api.observe()["step"] != 0:
        raise RuntimeError("Oracle requires a fresh simulation episode")
    for start in range(0, len(actions), 40):
        chunk = actions[start:start + 40]
        observation = robot_api.step_chunk(chunk)
        if observation["step"] != start + len(chunk):
            raise RuntimeError("Simulation step count does not match Oracle replay")
    if robot_api.finish().get("finished") is not True:
        raise RuntimeError("Simulation did not acknowledge Oracle submission")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trajectory", type=Path)
    args = parser.parse_args()
    replay(json.loads(args.trajectory.read_text()))
