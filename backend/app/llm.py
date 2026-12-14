"""Panggilan LLM untuk engine agen: menyusun skenario, keputusan per agen, dan penjelasan laporan.

LLM hanya mengusulkan. Hasilnya selalu divalidasi Python (`validate_profile`, `agents.Decision`), dan
LLM tidak pernah menghitung skor. `LLM_MOCK=1` memakai jawaban tiruan untuk uji tanpa API key.
"""

import json
import threading
import time
from collections import deque
from pathlib import Path

from openai import OpenAI

from . import config
from .population import validate_profile
from .scene import catalog_for_prompt, with_scene

REQUEST_TIMEOUT_SECONDS = 30
EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "examples"
# Mode tiruan: kata kunci prompt -> profil contoh (dengan scene plan-nya). Urutan = prioritas.
MOCK_TOPICS = (
    ("kebun-sawit", ("sawit", "perkebunan")),
    ("campus-motor", ("motor",)),
    ("campus-medicine", ("obat", "resep", "klinik")),
    ("kantor-wfo", ("kantor", "wfo", "wfh", "karyawan")),
)


def example_with_scene(name: str) -> dict:
    # Profil khusus mode tiruan (backend/examples/mock) sudah memuat scene plan-nya, termasuk denah prosedural;
    # foldernya terpisah supaya tidak ikut muncul di pilihan skenario siap pakai.
    mock_path = EXAMPLES_DIR / "mock" / f"{name}.json"
    if mock_path.exists():
        return json.loads(mock_path.read_text(encoding="utf-8"))
    return with_scene(json.loads((EXAMPLES_DIR / f"{name}.json").read_text(encoding="utf-8")), name)


class LLMUnavailable(RuntimeError):
    """LLM tidak bisa dipakai (key kosong atau prompt ditolak); run tidak dimulai."""


class RateLimit:
    """Menunggu (bukan melewati) bila kuota per menit penuh, supaya keputusan agen tidak hilang."""

    def __init__(self, rpm: int):
        self.rpm, self.calls, self.lock = max(1, rpm), deque(), threading.Lock()

    def wait(self):
        with self.lock:
            while True:
                now = time.monotonic()
                while self.calls and now - self.calls[0] >= 60:
                    self.calls.popleft()
                if len(self.calls) < self.rpm:
                    self.calls.append(now)
                    return
                time.sleep(60 - (now - self.calls[0]) + 0.05)


_limit = RateLimit(config.LLM_RPM)


def parse_json(text: str) -> dict:
    """JSON dari jawaban model; model sering membungkusnya dengan blok kode."""
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("json").strip()
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("Jawaban LLM bukan objek JSON.")
    return data


def decision_schema(context: dict) -> dict:
    """Skema keluaran agen: target dan argumen hanya boleh dari daftar milik agen ini."""
    def choice(values):
        return {"type": ["string", "null"], "enum": [*values, None]}
    props = {
        "action": {"type": "string", "enum": ["idle", "speak", "approach", "leave"]},
        "target_id": choice(c["agent_id"] for c in context["contacts"]),
        "speech": {"type": "string"},
        "argument_id": choice(a["argument_id"] for a in context["known_arguments"]),
        "expressed_stance": {"type": "string", "enum": ["support", "neutral", "oppose"]},
        "emotion": {"type": "string"},
        "reason_summary": {"type": "string"},
    }
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


class ChatLLM:
    """Gemini atau OpenAI, sesuai key yang terisi (lihat `config.LLM_PROVIDER`)."""

    def __init__(self, client: OpenAI | None = None, limit: RateLimit = _limit):
        if client is None and not config.LLM_API_KEY:
            raise LLMUnavailable("API key belum diisi: isi GEMINI_API_KEY atau OPENAI_API_KEY di file .env.")
        self.client = client or OpenAI(
            api_key=config.LLM_API_KEY, base_url=config.LLM_BASE_URL,
            timeout=REQUEST_TIMEOUT_SECONDS, max_retries=0,
        )
        self.limit = limit
        self.name = config.LLM_PROVIDER

    def ask(self, system: str, user: str, schema: dict | None = None) -> str:
        self.limit.wait()
        extra = {"response_format": {"type": "json_schema", "json_schema": {"name": "keputusan", "strict": True, "schema": schema}}} if schema else {}
        response = self.client.chat.completions.create(
            model=config.LLM_MODEL,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            reasoning_effort="minimal", **extra,
        )
        return response.choices[0].message.content or ""

    def compile_scenario(self, prompt: str) -> tuple[dict, list[str]]:
        system = (
            "Kamu menyusun profil skenario untuk simulasi masyarakat sintetis: satu kebijakan atau kejadian yang "
            "membuat orang setuju atau menolak. "
            'Jika prompt bukan skenario kebijakan atau kejadian yang bisa diperdebatkan sekelompok orang, balas {"error": "<alasan singkat>"}. '
            "Selain itu balas HANYA JSON dengan struktur dan aturan yang sama persis seperti contoh: "
            "3-5 kepentingan, 3-7 peran dengan total count 50, 3-8 argumen dengan minimal satu direction 1 dan satu -1, "
            "release_round 1-5, impact -1..1, strength 0..1, appearance salah satu casual/formal/uniform/worker/student, "
            "speech_style formal/informal. Tulis dalam bahasa Indonesia.\n"
            "Pilih juga TEMPAT: `setting` WAJIB salah satu id di katalog berikut. Pakai map yang sudah ada bila tempatnya "
            "memang cocok dengan situasi di prompt; bila tidak ada yang cocok, pakai \"prosedural\" dan tulis `layout` "
            "yang menggambarkan tempat itu. Setiap peran WAJIB punya `home_zone`: zona tempat peran itu biasanya "
            "berada, salah satu dari center/north/south/east/west sesuai label zona tempat yang dipilih.\n"
            f"Katalog tempat:\n{catalog_for_prompt()}\n"
            f"Contoh:\n{json.dumps(example_with_scene('campus-motor'), ensure_ascii=False, indent=1)}"
        )
        user, last_error = f"Prompt: {prompt}", None
        for _ in range(2):  # satu kali minta ulang jika profil ditolak validasi
            try:
                data = parse_json(self.ask(system, user if last_error is None else f"{user}\nPerbaiki kesalahan ini: {last_error}"))
                if "error" in data:
                    raise LLMUnavailable(f"Prompt ditolak: {data['error']}")
                return validate_profile(data)
            except LLMUnavailable:
                raise
            except Exception as error:  # noqa: BLE001 - JSON rusak atau profil tidak valid
                last_error = str(error)
        raise LLMUnavailable(f"Gagal menyusun skenario dari prompt: {last_error}")

    def decide(self, context: dict) -> dict:
        system = (
            "Kamu memerankan SATU orang dalam simulasi masyarakat sintetis (tempatnya ada di self.place bila ada). Putuskan tindakanmu ronde ini "
            "hanya dari informasi yang kamu terima. Balas HANYA JSON: "
            '{"action": "idle|speak|approach|leave", "target_id": "<agent_id kenalan atau null>", '
            '"speech": "<1-2 kalimat, maks 200 karakter, kosong bila tidak bicara>", "argument_id": "<id argumen yang kamu ketahui atau null>", '
            '"expressed_stance": "support|neutral|oppose", "emotion": "<satu kata>", "reason_summary": "<maks 150 karakter>"}. '
            "speak dan approach wajib punya target_id dari daftar contacts (kenalan dan orang di dekatmu). Daftar itu urutannya acak, bukan peringkat: pilih lawan bicara karena alasan, misalnya hubungan (your_trust), orang yang tadi berbicara kepadamu (spoke_to_you), atau yang berada di dekatmu. Jangan menyebut fakta atau argumen yang tidak kamu ketahui. "
            "Ikuti gaya bicaramu: formal = sopan dan baku, informal = santai (gue/lu boleh). "
            "Jangan memperkenalkan diri atau menyebut namamu sendiri; langsung sampaikan pendapat atau tanggapanmu. "
            "Jika ada yang berbicara kepadamu di memori, tanggapi ucapannya."
        )
        return parse_json(self.ask(system, json.dumps(context, ensure_ascii=False), decision_schema(context)))

    def explain(self, report: dict) -> str:
        system = (
            "Jelaskan hasil simulasi masyarakat sintetis kepada orang awam dalam satu paragraf 3-4 kalimat bahasa Indonesia, "
            "tanpa daftar poin dan tanpa mengulang instruksi ini. Ceritakan apa yang terjadi dan artinya, bukan sekadar menyalin angka. "
            "Angka yang kamu sebut harus persis berasal dari data yang diberikan, jangan menghitung angka baru. average_opinion_level_by_round adalah TINGKAT opini rata-rata (-1 menolak, +1 setuju), bukan perubahan; besar perubahannya ada di average_opinion_change_total. Pindah kelompok hanya sebanyak agents_changed_group. Akhiri dengan pengingat bahwa ini simulasi eksploratif, bukan prediksi."
        )
        return self.ask(system, json.dumps(report, ensure_ascii=False)).strip()


class Mock:
    """Jawaban tiruan yang deterministik: untuk tes dan untuk mencoba alur sebelum API key ada."""

    name = "mock"

    def compile_scenario(self, prompt: str) -> tuple[dict, list[str]]:
        text = prompt.lower()
        for name, keywords in MOCK_TOPICS:
            if any(word in text for word in keywords):
                return validate_profile(example_with_scene(name))
        raise LLMUnavailable("Prompt ditolak: mode tiruan hanya mengenal skenario sawit, motor, obat/klinik, dan kantor/WFO.")

    def decide(self, context: dict) -> dict:
        me, contacts = context["self"], context["contacts"]
        talked = [m["from_id"] for m in context["memories"] if m.get("from_id") in {c["agent_id"] for c in contacts}]
        target = talked[-1] if talked else contacts[(context["round"] + len(me["name"])) % len(contacts)]["agent_id"]
        known = context["known_arguments"]
        if context["round"] % 4 == 0 and not talked:
            return {"action": "approach", "target_id": target, "emotion": "penasaran", "reason_summary": "Ingin mendengar pendapatnya."}
        argument = known[context["round"] % len(known)] if known else None
        reply = " (membalas)" if talked else ""
        return {
            "action": "speak", "target_id": target,
            "speech": f"[tiruan] {argument['summary'] if argument else 'Aku belum yakin soal aturan ini.'}{reply}",
            "argument_id": argument["argument_id"] if argument else None,
            "expressed_stance": me["stance"], "emotion": "tenang", "reason_summary": "Jawaban tiruan.",
        }

    def explain(self, report: dict) -> str:
        final = report["final_distribution"]
        return (f"[tiruan] Di akhir simulasi: {final['support']} setuju, {final['neutral']} netral, "
                f"{final['oppose']} menolak. Ini simulasi eksploratif, bukan prediksi.")


def make_llm():
    return Mock() if config.LLM_MOCK else ChatLLM()
