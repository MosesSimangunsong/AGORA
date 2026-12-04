"""Penulis dialog berbasis Gemini untuk hook `write_dialogue` milik engine.

Engine tetap deterministik: penulis hanya mengganti teks kalimat, tidak memengaruhi skor atau
jadwal. Setiap run dibatasi `MAX_CALLS_PER_RUN` panggilan dan semua run dibatasi `GEMINI_RPM` per menit. Setelah batas habis, atau bila Gemini
gagal berulang kali, penulis mengembalikan None sehingga engine memakai kalimat cadangan.
"""

import hashlib
import json
import time
from collections import OrderedDict, deque

from openai import OpenAI

from . import config

MAX_CALLS_PER_RUN = 30
MAX_CONSECUTIVE_FAILURES = 3
REQUEST_TIMEOUT_SECONDS = 10
CACHE_LIMIT = 500

# Sambung ulang SSE menghitung ulang run yang sama. Cache ini membuat kalimat yang sudah ditulis
# tidak diminta lagi (dan tidak menghabiskan kuota) serta tetap identik di tontonan ulang.
_cache: OrderedDict[str, str] = OrderedDict()

# Paket gratis Gemini dibatasi per menit (mis. 15/menit untuk gemini-3.5-flash-lite). Kuota itu milik key,
# bukan milik satu run, jadi jendela waktunya dipakai bersama semua run. Bila penuh, penulis tidak
# menunggu (agar tontonan tidak macet) dan engine memakai kalimat cadangan.
_recent_calls: deque[float] = deque()


def _rate_slot_free(now: float) -> bool:
    while _recent_calls and now - _recent_calls[0] >= 60:
        _recent_calls.popleft()
    return len(_recent_calls) < config.GEMINI_RPM

SYSTEM_PROMPT = (
    "Kamu menulis satu kalimat dialog untuk simulasi masyarakat. "
    "Tulis dalam bahasa Indonesia, maksimal 200 karakter, tanpa tanda kutip dan tanpa nama pembicara di awal. "
    "Sampaikan HANYA isi argumen yang diberikan, jangan menambah fakta, angka, atau argumen lain. "
    "Patuhi gaya bicara: 'formal' = sopan dan baku, 'informal' = santai sehari-hari (gue/lu boleh). "
    "Balas hanya dengan kalimatnya."
)


def _prompt(context: dict) -> str:
    speaker, listener, argument = context["speaker"], context["listener"], context["argument"]
    return (
        f"Pertanyaan utama: {context['main_question']}\n"
        f"Pembicara: {speaker['display_name']} ({speaker['role_label']}), gaya bicara {speaker['speech_style']}.\n"
        f"Lawan bicara: {listener['display_name']} ({listener['role_label']}).\n"
        f"Argumen yang disampaikan: {argument['summary']}"
    )


class GeminiWriter:
    def __init__(self, run_key: str, max_calls: int = MAX_CALLS_PER_RUN, client: OpenAI | None = None):
        self.run_key = run_key
        self.max_calls = max_calls
        self.calls = 0  # jumlah permintaan ke Gemini (berhasil atau gagal)
        self.failures = 0  # gagal beruntun
        self._client = client

    def _get_client(self) -> OpenAI:
        if self._client is None:
            self._client = OpenAI(
                api_key=config.GEMINI_API_KEY, base_url=config.LLM_BASE_URL,
                timeout=REQUEST_TIMEOUT_SECONDS, max_retries=0,
            )
        return self._client

    def __call__(self, context: dict) -> str | None:
        key = "|".join((
            self.run_key, str(context["round"]), context["speaker"]["agent_id"],
            context["listener"]["agent_id"], context["argument"]["argument_id"],
        ))
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
        if self.calls >= self.max_calls or self.failures >= MAX_CONSECUTIVE_FAILURES:
            return None
        now = time.monotonic()
        if not _rate_slot_free(now):
            return None
        _recent_calls.append(now)
        self.calls += 1
        try:
            response = self._get_client().chat.completions.create(
                model=config.GEMINI_MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": _prompt(context)},
                ],
                reasoning_effort="minimal",  # sesedikit mungkin "berpikir" supaya cepat ("none" ditolak model 3.5)
            )
            text = (response.choices[0].message.content or "").strip().strip('"')
        except Exception as exc:  # noqa: BLE001 - kegagalan LLM tidak boleh menghentikan run
            self.failures += 1
            print(f"[AGORA] Gemini gagal ({self.calls}/{self.max_calls}): {exc}")
            return None
        self.failures = 0
        if text:
            _cache[key] = text
            if len(_cache) > CACHE_LIMIT:
                _cache.popitem(last=False)
        return text or None


def make_writer(profile: dict, seed: int) -> GeminiWriter | None:
    """Penulis untuk satu run, atau None bila key belum diisi (run memakai kalimat cadangan)."""
    if not config.GEMINI_API_KEY:
        return None
    digest = hashlib.sha256(json.dumps(profile, sort_keys=True).encode()).hexdigest()[:16]
    return GeminiWriter(f"{digest}|{seed}")
