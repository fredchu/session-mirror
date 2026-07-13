#!/usr/bin/env python3
"""Deterministic session statistics with defense-in-depth secret redaction."""
import argparse
import calendar
import datetime as dt
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

MASK = "【REDACTED】"
PEM = re.compile(r"-----BEGIN [^-\n]*KEY-----.*?-----END [^-\n]*KEY-----", re.S)
PATTERNS = [
    re.compile(r"\b(?:sk-|ghp_|github_pat_|gsk_)[A-Za-z0-9_-]+"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[bap]-[A-Za-z0-9-]+"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    re.compile(r"(?i)\bBearer\s+[^\s\"'<>]+"),
    re.compile(r"(?i)(\bAuthorization\s*:\s*)[^\s\"'<>]+(?:\s+[^\s\"'<>]+)?"),
    re.compile(r"\b([a-z][a-z0-9+.-]*://)[^\s/@:]+:[^\s/@]+@", re.I),
    re.compile(r"(?i)\b(api_key|token|secret|password|passwd)(\s*[=:]\s*)\S{8,}"),
    re.compile(r"\b(?:[0-9a-fA-F]{32,}|[A-Za-z0-9+/]{32,}={0,2})\b"),
]


def redact(value):
    text = PEM.sub(MASK, str(value))
    for i, pattern in enumerate(PATTERNS):
        if i == 5:
            text = pattern.sub(lambda m: m.group(1) + MASK, text)
        elif i == 6:
            text = pattern.sub(lambda m: m.group(1) + MASK + "@", text)
        elif i == 7:
            text = pattern.sub(lambda m: m.group(1) + m.group(2) + MASK, text)
        else:
            text = pattern.sub(MASK, text)
    return text


def counters():
    return {"parse_errors": 0, "io_errors": 0, "io_error_paths": [], "unknown_records": 0}


def iter_jsonl(path, stats):
    try:
        with Path(path).open(encoding="utf-8-sig", errors="replace") as handle:
            try:
                for line in handle:
                    try:
                        yield json.loads(line.lstrip("\ufeff"))
                    except (json.JSONDecodeError, ValueError):
                        stats["parse_errors"] += 1
            except OSError:
                stats["io_errors"] += 1
                stats["io_error_paths"].append(str(path))
    except OSError:
        stats["io_errors"] += 1
        stats["io_error_paths"].append(str(path))


def safe(value):
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, (list, tuple)):
        return [safe(v) for v in value]
    if isinstance(value, dict):
        return {redact(k): safe(v) for k, v in value.items()}
    return value


def write_json(path, data):
    path.write_text(json.dumps(safe(data), ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_text(path, text):
    path.write_text(redact(text), encoding="utf-8")


def timestamp(record):
    raw = record.get("timestamp", record.get("time", record.get("created_at")))
    if isinstance(raw, (int, float)):
        raw = raw / 1000 if raw > 10_000_000_000 else raw
        return dt.datetime.fromtimestamp(raw)
    if isinstance(raw, str):
        try:
            return dt.datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone()
        except ValueError:
            pass
    return None


def percentile(values, fraction):
    if not values:
        return 0
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * fraction) - 1)]


DEFAULT_PHRASES = ["不要", "不是", "不對", "重來", "停", "算了", "等等", "你又", "錯了", "no, I meant", "that's not what", "again", "stop", "wrong"]


def load_list(path, default):
    if not path:
        return default
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list) or not all(isinstance(x, str) for x in data):
        raise ValueError("override must be a JSON array of strings")
    return data


def history(args):
    stats = counters()
    prompts = []
    for record in iter_jsonl(args.path, stats):
        text = record.get("display", record.get("prompt", record.get("text"))) if isinstance(record, dict) else None
        project = record.get("project", record.get("projectPath", "")) if isinstance(record, dict) else ""
        when = timestamp(record) if isinstance(record, dict) else None
        if not isinstance(text, str) or not when:
            stats["unknown_records"] += 1
        elif not any(x in str(project) for x in args.exclude_project):
            prompts.append((when, text))
    monthly = Counter(x.strftime("%Y-%m") for x, _ in prompts)
    hours = Counter(f"{x.hour:02d}" for x, _ in prompts)
    weekdays = Counter(calendar.day_name[x.weekday()] for x, _ in prompts)
    slash = Counter(text.split()[0] for _, text in prompts if text.lstrip().startswith("/"))
    lengths = [len(text) for _, text in prompts]
    phrases = load_list(args.phrases, DEFAULT_PHRASES)
    corrections = {}
    for phrase in phrases:
        hits = [(when, text) for when, text in prompts if phrase.casefold() in text.casefold()]
        corrections[phrase] = {"count": len(hits), "samples": [{"date": when.date().isoformat(), "text": text} for when, text in hits[:3]]}
    repeated = Counter(text for _, text in prompts if not text.lstrip().startswith("/"))
    themes = {}
    if args.themes:
        definitions = json.loads(Path(args.themes).read_text(encoding="utf-8"))
        if not isinstance(definitions, dict):
            raise ValueError("themes must be an object of label to keyword arrays")
        for label, words in definitions.items():
            themes[label] = dict(sorted(Counter(when.strftime("%Y-%m") for when, text in prompts if any(str(w).casefold() in text.casefold() for w in words)).items()))
    stats.update({"total_prompts": len(prompts), "monthly": dict(sorted(monthly.items())), "hour": dict(sorted(hours.items())),
                  "weekday": {day: weekdays[day] for day in calendar.day_name}, "slash_commands": slash.most_common(args.top),
                  "length": {"median": percentile(lengths, .5), "p90": percentile(lengths, .9), "max": max(lengths, default=0)},
                  "corrections": corrections, "repeated_prompts": [{"prompt": p, "count": n} for p, n in sorted(repeated.items()) if n >= args.threshold], "themes": themes})
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    write_json(out / "history-stats.json", stats)
    lines = ["# History statistics", "", f"Total prompts: {len(prompts)}", "", "## Monthly"] + [f"- {k}: {v}" for k, v in sorted(monthly.items())]
    lines += ["", "## Corrections"]
    for phrase, detail in corrections.items():
        lines.append(f"- {phrase}: {detail['count']}")
        lines.extend(f"  - {sample['date']}: {sample['text']}" for sample in detail["samples"])
    lines += ["", "## Repeated prompts"] + [f"- {n}× {p}" for p, n in sorted(repeated.items()) if n >= args.threshold]
    write_text(out / "history-stats.md", "\n".join(lines) + "\n")


DENY = ["Caveat:", "<command-name>", "<command-message>", "<local-command", "<system-reminder",
        "<task-notification", "<teammate-message", "Another Claude session sent a message",
        "[Request interrupted"]


def user_text(record):
    if not isinstance(record, dict):
        return None
    if record.get("type") != "user" or record.get("isMeta", False):
        return False
    content = record.get("message", {}).get("content", record.get("content"))
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        texts = [x.get("text") for x in content if isinstance(x, dict) and x.get("type") == "text" and isinstance(x.get("text"), str)]
        if texts:
            return "\n".join(texts)
        # typed non-text blocks (tool_result etc.) are known machine traffic, not unknown records
        return False if any(isinstance(x, dict) and x.get("type") for x in content) else None
    return None


def transcripts(args):
    stats = counters(); root = Path(args.path)
    files = sorted(root.glob("*.jsonl"), key=lambda p: (p.stat().st_mtime, str(p)))
    stats["excluded_subagent_files"] = sum(1 for p in root.rglob("*.jsonl") if p.parent != root)
    n = len(files)
    if n <= args.oldest + args.middle + args.newest:
        indices = range(n)
    else:
        mid = n // 2 - args.middle // 2
        window = lambda start, count: {i for i in range(start, start + count) if 0 <= i < n}
        indices = sorted(window(0, args.oldest) | window(mid, args.middle) | window(n - args.newest, args.newest))
    deny = load_list(args.deny_prefixes, DENY); denied = Counter(); interruptions = 0; samples = []
    for i in indices:
        used = 0
        for record in iter_jsonl(files[i], stats):
            text = user_text(record)
            if text is None:
                stats["unknown_records"] += 1
                continue
            if text is False:
                continue
            interruptions += text.count("[Request interrupted by user]")
            matched = next((prefix for prefix in deny if text.startswith(prefix)), None)
            if matched:
                denied[matched] += 1
            elif used < 20:
                samples.append((files[i], text[:150] + ("…[truncated]" if len(text) > 150 else ""))); used += 1
    stats.update({"files_found": n, "files_sampled": len(list(indices)), "messages_sampled": len(samples), "interruption_count": interruptions, "denied_prefixes": dict(denied)})
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    write_json(out / "transcripts-stats.json", stats)
    write_text(out / "user-voice-sample.txt", "\n\n".join(f"[{p.name}]\n{text}" for p, text in samples) + ("\n" if samples else ""))


ROLE = re.compile(r"orchestrator-delegated (worker|reviewer|verifier|synthesizer)")


def codex(args):
    stats = counters(); monthly = Counter(); roles = Counter(); cwds = Counter(); home = str(Path.home())
    files = sorted(Path(args.path).rglob("*.jsonl"))
    for path in files:
        # first recognized value wins per file (a file counts once per dimension)
        file_role = file_cwd = None
        for record in iter_jsonl(path, stats):
            if not isinstance(record, dict): stats["unknown_records"] += 1; continue
            payload = record.get("payload") if isinstance(record.get("payload"), dict) else {}
            known = False
            if payload.get("type") == "message" and payload.get("role") in ("user", "system"):
                known = True
                if file_role is None:
                    for block in payload.get("content", []):
                        if isinstance(block, dict) and isinstance(block.get("text"), str):
                            match = ROLE.search(block["text"])
                            if match: file_role = match.group(1); break
            cwd = payload.get("cwd") if record.get("type") == "turn_context" else None
            if cwd is None and payload.get("type") == "turn_context": cwd = payload.get("cwd")
            if cwd is None: cwd = record.get("cwd")
            if isinstance(cwd, str):
                known = True
                if file_cwd is None: file_cwd = cwd
            if not known:
                stats["unknown_records"] += 1
        if file_role: roles[file_role] += 1
        if file_cwd: cwds[file_cwd.replace(home, "~", 1) if file_cwd.startswith(home) else file_cwd] += 1
        if file_role is None and file_cwd is None: stats["unknown_schema"] = stats.get("unknown_schema", 0) + 1
        monthly[dt.datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m")] += 1
    stats.update({"files": len(files), "monthly": dict(sorted(monthly.items())), "roles": dict(sorted(roles.items())), "cwd_top": cwds.most_common(args.top), "unknown_schema": stats.get("unknown_schema", 0)})
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True); write_json(out / "codex-stats.json", stats)
    write_text(out / "codex-stats.md", "# Codex statistics\n\n" + "\n".join(f"- {k}: {v}" for k, v in stats["roles"].items()) + "\n")


def parser():
    def nonnegative(value):
        value = int(value)
        if value < 0:
            raise argparse.ArgumentTypeError("must be non-negative")
        return value

    p = argparse.ArgumentParser(); sub = p.add_subparsers(required=True)
    h = sub.add_parser("history"); h.add_argument("path"); h.add_argument("--out", default="mirror-workdir"); h.add_argument("--top", type=int, default=20); h.add_argument("--threshold", type=int, default=5); h.add_argument("--themes"); h.add_argument("--phrases"); h.add_argument("--exclude-project", action="append", default=[]); h.set_defaults(func=history)
    t = sub.add_parser("transcripts"); t.add_argument("path"); t.add_argument("--out", default="mirror-workdir"); t.add_argument("--oldest", type=nonnegative, default=10); t.add_argument("--middle", type=nonnegative, default=15); t.add_argument("--newest", type=nonnegative, default=15); t.add_argument("--deny-prefixes"); t.set_defaults(func=transcripts)
    c = sub.add_parser("codex"); c.add_argument("path"); c.add_argument("--out", default="mirror-workdir"); c.add_argument("--top", type=int, default=20); c.set_defaults(func=codex)
    return p


if __name__ == "__main__":
    args = parser().parse_args(); args.func(args)
