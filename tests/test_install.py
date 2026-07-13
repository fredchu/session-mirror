import os
import subprocess
from pathlib import Path


ROOT = Path(__file__).parents[1]
INSTALL = ROOT / "install.sh"


def home_fixture(tmp_path):
    home = tmp_path / "home"
    for relative in (".claude/skills", ".codex/skills", ".pi/agent/skills", ".hermes/skills/research"):
        (home / relative).mkdir(parents=True)
    return home


def install(home, *args):
    env = os.environ.copy(); env["HOME"] = str(home)
    return subprocess.run([str(INSTALL), *args], env=env, capture_output=True, text=True, check=True)


def targets(home):
    return [home / relative / "session-mirror" for relative in
            (".claude/skills", ".codex/skills", ".pi/agent/skills", ".hermes/skills/research")]


def test_fresh_install_and_rerun(tmp_path):
    home = home_fixture(tmp_path)
    install(home)
    assert all(path.is_symlink() and path.resolve() == ROOT for path in targets(home))
    result = install(home)
    assert result.stdout.count("already installed") == 4


def test_real_directory_collision_survives(tmp_path):
    home = home_fixture(tmp_path); collision = targets(home)[0]
    collision.mkdir(); marker = collision / "keep"; marker.write_text("yes")
    result = install(home)
    assert "warning: collision" in result.stderr
    assert collision.is_dir() and not collision.is_symlink() and marker.read_text() == "yes"


def test_uninstall_only_removes_owned_links(tmp_path):
    home = home_fixture(tmp_path); install(home)
    foreign_target = tmp_path / "foreign"; foreign_target.mkdir()
    foreign_link = targets(home)[0]; foreign_link.unlink(); foreign_link.symlink_to(foreign_target)
    result = install(home, "--uninstall")
    assert foreign_link.is_symlink() and foreign_link.resolve() == foreign_target
    assert all(not path.exists() for path in targets(home)[1:])
    assert "warning: foreign symlink" in result.stderr
