import json
import sys

import pytest

from tracequery.cli import main


def test_cli_evaluation_report_is_machine_readable(tmp_path, monkeypatch, capsys):
    destination = tmp_path / "report.json"
    monkeypatch.setattr(sys, "argv", ["tracequery", "evaluate", "--output", str(destination)])
    with pytest.raises(SystemExit) as result:
        main()
    assert result.value.code == 0
    assert json.loads(capsys.readouterr().out)["summaries"]["semantic_candidate"]["passed"] == 36
    assert len(json.loads(destination.read_text())["cases"]) == 36


def test_server_cli_passes_explicit_binding(monkeypatch):
    import uvicorn

    called = []
    monkeypatch.setattr(uvicorn, "run", lambda *args, **kwargs: called.append((args, kwargs)))
    monkeypatch.setattr(sys, "argv", ["tracequery", "serve", "--port", "8765"])
    main()
    assert called[0][1] == {"host": "127.0.0.1", "port": 8765}
