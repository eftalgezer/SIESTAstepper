"""Exercise the output path without installing a SIESTA executable."""
import subprocess
import sys
from unittest.mock import MagicMock

import pytest

from SIESTAstepper import core
# Keep the original function even when the project tests replace core._command.
from .testers import _command


def test_live_output(monkeypatch, tmp_path, capsys):
    log = tmp_path / "run.log"
    monkeypatch.setattr(core.settings, "log", str(log))

    def output():
        yield b"first line\n"
        # Both destinations must see the first line before the next one arrives.
        assert log.read_bytes() == b"first line\n"
        assert capsys.readouterr().out.endswith("first line\n")
        yield b"last line"

    job = MagicMock()
    job.stdout = output()
    monkeypatch.setattr(core, "Popen", MagicMock(return_value=job))
    job.__enter__.return_value = job
    _command("C", issingle=True)

    assert log.read_bytes() == b"first line\nlast line"
    assert capsys.readouterr().out == "last line"


@pytest.mark.parametrize("output, status, single, expected", [
    (b"step 1\nJob completed\n", 0, False, ["C"]),
    (b"step 1\r\nJob completed\r\n", 0, False, ["C"]),
    (b"Job completed\n", 0, True, []),
    (b"Job completed\n", 1, False, []),
    (b"interrupted\n", 0, False, []),
    (b"", 0, False, []),
])
def test_command_exit(monkeypatch, tmp_path, output, status, single, expected):
    log = tmp_path / "run.log"
    calls = []

    def launch(args, **kwargs):
        script = "import sys; sys.stdout.buffer.write(%r); sys.exit(%d)" % (output, status)
        return subprocess.Popen([sys.executable, "-c", script], **kwargs)

    monkeypatch.setattr(core.settings, "log", str(log))
    monkeypatch.setattr(core, "Popen", launch)
    monkeypatch.setattr(core, "run", calls.append)
    _command("C", issingle=single)

    assert log.read_bytes() == output
    assert calls == expected
