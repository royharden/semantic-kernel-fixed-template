import asyncio
import builtins
import hashlib
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
from urllib.parse import unquote, urlparse

import pytest
import preflight as app


def run(payload):
    return asyncio.run(app.preflight(payload))


@pytest.mark.parametrize("value,expected,count", [
    ("hello", "Review item: hello", 18),
    (chr(0xFFFD), "Review item: " + chr(0xFFFD), 16),
    ("<tag>&", "Review item: &lt;tag&gt;&amp;", 29),
])
def test_render(value, expected, count):
    assert run({"input": value}) == {"rendered": expected, "utf8_bytes": count}


@pytest.mark.parametrize("payload", [
    {}, {"input": None}, {"input": 1}, {"input": False}, {"input": []},
    {"input": ""}, {"input": " \n\t"}, {"input": "x" * 4097},
    {"input": chr(0xFFFD) * 1366}, {"input": "ok", "template": "bad"}, [],
])
def test_reject_before_library(payload):
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name.startswith("semantic_kernel"):
            raise AssertionError("library invoked")
        return original_import(name, *args, **kwargs)

    with patch("builtins.__import__", side_effect=guarded_import):
        with pytest.raises(ValueError):
            run(payload)


def test_boundary_and_determinism():
    for value in ("x" * 4096, chr(0xFFFD) * 1365 + "x"):
        result = run({"input": value})
        assert result["utf8_bytes"] == 4109
        assert app.serialize(result) == app.serialize(run({"input": value}))


def test_template_like_text_stays_literal():
    value = "{{sample}}"
    expected = "Review item: " + value
    assert run({"input": value}) == {
        "rendered": expected, "utf8_bytes": len(expected.encode("utf-8"))
    }


@pytest.mark.parametrize("payload", [{}, {"input": " "}, {"input": 2},
    {"input": "x" * 4097}, {"input": "ok", "extra": True}])
def test_cli_no_partial_output(payload):
    proc = subprocess.run([sys.executable, "preflight.py"], input=json.dumps(payload),
                          text=True, capture_output=True)
    assert proc.returncode == 2
    assert proc.stdout == ""
    assert proc.stderr.startswith("Invalid input:")


def test_installed_origin():
    root = Path(__file__).resolve().parent
    dist = distribution("semantic-kernel")
    assert dist.version == "1.46.0"
    origin = json.loads(dist.read_text("direct_url.json"))
    assert Path(unquote(urlparse(origin["url"]).path)).resolve() == root / ".source"
    source = root / ".source/semantic_kernel"
    installed = Path(dist.locate_file("semantic_kernel"))
    files = list(source.rglob("*.py"))
    assert len(files) > 100
    for path in files:
        actual = installed / path.relative_to(source)
        assert hashlib.sha256(actual.read_bytes()).digest() == hashlib.sha256(path.read_bytes()).digest()


def test_isolated_environment():
    assert os.environ["OTEL_SDK_DISABLED"] == "true"
    assert os.environ["OTEL_TRACES_EXPORTER"] == "none"
    assert os.environ["OTEL_METRICS_EXPORTER"] == "none"
    assert os.environ["OTEL_LOGS_EXPORTER"] == "none"
    assert os.environ["HOME"] == os.environ["USERPROFILE"]
    assert Path(os.environ["HOME"]).name.startswith("session-")
    assert not any(key.endswith(("API_KEY", "TOKEN", "SECRET")) for key in os.environ)
