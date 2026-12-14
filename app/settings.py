"""設定: .env の読み込みと、AI(Claude かモック)の選択。"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env():
    """プロジェクト直下の .env を読む(すでに環境変数にあるものは上書きしない)。"""
    p = ROOT / ".env"
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def make_ai(mode: str | None = None):
    mode = mode or os.environ.get("AI_MODE", "claude")
    if mode == "mock":
        from .mock_ai import MockAI
        return MockAI()
    from .ai import ClaudeAI
    return ClaudeAI()
