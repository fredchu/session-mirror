import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
DISTILL = ROOT / "scripts/distill.py"


def run(*args):
    subprocess.run([sys.executable, str(DISTILL), *map(str, args)], check=True)


def transcript(path, messages):
    path.write_text("\n".join(json.dumps({"type": "user", "message": {"content": text}}) for text in messages) + "\n")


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


def test_embedded_bearer_preserves_following_context():
    sys.path.insert(0, str(ROOT / "scripts")); from distill import redact
    result = redact('curl -H "Authorization: Bearer abc12345" https://example.test')
    assert "abc12345" not in result
    assert "https://example.test" in result


def test_all_redaction_classes_and_full_pem():
    sys.path.insert(0, str(ROOT / "scripts")); from distill import redact
    secrets = ["sk-abcdefghijk", "ghp_abcdefghijk", "github_pat_abcdefghijk", "gsk_abcdefghijk", "AKIA1234567890ABCDEF", "xoxb-abc-def",
               "eyJabcdefghijk.abcdefghijk.abcdefghijk", "Bearer abcdefghijk", "Authorization: abcdefghijk", "https://user:pass@example.com",
               "api_key=abcdefghijk", "a" * 32]
    assert all(value not in redact(value) for value in secrets)
    pem = "-----BEGIN PRIVATE KEY-----\nsecret body\n-----END PRIVATE KEY-----"
    result = redact(pem); assert "secret body" not in result and result == "【REDACTED】"
    embedded = 'curl -H "Authorization: Basic abc12345" https://example.test'
    assert redact(embedded) == 'curl -H "Authorization: 【REDACTED】" https://example.test'


def test_transcript_io_error_lists_path(tmp_path):
    project = tmp_path / "project"; project.mkdir()
    bad = project / "unreadable.jsonl"; bad.mkdir()
    out = tmp_path / "out"; run("transcripts", project, "--out", out)
    stats = json.loads((out / "transcripts-stats.json").read_text())
    assert stats["io_errors"] == 1
    assert stats["io_error_paths"] == [str(bad)]


def test_transcript_sampling_take_all_and_window_union(tmp_path):
    project = tmp_path / "project"; project.mkdir()
    for i in range(8):
        path = project / f"{i}.jsonl"; transcript(path, [f"message {i}"])
        os.utime(path, (i + 1, i + 1))

    all_out = tmp_path / "all"
    run("transcripts", project, "--out", all_out, "--oldest", "3", "--middle", "3", "--newest", "2")
    assert json.loads((all_out / "transcripts-stats.json").read_text())["files_sampled"] == 8

    window_out = tmp_path / "window"
    run("transcripts", project, "--out", window_out, "--oldest", "1", "--middle", "2", "--newest", "1")
    sample = (window_out / "user-voice-sample.txt").read_text()
    assert json.loads((window_out / "transcripts-stats.json").read_text())["files_sampled"] == 4
    assert [name for name in ("0.jsonl", "3.jsonl", "4.jsonl", "7.jsonl") if f"[{name}]" in sample] == ["0.jsonl", "3.jsonl", "4.jsonl", "7.jsonl"]
    assert sample.count("[0.jsonl]") == sample.count("[3.jsonl]") == sample.count("[4.jsonl]") == sample.count("[7.jsonl]") == 1


def test_transcript_caps_truncates_and_counts_each_deny_prefix(tmp_path):
    project = tmp_path / "project"; project.mkdir()
    long = "long message " * 14
    transcript(project / "a.jsonl", ["DENY-A one", "DENY-B two", long, *[f"kept {i}" for i in range(25)]])
    deny = tmp_path / "deny.json"; deny.write_text(json.dumps(["DENY-A", "DENY-B"]))
    out = tmp_path / "out"; run("transcripts", project, "--out", out, "--deny-prefixes", deny)
    stats = json.loads((out / "transcripts-stats.json").read_text())
    assert stats["messages_sampled"] == 20
    assert stats["denied_prefixes"] == {"DENY-A": 1, "DENY-B": 1}
    assert long[:150] + "…[truncated]" in (out / "user-voice-sample.txt").read_text()


def test_codex_first_values_win_and_reads_to_eof(tmp_path):
    rows = [
        {"payload": {"type": "message", "role": "user", "content": [{"text": "orchestrator-delegated worker"}]}},
        {"type": "turn_context", "payload": {"cwd": "/tmp/first"}},
        {"payload": {"type": "message", "role": "user", "content": [{"text": "orchestrator-delegated reviewer"}]}},
        {"type": "turn_context", "payload": {"cwd": "/tmp/second"}},
    ]
    source = tmp_path / "one.jsonl"
    source.write_text("\n".join(json.dumps(row) for row in rows) + "\n{malformed\n")
    out = tmp_path / "out"; run("codex", tmp_path, "--out", out)
    stats = json.loads((out / "codex-stats.json").read_text())
    assert stats["roles"] == {"worker": 1}
    assert stats["cwd_top"] == [["/tmp/first", 1]]
    assert stats["parse_errors"] == 1


def test_negative_transcript_windows_are_rejected(tmp_path):
    for option in ("--oldest", "--middle", "--newest"):
        result = subprocess.run([sys.executable, str(DISTILL), "transcripts", str(tmp_path), option, "-1"], capture_output=True, text=True)
        assert result.returncode == 2 and "must be non-negative" in result.stderr


def test_secret_absent_from_every_artifact(tmp_path):
    secret = "sk-abcdefghijklmnop"
    history_source = tmp_path / "history.jsonl"
    history_source.write_text(json.dumps({"display": secret, "timestamp": "2026-01-01T00:00:00"}) + "\n")
    history_out = tmp_path / "history-out"; run("history", history_source, "--out", history_out)
    project = tmp_path / "project"; project.mkdir(); transcript(project / "a.jsonl", [secret])
    transcript_out = tmp_path / "transcript-out"; run("transcripts", project, "--out", transcript_out)
    codex_source = tmp_path / "codex"; codex_source.mkdir()
    (codex_source / "a.jsonl").write_text(json.dumps({"cwd": f"/tmp/{secret}"}) + "\n")
    codex_out = tmp_path / "codex-out"; run("codex", codex_source, "--out", codex_out)
    artifacts = [history_out / "history-stats.json", history_out / "history-stats.md",
                 transcript_out / "transcripts-stats.json", transcript_out / "user-voice-sample.txt",
                 codex_out / "codex-stats.json", codex_out / "codex-stats.md"]
    assert all(secret not in artifact.read_text() for artifact in artifacts)
