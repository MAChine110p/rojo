"""Launch a single Isaac Sim task and expose the agent control API."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import re
import time


def save(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, allow_nan=False))
    temporary.replace(path)


def serve(env, args):
    args.out.mkdir(parents=True, exist_ok=True)
    result = args.out / "result.json"
    save(result, {"task": args.task, "success": False, "reason": "episode unfinished"})
    save(args.out / "trajectory.json", {"task": args.task, "actions": [], "observations": []})
    closed = False
    responses = {}

    class Handler(BaseHTTPRequestHandler):
        def send_json(self, status, value):
            data = json.dumps(value, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/health" and not args.disable_health_endpoint:
                self.send_json(200, {"ready": True})
            elif self.path == "/describe":
                self.send_json(200, env.describe())
            else:
                self.send_json(404, {"error": "unknown endpoint"})

        def do_POST(self):
            nonlocal closed
            if self.path not in ("/observe", "/step", "/step_chunk", "/finish"):
                self.send_json(404, {"error": "unknown endpoint"})
                return
            self.connection.settimeout(8)
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 32768:
                    raise ValueError("Invalid request length")
                raw = self.rfile.read(size)
                body = json.loads(raw)
                if not isinstance(body, dict):
                    raise ValueError("Expected a JSON object")
                request_id = body.get("request_id")
                if not isinstance(request_id, str) or not re.fullmatch("[a-f0-9]{32}", request_id):
                    raise ValueError("Invalid request identifier")
                if request_id in responses:
                    original_path, original_body, value = responses[request_id]
                    if (self.path, raw) != (original_path, original_body):
                        raise ValueError("Request identifier reused")
                elif self.path == "/observe":
                    value = env.observe(body.get("cameras", []))
                elif closed:
                    raise ValueError("Episode finished")
                elif time.monotonic() - env.wall_start > args.seconds:
                    raise ValueError("Episode wall-clock budget exceeded")
                elif self.path == "/finish":
                    verdict = {"task": args.task, **env.verdict()}
                    save(args.out / "trajectory.json", {
                        "task": args.task, "actions": env.actions, "observations": env.observations,
                    })
                    save(result, verdict)
                    closed = True
                    value = {"finished": True}
                    responses[request_id] = (self.path, raw, value)
                else:
                    actions = [body.get("action")] if self.path == "/step" else body.get("actions")
                    value = env.step_chunk(actions)
                    responses[request_id] = (self.path, raw, value)
            except (ValueError, TimeoutError) as error:
                self.send_json(400, {"error": str(error)})
                return
            except Exception:
                closed = True
                save(result, {"task": args.task, "success": False, "reason": "simulator exception"})
                raise
            self.send_json(200, value)

    with HTTPServer((args.host, args.port), Handler) as server:
        print(f"Ready {args.task} on {args.host}:{args.port}", flush=True)
        server.serve_forever()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", default="droid_006", choices=[f"droid_{i:03d}" for i in range(1, 101)])
    parser.add_argument("--out", type=Path, default=Path("jobs/isaac-episode"))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--budget", type=int, default=4500)
    parser.add_argument("--seconds", type=int, default=420)
    parser.add_argument("--disable-health-endpoint", action="store_true")
    parser.add_argument("--gui", action="store_true")
    args = parser.parse_args()
    spec = json.loads((Path(__file__).parent / "scenes" / f"{args.task}.json").read_text())

    from isaacsim import SimulationApp
    app = SimulationApp({"headless": not args.gui})
    try:
        from runtime import Episode
        serve(Episode(spec, args.budget), args)
    finally:
        app.close()


if __name__ == "__main__":
    main()
