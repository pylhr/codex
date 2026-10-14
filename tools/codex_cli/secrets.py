"""Best-effort secret and sensitive-file scanning.

Values of detected secrets are NEVER included in findings or output: only the
path, line number, and a short issue label are reported. This reduces risk but
cannot guarantee that every secret is found.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

# Filenames that are never allowed into the public archive.
PROHIBITED_FILENAMES = {
    ".env",
    ".env.local",
    ".env.production",
    ".env.development",
    ".env.test",
    "credentials.json",
    "credential.json",
    "secrets.json",
    "secrets.yaml",
    "secrets.yml",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
    ".npmrc",
    ".pypirc",
    ".netrc",
    "_netrc",
    ".htpasswd",
    "serviceaccountkey.json",
    "service-account.json",
}

PROHIBITED_SUFFIXES = {
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".keystore",
    ".jks",
    ".ppk",
    ".asc",
    ".gpg",
}

PROHIBITED_PATTERNS = (
    re.compile(r"^\.env(\.|$)"),
    re.compile(r"\.pem$"),
    re.compile(r"\.key$"),
    re.compile(r"secret(s)?[._-].*\.(json|ya?ml|toml|ini|cfg|txt)$", re.IGNORECASE),
    re.compile(r".*credentials.*\.(json|ya?ml|toml)$", re.IGNORECASE),
)

SECRET_PATTERNS: tuple[tuple[str, re.Pattern], ...] = (
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("AWS access key id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b")),
    ("GitHub fine-grained token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{60,}\b")),
    ("OpenAI API key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{20,}\b")),
    ("Anthropic API key", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Stripe key", re.compile(r"\b(?:sk|pk)_(?:live|test)_[A-Za-z0-9]{16,}\b")),
    ("JSON Web Token", re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.eyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\b")),
    ("connection string", re.compile(r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^\s:@/]+:[^\s:@/]+@")),
    ("generic secret assignment", re.compile(
        r"""(?i)\b(?:api[_-]?key|apikey|secret|secret[_-]?key|access[_-]?token|auth[_-]?token|"""
        r"""password|passwd|client[_-]?secret)\b\s*[:=]\s*['"]([^'"\s]{12,})['"]"""
    )),
    ("bearer token", re.compile(r"(?i)\bAuthorization\b\s*[:=]\s*['\"]?Bearer\s+[A-Za-z0-9._\-]{20,}")),
)

# Files we do not scan for content patterns (binary or not meaningful).
SKIP_SCAN_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".pdf", ".mp4", ".webm", ".mov", ".ico", ".woff", ".woff2"}


@dataclass
class Finding:
    path: str
    kind: str
    line: int | None = None
    detail: str = ""

    def format(self) -> str:
        location = f"{self.path}:{self.line}" if self.line else self.path
        suffix = f" ({self.detail})" if self.detail else ""
        return f"[{self.kind}] {location}{suffix}"


def is_prohibited_filename(name: str) -> str | None:
    """Return a short reason string when ``name`` is a prohibited file."""
    lowered = name.lower()
    if lowered in PROHIBITED_FILENAMES:
        return "sensitive filename"
    suffix = Path(lowered).suffix
    if suffix in PROHIBITED_SUFFIXES:
        return f"sensitive file type ({suffix})"
    for pattern in PROHIBITED_PATTERNS:
        if pattern.search(lowered):
            return "sensitive filename pattern"
    return None


def _iter_lines(path: Path):
    try:
        with open(path, "r", encoding="utf-8", errors="strict") as handle:
            for number, line in enumerate(handle, start=1):
                yield number, line
    except (UnicodeDecodeError, OSError):
        return


def scan_text(text: str, path_label: str) -> list[Finding]:
    findings: list[Finding] = []
    for index, line in enumerate(text.splitlines(), start=1):
        for kind, pattern in SECRET_PATTERNS:
            if pattern.search(line):
                findings.append(Finding(path=path_label, kind=kind, line=index))
    return findings


def scan_file(path: Path, label: str | None = None) -> list[Finding]:
    label = label or str(path)
    findings: list[Finding] = []
    reason = is_prohibited_filename(path.name)
    if reason:
        findings.append(Finding(path=label, kind=reason))
    if path.suffix.lower() in SKIP_SCAN_SUFFIXES:
        return findings
    for number, line in _iter_lines(path):
        for kind, pattern in SECRET_PATTERNS:
            if pattern.search(line):
                findings.append(Finding(path=label, kind=kind, line=number))
    return findings


def scan_paths(paths: list[Path], base: Path | None = None) -> list[Finding]:
    findings: list[Finding] = []
    for path in paths:
        label = path.name
        if base is not None:
            try:
                label = str(path.resolve().relative_to(base.resolve())).replace("\\", "/")
            except (ValueError, OSError):
                label = str(path)
        findings.extend(scan_file(path, label))
    return findings


def redact_line(line: str) -> str:
    """Return ``line`` with any detected secret token replaced by ``***``."""
    redacted = line
    for _, pattern in SECRET_PATTERNS:
        redacted = pattern.sub("***", redacted)
    return redacted
