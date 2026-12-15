"""把通过验证与控制回放的 Isaac Sim Harbor ATIF 转换为 SFT JSONL。"""

import argparse
from collections import Counter
import json
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

if __package__:
    from .isaac_trial import SCENES, read_trial, sha256
else:
    from isaac_trial import SCENES, read_trial, sha256


ROLES = {"system": "system", "user": "user", "agent": "assistant"}


class MediaInTextDataset(ValueError):
    """轨迹包含纯文本训练无法读取的观测。"""


class MissingReplayAlignment(ValueError):
    """试验尚未生成逐步回放对齐报告。"""


def _content(value, trajectory_path, *, text_only):
    if isinstance(value, str):
        return value if text_only else [{"type": "text", "text": value}]

    parts = []
    for part in value:
        kind = part["type"]
        if kind == "text":
            parts.append({"type": "text", "text": part["text"]})
            continue
        if kind not in {"image", "audio"}:
            raise ValueError(f"不支持的内容类型 {kind!r}")
        if text_only:
            raise MediaInTextDataset

        reference = part["source"]["path"]
        if urlsplit(reference).scheme in {"http", "https"}:
            parts.append({"type": kind, "url": reference})
        else:
            path = (trajectory_path.parent / reference).resolve()
            if not path.is_file():
                raise ValueError(f"缺少媒体文件 {path}")
            parts.append({"type": kind, "path": str(path)})

    if text_only:
        return "\n".join(part["text"] for part in parts)
    return parts


def trajectory_to_sft(trajectory, trajectory_path, *, text_only=False, drop_codex_context=False):
    """将一条 ATIF 主轨迹转换为一条 messages 样本。"""
    version = trajectory["schema_version"]
    if not re.fullmatch(r"ATIF-v1\.[0-8]", version):
        raise ValueError(f"不支持的 ATIF 版本 {version!r}")

    agent = trajectory["agent"]
    clean_codex = drop_codex_context and agent["name"] == "codex"
    messages = []
    has_user = False
    has_target = False
    for step in trajectory["steps"]:
        role = ROLES[step["source"]]
        if step.get("is_copied_context") or (
            role == "assistant" and step.get("llm_call_count") == 0
        ):
            continue

        value = step["message"]
        if clean_codex and not has_user:
            if role == "system":
                continue
            if role == "user" and isinstance(value, str) and (
                value.strip().startswith("<environment_context>")
                and value.strip().endswith("</environment_context>")
            ):
                continue

        message = {"role": role, "content": _content(value, trajectory_path, text_only=text_only)}
        calls = {}
        for call in step.get("tool_calls") or []:
            call_id = call["tool_call_id"]
            if call_id in calls:
                raise ValueError(f"第 {step['step_id']} 步的工具调用 ID 重复 {call_id!r}")
            calls[call_id] = {
                "id": call_id,
                "type": "function",
                "function": {"name": call["function_name"], "arguments": call["arguments"]},
            }
        if calls:
            message["tool_calls"] = list(calls.values())
        if value or calls:
            messages.append(message)
            has_target |= role == "assistant" and has_user
            has_user |= role == "user"

        observation = step.get("observation") or {}
        for result in observation.get("results", []):
            call_id = result.get("source_call_id")
            value = result.get("content")
            if value is None:
                continue
            content = _content(value, trajectory_path, text_only=text_only)
            if call_id is not None:
                if call_id not in calls:
                    raise ValueError(f"第 {step['step_id']} 步的工具结果找不到调用 {call_id!r}")
                messages.append({
                    "role": "tool",
                    "tool_call_id": call_id,
                    "name": calls[call_id]["function"]["name"],
                    "content": content,
                })
            else:
                messages.append({"role": "system" if role == "system" else "user", "content": content})

    if not has_target:
        return None

    sample = {
        "messages": messages,
        "metadata": {
            "trajectory_path": str(trajectory_path.resolve()),
            "schema_version": version,
            "session_id": trajectory.get("session_id"),
            "model_name": agent.get("model_name"),
        },
    }
    if agent.get("tool_definitions"):
        sample["tools"] = agent["tool_definitions"]
    return sample


def load_sft_sample(trajectory_path, *, text_only=False, drop_codex_context=False):
    trial = trajectory_path.parent.parent
    evidence = read_trial(trial)
    if evidence is None:
        return "未通过验证或缺少 Isaac Sim 产物", None

    report_path = trial / "isaac-replay.json"
    if not report_path.is_file():
        raise MissingReplayAlignment(str(report_path))
    report = json.loads(report_path.read_bytes())
    if (report.get("schema_version") != 1
            or report.get("task") != evidence.task
            or report.get("sha256") != evidence.hashes
            or report.get("replay_scene_sha256") != sha256((SCENES / f"{evidence.task}.json").read_bytes())
            or report.get("actions") != len(evidence.actions)
            or report.get("observations") != len(evidence.observations)
            or report.get("success") is not True):
        raise ValueError(f"回放报告与试验产物不匹配 {report_path}")

    sample = trajectory_to_sft(
        evidence.atif, trajectory_path, text_only=text_only, drop_codex_context=drop_codex_context,
    )
    if sample:
        sample["metadata"].update(
            backend="isaac_sim", task=evidence.task, reward=1,
            simulation_trajectory_path=str(trial / "artifacts/simulation-trajectory.json"),
            replay_path=str(report_path),
        )
    return "缺少训练目标", sample


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path, help="Harbor agent/trajectory.json、trial 目录或 job 目录")
    parser.add_argument("-o", "--output", required=True, type=Path, help="输出 JSONL 文件")
    parser.add_argument("--require-alignment", action="store_true", help="兼容旧命令，默认要求 Isaac Sim 回放报告")
    parser.add_argument("--text-only", action="store_true", help="仅导出无媒体的轨迹，消息正文使用字符串")
    parser.add_argument("--drop-codex-context", action="store_true", help="移除 Codex 轨迹首条任务前的运行环境提示")
    args = parser.parse_args()

    paths = set()
    for path in args.inputs:
        if path.is_file():
            if path.name != "trajectory.json" or path.parent.name != "agent":
                parser.error(f"预期 Harbor agent/trajectory.json，收到 {path}")
            paths.add(path.resolve())
        elif path.is_dir():
            paths.update(item.resolve() for item in path.rglob("agent/trajectory.json") if item.is_file())
        else:
            parser.error(f"输入路径不存在 {path}")
    if not paths:
        parser.error("未找到 ATIF 文件")
    if args.output.suffix != ".jsonl":
        parser.error("输出文件必须使用 .jsonl 扩展名")

    output = args.output
    written = 0
    skipped = Counter()
    pending = None
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete=False) as handle:
            pending = Path(handle.name)
            for path in sorted(paths):
                try:
                    reason, sample = load_sft_sample(
                        path, text_only=args.text_only, drop_codex_context=args.drop_codex_context,
                    )
                    if sample is None:
                        skipped[reason] += 1
                        continue
                    handle.write(json.dumps(sample, ensure_ascii=False, allow_nan=False) + "\n")
                    written += 1
                except MissingReplayAlignment:
                    skipped["缺少回放报告"] += 1
                except MediaInTextDataset:
                    skipped["含媒体"] += 1
                except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
                    skipped["产物无效"] += 1
                    print(f"{path}: {exc}", file=sys.stderr)

        counts = f"导出 {written}/{len(paths)} 条"
        if skipped:
            counts += "，跳过 " + "、".join(f"{reason} {count} 条" for reason, count in skipped.items())
        if not written:
            raise ValueError(counts)
        pending.replace(output)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")
    finally:
        if pending is not None:
            pending.unlink(missing_ok=True)

    print(f"{counts}。输出 {output}", file=sys.stderr)


if __name__ == "__main__":
    main()
