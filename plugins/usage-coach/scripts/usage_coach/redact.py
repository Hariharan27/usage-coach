"""Hides secrets and email addresses before any text is shown to Claude, stored, or put in the report."""
from __future__ import annotations

import re

HIDDEN = "[hidden]"

# ASCII matching keeps word boundaries working next to other scripts, such as Tamil.
_RULES = [(re.compile(pattern, re.ASCII | flags), replacement) for pattern, replacement, flags in (
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", HIDDEN, re.DOTALL),
    (r"\b(?:sk|pk|rk)[-_](?:ant-|live[-_]|test[-_]|proj-)?[A-Za-z0-9_-]{16,}", HIDDEN, 0),
    (r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_-]{16,})", HIDDEN, 0),
    (r"\b(?:gsk_[A-Za-z0-9]{20,}|xox[abeoprs]-[A-Za-z0-9-]{10,}|AIza[A-Za-z0-9_-]{30,}|hf_[A-Za-z0-9]{20,}|npm_[A-Za-z0-9]{30,})", HIDDEN, 0),
    (r"\b(?:AKIA|ASIA|ABIA|ACCA)[A-Z0-9]{16}\b", HIDDEN, 0),
    # Amazon Bedrock keys, long-lived and short-lived. A real one is over 100 characters; a shorter match also hides one that was cut.
    (r"\b(?:ABSK[A-Za-z0-9+/]{20,}={0,2}|bedrock-api-key-[A-Za-z0-9+/=_%-]{16,})", HIDDEN, 0),
    (r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b", HIDDEN, 0),  # Telegram bot token
    (r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}(?:\.[A-Za-z0-9_-]+)?", HIDDEN, 0),  # JSON web token
    (r"\b([a-z][a-z0-9+.-]*://)[^\s/@:]+:[^\s/@]+@", rf"\1{HIDDEN}@", re.IGNORECASE),  # user:password in a URL
    (r"\b(authorization\s*[:=]\s*(?:bearer|basic)?\s*|bearer\s+)[A-Za-z0-9._~+/=-]{12,}", rf"\1{HIDDEN}", re.IGNORECASE),
    (r"\b[\w.%+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}\b(?!:)", "[email]", re.IGNORECASE),  # not git@host:path
    # A variable with more after the secret word: "AWS_BEARER_TOKEN_BEDROCK=x". Only long values, so TOKEN_LIMIT=4000 stays.
    (r"\b([A-Z0-9_]*(?:PASSWORD|SECRET|TOKEN|API_?KEY|ACCESS_?KEY)_[A-Z0-9_]+[\"']?\s*[:=]\s*[\"']?)[^\s,;\"']{16,}", rf"\1{HIDDEN}", 0),
    # "password is x", "API_KEY=x", "token: x"
    (r"((?:pass(?:word|wd|code|phrase)?|pwd|pin|otp|secret|token|api[ _-]?key|access[ _-]?key|client[ _-]?secret|credentials?)[\"']?"
     r"\s*(?:[:=]|\bis\b)\s*)(?:\"[^\"\n]*\"|'[^'\n]*'|[^\s,;]+)", rf"\1{HIDDEN}", re.IGNORECASE),
)]


def redact(text: str) -> str:
    for pattern, replacement in _RULES:
        text = pattern.sub(replacement, text)
    return text


def snippet(text: str, limit: int) -> str:
    """Redacts first, then shortens, so a cut can never leave part of a secret behind."""
    clean = re.sub(r"\s+", " ", redact(text)).strip()
    return clean if len(clean) <= limit else clean[:limit - 1].rstrip() + "…"
