#!/usr/bin/env python3
"""Inventory archive metadata without opening archive contents."""
import argparse
import json
import os
from datetime import datetime
from pathlib import Path

KNOWN = [
    ("Claude projects", ".claude/projects", "dir of root session JSONLs and subagent dirs", "jsonl"),
    ("Claude history", ".claude/history.jsonl", "history JSONL file", "file"),
    ("Codex", ".codex/sessions", "dir of JSONL rollout files", "jsonl"),
    ("opencode config", ".config/opencode", "opencode archive directory", "any"),
    ("opencode storage", ".local/share/opencode/storage", "opencode storage directory", "any"),
    ("Pi", ".pi/agent/sessions", "dir of session files", "any"),
    ("Hermes", ".hermes", "state.db plus profile sessions; transcripts may be SQLite", "hermes"),
]
EXTRAS = [".gemini/tmp", ".cursor", ".grok", ".omp", ".openclaw"]


def files_for(path, kind):
    if path.is_file(): return [path] if kind == "file" else []
    all_files = [p for p in path.rglob("*") if p.is_file()]
    if kind == "jsonl": return [p for p in all_files if p.suffix == ".jsonl"]
    if kind == "hermes": return [p for p in all_files if p.name == "state.db" or ("sessions" in p.parts)]
    return all_files


def row(tool, path, note, kind):
    files = files_for(path, kind)
    if not files: return None
    info = [p.stat() for p in files]
    return {"tool": tool, "path": str(path), "files": len(files), "bytes": sum(x.st_size for x in info),
            "oldest": datetime.fromtimestamp(min(x.st_mtime for x in info)).isoformat(timespec="seconds"),
            "newest": datetime.fromtimestamp(max(x.st_mtime for x in info)).isoformat(timespec="seconds"), "signature": note}


def inventory(home, deep=False):
    sources, unknown = [], []
    entries = list(KNOWN) + [(Path(x).name, x, "best-effort archive directory", "any") for x in EXTRAS]
    entries += [(p.name, str(p.relative_to(home)), "aider best-effort path", "any") for p in home.glob(".aider*")]
    for tool, relative, note, kind in entries:
        path = home / relative
        if path.exists():
            if tool == "Claude projects" and path.is_dir():
                # layout: projects/<project-dir>/<session>.jsonl (main sessions, depth 2)
                #         projects/<project-dir>/<uuid>/<agent>.jsonl (subagents, depth 3+)
                root_files = [p for p in path.glob("*/*.jsonl") if p.is_file()]
                nested_files = [p for p in path.rglob("*.jsonl") if p.is_file() and len(p.relative_to(path).parts) > 2]
                for label, matches, signature in (("Claude projects", root_files, "per-project main-session JSONLs"), ("Claude subagents", nested_files, "nested subagent JSONLs")):
                    if matches:
                        info = [p.stat() for p in matches]
                        sources.append({"tool": label, "path": str(path), "files": len(matches), "bytes": sum(x.st_size for x in info),
                                        "oldest": datetime.fromtimestamp(min(x.st_mtime for x in info)).isoformat(timespec="seconds"),
                                        "newest": datetime.fromtimestamp(max(x.st_mtime for x in info)).isoformat(timespec="seconds"), "signature": signature})
                if not root_files and not nested_files:
                    unknown.append({"path": str(path), "reason": "exists but signature did not match"})
                continue
            found = row(tool, path, note, kind)
            (sources if found else unknown).append(found or {"path": str(path), "reason": "exists but signature did not match"})
    if deep and os.name != "nt":
        known_paths = {x["path"] for x in sources}
        for base in (home / ".config", home / ".local/share"):
            if base.exists():
                for directory, _, names in os.walk(base):
                    matches = [Path(directory) / n for n in names if n.endswith(".jsonl")]
                    if len(matches) >= 3 and directory not in known_paths:
                        found = row("deep candidate", Path(directory), "directory containing >=3 JSONL files", "jsonl")
                        if found: sources.append(found)
    return {"sources": sources, "skipped_unknown": unknown}


def markdown(data):
    lines = ["| Tool | Path | Files | Bytes | Mtime range | Signature |", "|---|---|---:|---:|---|---|"]
    if not data["sources"]: lines.append("| no sources found | — | 0 | 0 | — | — |")
    for x in data["sources"]: lines.append(f"| {x['tool']} | {x['path']} | {x['files']} | {x['bytes']} | {x['oldest']} → {x['newest']} | {x['signature']} |")
    lines += ["", "## Skipped/unknown"]
    lines += [f"- {x['path']}: {x['reason']}" for x in data["skipped_unknown"]] or ["- none"]
    return "\n".join(lines)


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--deep", action="store_true"); p.add_argument("--json", action="store_true"); args = p.parse_args()
    data = inventory(Path.home(), args.deep); print(json.dumps(data, indent=2, sort_keys=True) if args.json else markdown(data))
