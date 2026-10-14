"""Secret and prohibited-file scanning tests."""

from __future__ import annotations

from pathlib import Path

from codex_cli import secrets


def test_prohibited_filenames() -> None:
    assert secrets.is_prohibited_filename(".env")
    assert secrets.is_prohibited_filename("id_rsa")
    assert secrets.is_prohibited_filename("server.pem")
    assert secrets.is_prohibited_filename("credentials.json")
    assert secrets.is_prohibited_filename("secrets_prod.yaml")
    assert secrets.is_prohibited_filename("main.py") is None
    assert secrets.is_prohibited_filename("README.md") is None


def test_detects_common_secret_patterns(tmp_path: Path) -> None:
    samples = {
        "aws.txt": "AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE\n",
        "github.txt": "token = ghp_" + "a" * 36 + "\n",
        "openai.txt": 'key = "sk-' + "b" * 32 + '"\n',
        "private.pem.txt": "-----BEGIN RSA PRIVATE KEY-----\n",
        "db.txt": "postgres://user:supersecret@localhost:5432/db\n",
        "assign.py": 'password = "hunter2hunter2"\n',
    }
    for name, content in samples.items():
        path = tmp_path / name
        path.write_text(content, encoding="utf-8")
        findings = secrets.scan_file(path, name)
        assert findings, f"expected a finding for {name}"


def test_clean_file_has_no_findings(tmp_path: Path) -> None:
    path = tmp_path / "clean.py"
    path.write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    assert secrets.scan_file(path, "clean.py") == []


def test_findings_never_contain_secret_value(tmp_path: Path) -> None:
    token = "ghp_" + "c" * 36
    path = tmp_path / "leak.txt"
    path.write_text(f"TOKEN={token}\n", encoding="utf-8")
    findings = secrets.scan_file(path, "leak.txt")
    assert findings
    for finding in findings:
        assert token not in finding.format()
        assert token not in finding.detail


def test_redact_line() -> None:
    line = "api_key = 'sk-" + "d" * 32 + "'"
    redacted = secrets.redact_line(line)
    assert "d" * 32 not in redacted
    assert "***" in redacted
