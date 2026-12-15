"""Agent-side client for the public Isaac Sim control API."""
import argparse
import base64
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4


def _call(path, **body):
    url = os.getenv("ROBOT_API_URL", "http://127.0.0.1:8000")
    data = None if path == "describe" else json.dumps({**body, "request_id": uuid4().hex}).encode()
    request = Request(f"{url.rstrip('/')}/{path}", data=data, headers={"Content-Type": "application/json"})
    for attempt in range(2):
        try:
            with urlopen(request, timeout=90) as response:
                return json.load(response)
        except HTTPError as error:
            raise RuntimeError(error.read().decode()) from error
        except (URLError, TimeoutError, ConnectionError):
            if attempt:
                raise


def describe():
    return _call("describe")


def observe(cameras=()):
    return _call("observe", cameras=list(cameras))


def save_images(observation, directory):
    output = Path(directory)
    output.mkdir(parents=True, exist_ok=True)
    result = {}
    for name, data in observation["images"].items():
        path = output / f"{name}.png"
        path.write_bytes(base64.b64decode(data))
        result[name] = str(path)
    return result


def step(action):
    return _call("step", action=list(action))


def step_chunk(actions):
    return _call("step_chunk", actions=[list(action) for action in actions])


def finish():
    return _call("finish")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("describe")
    sub.add_parser("finish")
    observation = sub.add_parser("observe")
    observation.add_argument("--camera", action="append", default=[])
    observation.add_argument("--images", default="/tmp/robot")
    sub.add_parser("step").add_argument("action", type=json.loads)
    sub.add_parser("step-chunk").add_argument("file", type=Path)
    args = parser.parse_args()
    if args.command == "observe":
        result = observe(args.camera)
        result["images"] = save_images(result, args.images)
    elif args.command == "step":
        result = step(args.action)
    elif args.command == "step-chunk":
        result = step_chunk(json.loads(args.file.read_text()))
    else:
        result = {"describe": describe, "finish": finish}[args.command]()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
