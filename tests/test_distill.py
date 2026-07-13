import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
DISTILL = ROOT / "scripts/distill.py"


def run(*args):
    subprocess.run([sys.executable, str(DISTILL), *map(str, args)], check=True)


def test_history_errors_exclusion_redaction_and_outputs(tmp_path):
    source = tmp_path / "history.jsonl"
    records = [
        {"display": "不要 sk-fakesecret123456789", "timestamp": "2026-01-01T01:00:00", "project": "alpha"},
        {"display": "/help", "timestamp": "2026-02-01T02:00:00", "project": "beta"},
        {"display": "repeat", "timestamp": "2026-02-02T02:00:00", "project": "beta"},
        {"display": "repeat", "timestamp": "2026-02-03T02:00:00", "project": "beta"},
        {"display": "probe", "timestamp": "2026-02-03T02:00:00", "project": "ClaudeProbe"},
    ]
    source.write_bytes(("\ufeff" + json.dumps(records[0], ensure_ascii=False) + "\n{bad\n" + "\n".join(json.dumps(x) for x in records[1:]) + "\n").encode())
    out = tmp_path / "out"; run("history", source, "--out", out, "--threshold", "2", "--exclude-project", "ClaudeProbe")
    data = json.loads((out / "history-stats.json").read_text())
    assert data["parse_errors"] == 1 and data["total_prompts"] == 4
    assert data["monthly"] == {"2026-01": 1, "2026-02": 3}
    for artifact in (out / "history-stats.json", out / "history-stats.md"):
        assert "sk-fake" not in artifact.read_text() and "【REDACTED】" in artifact.read_text()


def test_transcripts_structure_unknown_deny_and_determinism(tmp_path):
    project = tmp_path / "projects"; project.mkdir(); (project / "sub").mkdir()
    rows = [
        {"type": "user", "message": {"content": "hello"}},
        {"type": "user", "isMeta": True, "message": {"content": "meta"}},
        {"type": "user", "message": {"content": [{"type": "text", "text": "one"}, {"type": "tool_result", "content": "tool"}, {"type": "text", "text": "two sk-fakesecret123"}]}},
        {"type": "user", "message": {"content": "<command-name>hidden"}},
        {"type": "user", "message": {"content": "[Request interrupted by user]"}},
        {"odd": "shape"},
    ]
    (project / "a.jsonl").write_text("\n".join(json.dumps(x) for x in rows) + "\n")
    (project / "sub/x.jsonl").write_text("{}\n")
    out1 = tmp_path / "o1"; out2 = tmp_path / "o2"
    run("transcripts", project, "--out", out1); run("transcripts", project, "--out", out2)
    sample = (out1 / "user-voice-sample.txt").read_text()
    assert sample == (out2 / "user-voice-sample.txt").read_text()
    assert "one\ntwo" in sample and "tool" not in sample and "sk-fake" not in sample
    stats = json.loads((out1 / "transcripts-stats.json").read_text())
    assert stats["excluded_subagent_files"] == 1 and stats["interruption_count"] == 1


def test_codex_envelopes_roles_unknown_and_redacted_cwd(tmp_path):
    rows = [
        {"payload": {"type": "message", "role": "user", "content": [{"text": "orchestrator-delegated worker"}]}},
        {"type": "turn_context", "payload": {"cwd": "/tmp/one"}},
        {"payload": {"type": "turn_context", "cwd": "/tmp/two"}},
        {"cwd": "/tmp/password=longsecretvalue"},
    ]
    for i, row in enumerate(rows): (tmp_path / f"{i}.jsonl").write_text(json.dumps(row) + "\n")
    (tmp_path / "unknown.jsonl").write_text('{"x": 1}\n')
    out = tmp_path / "out"; run("codex", tmp_path, "--out", out)
    data = json.loads((out / "codex-stats.json").read_text())
    assert data["roles"]["worker"] == 1 and data["unknown_schema"] == 1 and data["unknown_records"] == 1
    assert "longsecretvalue" not in (out / "codex-stats.json").read_text()


def test_all_redaction_classes_and_full_pem():
    sys.path.insert(0, str(ROOT / "scripts")); from distill import redact
    secrets = ["sk-abcdefghijk", "ghp_abcdefghijk", "github_pat_abcdefghijk", "gsk_abcdefghijk", "AKIA1234567890ABCDEF", "xoxb-abc-def",
               "eyJabcdefghijk.abcdefghijk.abcdefghijk", "Bearer abcdefghijk", "Authorization: abcdefghijk", "https://user:pass@example.com",
               "api_key=abcdefghijk", "a" * 32]
    assert all(value not in redact(value) for value in secrets)
    pem = "-----BEGIN PRIVATE KEY-----\nsecret body\n-----END PRIVATE KEY-----"
    result = redact(pem); assert "secret body" not in result and result == "【REDACTED】"
