"""Membaca konfigurasi dari file .env di root repo."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
# Batas permintaan per menit paket Gemini yang dipakai (gemini-3.5-flash-lite gratis: 15).
GEMINI_RPM = int(os.getenv("GEMINI_RPM", "15") or "15")
# Endpoint Gemini yang kompatibel dengan SDK OpenAI.
LLM_BASE_URL = os.getenv(
    "LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"
).strip()
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "").strip()
# 1 = engine agen memakai jawaban LLM tiruan (untuk mencoba alur tanpa API key; layar memberi label "tiruan").
LLM_MOCK = os.getenv("LLM_MOCK", "").strip() == "1"
