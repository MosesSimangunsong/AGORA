"""Membaca konfigurasi dari file .env di root repo."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()

# Dua key boleh diisi bersamaan; satu dipilih otomatis. Gemini didahulukan karena gratis dan default tim.
if GEMINI_API_KEY or not OPENAI_API_KEY:
    LLM_PROVIDER = "gemini"
    LLM_API_KEY = GEMINI_API_KEY
    LLM_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.5-flash-lite"
    # Batas permintaan per menit paket yang dipakai (gemini-3.5-flash-lite gratis: 15).
    LLM_RPM = int(os.getenv("GEMINI_RPM", "") or "15")
    LLM_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
else:
    LLM_PROVIDER = "openai"
    LLM_API_KEY = OPENAI_API_KEY
    LLM_MODEL = os.getenv("OPENAI_MODEL", "").strip() or "gpt-5-nano"
    LLM_RPM = int(os.getenv("OPENAI_RPM", "") or "60")
    LLM_BASE_URL = "https://api.openai.com/v1"
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "").strip()
# 1 = engine agen memakai jawaban LLM tiruan (untuk mencoba alur tanpa API key; layar memberi label "tiruan").
LLM_MOCK = os.getenv("LLM_MOCK", "").strip() == "1"
