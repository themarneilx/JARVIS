"""Exercise terminal confirmation without starting services or installing anything."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize('confirmation', ['', 'yes', 'UPDATE'])
def test_only_explicit_update_stops_jarvis_and_runs_updater(tmp_path, monkeypatch, confirmation):
    path = Path(__file__).resolve().parents[2] / 'scripts/update-hermes.py'
    spec = importlib.util.spec_from_file_location('hermes_updater', path)
    updater = importlib.util.module_from_spec(spec)
    monkeypatch.syspath_prepend(str(path.parents[1] / 'backend'))
    spec.loader.exec_module(updater)
    updater.ROOT = tmp_path
    terminal = SimpleNamespace(isatty=lambda: True)
    updater.sys = SimpleNamespace(stdin=terminal, stdout=terminal)
    monkeypatch.setattr(updater.os, 'geteuid', lambda: 1000)
    monkeypatch.setenv('API_SERVER_KEY', 'fixture')
    monkeypatch.setenv('HOME', str(tmp_path))
    answers = iter([confirmation, 'n'])
    updater.input = lambda prompt: next(answers)
    calls = []

    def run(command, *, env, check):
        assert check and 'API_SERVER_KEY' not in env
        assert env['HERMES_HOME'] == str(tmp_path / '.hermes')
        assert command[0] == str(tmp_path / '.local/bin/hermes')
        calls.append(command[1:])

    updater.subprocess = SimpleNamespace(run=run)
    updater.stop_recorded = lambda root, name, **kwargs: calls.append(['stop', name])
    updater.main()
    expected = [['update', '--plan']]
    if confirmation == 'UPDATE':
        expected += [['stop', 'backend'], ['stop', 'hermes'], ['update']]
    assert calls == expected
