import json
from pathlib import Path
from scripts.excavate import inventory, markdown


def test_inventory_counts_without_reading(tmp_path, monkeypatch):
    sessions = tmp_path / ".codex/sessions"; sessions.mkdir(parents=True)
    (sessions / "a.jsonl").write_text("abc")
    (sessions / "ignored.txt").write_text("larger")
    original = Path.open
    monkeypatch.setattr(Path, "open", lambda *a, **k: (_ for _ in ()).throw(AssertionError("content read")))
    data = inventory(tmp_path)
    monkeypatch.setattr(Path, "open", original)
    assert data["sources"][0]["files"] == 1 and data["sources"][0]["bytes"] == 3


def test_empty_and_unknown(tmp_path):
    assert "no sources found" in markdown(inventory(tmp_path))
    unknown = tmp_path / ".claude/projects"; unknown.mkdir(parents=True); (unknown / "x.txt").write_text("x")
    data = inventory(tmp_path)
    assert data["skipped_unknown"] and "Skipped/unknown" in markdown(data)


def test_claude_projects_depth_classification(tmp_path):
    # main sessions at depth 2, subagent transcripts at depth 3+
    proj = tmp_path / ".claude/projects/-Users-x-repo"
    (proj / "uuid-dir").mkdir(parents=True)
    (proj / "main.jsonl").write_text("{}\n")
    (proj / "uuid-dir/agent.jsonl").write_text("{}\n")
    rows = {x["tool"]: x for x in inventory(tmp_path)["sources"]}
    assert rows["Claude projects"]["files"] == 1
    assert rows["Claude subagents"]["files"] == 1


def test_markdown_includes_signature(tmp_path):
    sessions = tmp_path / ".codex/sessions"; sessions.mkdir(parents=True)
    (sessions / "a.jsonl").write_text("{}\n")
    rendered = markdown(inventory(tmp_path))
    assert "| Signature |" in rendered
    assert "dir of JSONL rollout files" in rendered
