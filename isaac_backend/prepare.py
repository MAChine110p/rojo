"""Index the existing LeRobot v3 dataset and export source frames for one episode."""
import argparse
import json
from pathlib import Path
import subprocess

import pyarrow.parquet as pq


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("data/datasets/droid_100"))
    parser.add_argument("--episode", type=int, default=5)
    parser.add_argument("--out", type=Path, default=Path("jobs/isaac-source"))
    args = parser.parse_args()
    root = args.dataset.resolve()
    info = json.loads((root / "meta/info.json").read_text())
    episodes = []
    for file in sorted(root.glob("meta/episodes/*/*.parquet")):
        schema = pq.read_schema(file)
        columns = [name for name in schema.names if not name.startswith("stats/")]
        episodes.extend(pq.read_table(file, columns=columns).to_pylist())
    by_index = {row["episode_index"]: row for row in episodes}
    if len(episodes) != len(by_index) or len(episodes) != info["total_episodes"]:
        raise ValueError("Dataset episode count or identifiers do not match metadata")

    args.out.mkdir(parents=True, exist_ok=True)
    manifest = []
    for index, row in sorted(by_index.items()):
        cameras = {}
        for name, feature in info["features"].items():
            if feature["dtype"] != "video":
                continue
            prefix = f"videos/{name}/"
            path = info["video_path"].format(
                video_key=name, chunk_index=row[prefix + "chunk_index"],
                file_index=row[prefix + "file_index"],
            )
            if not (root / path).is_file():
                raise FileNotFoundError(root / path)
            cameras[name] = {
                "path": path, "start": row[prefix + "from_timestamp"],
                "end": row[prefix + "to_timestamp"],
            }
        manifest.append({
            "episode": index, "task_id": f"droid_{index + 1:03d}",
            "frames": row["length"], "tasks": row["tasks"], "cameras": cameras,
        })
    episode = next(row for row in manifest if row["episode"] == args.episode)
    for name, camera in episode["cameras"].items():
        for label, fraction in (("start", 0), ("middle", .5), ("end", 1)):
            start, end = camera["start"], camera["end"]
            timestamp = min(start + fraction * (end - start), end - 1 / info["fps"])
            subprocess.run([
                "ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(timestamp),
                "-i", str(root / camera["path"]), "-frames:v", "1",
                str(args.out / f'{episode["task_id"]}-{name.rsplit(".", 1)[-1]}-{label}.png'),
            ], check=True)
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    print(f"Indexed {len(manifest)} episodes, extracted frames for {episode['task_id']}")


if __name__ == "__main__":
    main()
