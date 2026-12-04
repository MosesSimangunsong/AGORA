"""Simulasi versi "hello world".

Tujuannya hanya membuktikan alur ujung ke ujung berjalan:
skenario masuk -> persona muncul -> percakapan dikirim real-time -> laporan.
Logika simulasi sungguhan (riset, 30-50 persona, opini, ronde) dibangun di atas file ini.
"""

import asyncio
import json
from collections.abc import Awaitable, Callable

from openai import AsyncOpenAI

from . import config

Send = Callable[[dict], Awaitable[None]]

PERSONAS = [
    {"id": "p1", "name": "Budi", "role": "Mahasiswa", "position": [-3, 0], "formal": False},
    {"id": "p2", "name": "Sinta", "role": "Mahasiswa", "position": [3, 0], "formal": False},
    {"id": "p3", "name": "Pak Hendra", "role": "Dosen", "position": [0, -4], "formal": True},
    {"id": "p4", "name": "Bu Rina", "role": "Rektor", "position": [0, 4], "formal": True},
]

DUMMY_LINES = [
    {"speakerId": "p1", "text": "Eh, lu udah denger belum? Gila sih ini.", "stance": "netral"},
    {"speakerId": "p2", "text": "Iya gua denger. Gua sih nggak setuju banget.", "stance": "menolak"},
    {"speakerId": "p3", "text": "Mari kita tenang dulu dan lihat informasinya dengan jernih.", "stance": "netral"},
    {"speakerId": "p4", "text": "Kampus akan segera mengeluarkan pernyataan resmi.", "stance": "setuju"},
    {"speakerId": "p1", "text": "Yaudah deh, gua ikut kata Pak Hendra aja.", "stance": "setuju"},
]

MAX_ROUNDS = 2  # hello world cukup 2 ronde; versi penuh maksimal 5
LINE_DELAY_SECONDS = 1.5


async def generate_lines(scenario: str) -> list[dict]:
    """Minta LLM membuat dialog singkat. Jika gagal, pakai dialog dummy."""
    if not config.GEMINI_API_KEY:
        return DUMMY_LINES

    roster = "\n".join(
        f'- {p["id"]}: {p["name"]}, {p["role"]}, gaya bicara {"formal dan sopan" if p["formal"] else "informal Jakarta (lu, gua)"}'
        for p in PERSONAS
    )
    instructions = (
        "Kamu menulis dialog untuk simulasi masyarakat. Balas HANYA dengan JSON array, tanpa teks lain. "
        'Setiap item: {"speakerId": "<id>", "text": "<satu kalimat>", "stance": "setuju" | "menolak" | "netral"}. '
        "Buat 6 kalimat bergantian yang bereaksi terhadap skenario. Patuhi gaya bicara setiap persona.\n"
        f"Persona:\n{roster}"
    )
    try:
        client = AsyncOpenAI(api_key=config.GEMINI_API_KEY, base_url=config.LLM_BASE_URL)
        response = await client.chat.completions.create(
            model=config.GEMINI_MODEL,
            messages=[
                {"role": "system", "content": instructions},
                {"role": "user", "content": f"Skenario: {scenario}"},
            ],
        )
        text = (response.choices[0].message.content or "").strip()
        if text.startswith("```"):  # Gemini sering membungkus JSON dengan blok kode
            text = text.strip("`").removeprefix("json").strip()
        lines = json.loads(text)
        valid_ids = {p["id"] for p in PERSONAS}
        return [line for line in lines if line.get("speakerId") in valid_ids] or DUMMY_LINES
    except Exception as exc:  # noqa: BLE001 - hello world: jangan sampai demo berhenti
        print(f"[AGORA] LLM gagal, memakai dialog dummy: {exc}")
        return DUMMY_LINES


async def run(scenario: str, send: Send) -> None:
    await send({"type": "status", "text": "Menyiapkan masyarakat..."})
    personas = [{k: v for k, v in p.items() if k != "formal"} for p in PERSONAS]
    await send({"type": "personas", "personas": personas})

    lines = await generate_lines(scenario)
    per_round = max(1, len(lines) // MAX_ROUNDS)
    for index, line in enumerate(lines):
        if index % per_round == 0 and index // per_round < MAX_ROUNDS:
            await send({"type": "round", "round": index // per_round + 1, "maxRounds": MAX_ROUNDS})
        await send({"type": "chat", **line})
        await asyncio.sleep(LINE_DELAY_SECONDS)

    await send({
        "type": "done",
        "summary": f'Simulasi "{scenario}" selesai. Ini laporan contoh; isi laporan sebenarnya dibuat di US-11.',
    })
