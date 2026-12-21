"""Panggilan LLM untuk engine agen: menyusun skenario, keputusan per agen, dan penjelasan laporan.

LLM hanya mengusulkan. Hasilnya selalu divalidasi Python (`validate_profile`, `agents.Decision`), dan
LLM tidak pernah menghitung skor. `LLM_MOCK=1` memakai jawaban tiruan untuk uji tanpa API key.
"""

import json
import threading
import time
from collections import deque
from pathlib import Path

from openai import APIConnectionError, InternalServerError, OpenAI, RateLimitError

from . import config
from .personas import LEANINGS, LEVELS, persona_for_prompt, stance_text, template_persona
from .population import POPULATION_MAX, POPULATION_MIN, validate_profile
from .scene import PHOTO_ORIENTATION, PROCEDURAL, fixed_place_for_prompt, layout_rules_for_prompt, place_name, with_scene
from .world import validate_layout

REQUEST_TIMEOUT_SECONDS = 30
# Galat sementara (server 5xx, timeout, koneksi putus) dicoba ulang dua kali dengan jeda yang makin panjang.
# Galat 429 dicoba ulang sekali setelah jendela per menit sempat bergeser; bila kuota harian yang habis,
# percobaan itu juga gagal dan pengguna mendapat pesan kuota.
RETRY_DELAYS_SECONDS = (2.0, 6.0)
RATE_LIMIT_RETRY_SECONDS = 15.0
TRANSIENT_ERRORS = (InternalServerError, APIConnectionError)  # APITimeoutError turunan APIConnectionError
EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "examples"
# Mode tiruan: kata kunci prompt -> profil contoh (dengan scene plan-nya). Urutan = prioritas.
def fixed_roles(written, fixed: list[dict]) -> list[dict]:
    """Peran skenario lanjutan: kelompok, jumlah, zona, dan penampilan dari skenario sebelumnya; dampak dan bobot
    kepentingan dari jawaban AI untuk prompt baru (peran yang tidak ditulis AI memakai dampak 0)."""
    by_id = {r.get("role_id"): r for r in written if isinstance(r, dict)} if isinstance(written, list) else {}
    return [{**{"impact": 0, "interest_weights": {}}, **by_id.get(role["role_id"], {}), **role} for role in fixed]


def mark_individuals(personas: list, individuals) -> list:
    """Lengkapi tanda "dari prompt": bila AI menyebut N individu khusus tapi menandai kurang dari N persona, persona
    yang belum bertanda ditandai berurutan dengan kutipan yang belum terpakai (AI menulis individu itu paling awal)."""
    quotes = [q.strip() for q in individuals if isinstance(q, str) and q.strip()] if isinstance(individuals, list) else []
    people = [p for p in personas if isinstance(p, dict)]
    used = {p.get("prompt_note") for p in people if p.get("from_prompt")}
    spare = [q for q in quotes if q not in used]
    missing = min(len(quotes), len(people)) - sum(bool(p.get("from_prompt")) for p in people)
    for person in people:
        if missing <= 0 or not spare:
            break
        if not person.get("from_prompt"):
            person["from_prompt"], person["prompt_note"] = True, spare.pop(0)
            missing -= 1
    return personas


MOCK_TOPICS = (
    ("kebun-sawit", ("sawit", "perkebunan")),
    ("ruang-rapat", ("ruang rapat", "ruangan", "aula")),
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


def quota_error(error: Exception) -> LLMUnavailable:
    return LLMUnavailable(
        "Kuota API Gemini sedang habis (429). Tunggu beberapa menit; bila tetap gagal, kuota harian "
        "habis dan pulih esok hari. Untuk mencoba alur tanpa kuota, pakai LLM_MOCK=1."
    )


SCAN_SUMMARY_MAX = 300
# Denah bebas tiruan (mode tanpa API): ruang santai kantor dengan sofa L, TV, dan pohon natal.
MOCK_ROOM_OBJECTS = [
    {"type": "sofa_l", "x": 0.3, "z": 0.72, "facing": "up"},
    {"type": "rug", "x": 0.42, "z": 0.52},
    {"type": "coffee_table", "x": 0.45, "z": 0.5},
    {"type": "tv", "x": 0.62, "z": 0.3},
    {"type": "xmas_tree", "x": 0.82, "z": 0.35},
    {"type": "bar_table", "x": 0.08, "z": 0.35, "facing": "right"},
    {"type": "pendant_lamps", "x": 0.06, "z": 0.12},
]
POPULATION_GUIDE = (
    "`population` = jumlah agen {lo}-{hi} sesuai besar tempat dan berapa orang yang wajar ada di sana sekaligus: "
    "kafe, kedai, atau ruang kecil 10-20; kelas, kantor, atau aula 20-35; kampus, desa, pasar, atau kota 40-50. "
    "Bila prompt menyebut jumlah orang atau agen (misalnya \"15 orang\"), pakai jumlah itu; bila prompt menyebut "
    "jumlah per kelompok (misalnya 6 developer, 4 PO, dan 2 supervisor), population = jumlah semuanya (12)"
).format(lo=POPULATION_MIN, hi=POPULATION_MAX)


def scan_population(value) -> int | None:
    """Perkiraan jumlah orang dari scan foto, dibatasi ke rentang populasi; None bila tidak masuk akal."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return max(POPULATION_MIN, min(POPULATION_MAX, round(value)))
    return None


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

    def ask(self, system: str, user: str, schema: dict | None = None, image: str | None = None) -> str:
        """Satu panggilan chat. `image` (data URL) dikirim sebagai bagian pesan pengguna untuk model multimodal.

        Galat sementara (TRANSIENT_ERRORS) dicoba ulang sampai dua kali, galat 429 sekali; percobaan ulang ikut
        dihitung batas per menit.
        """
        extra = {"response_format": {"type": "json_schema", "json_schema": {"name": "keputusan", "strict": True, "schema": schema}}} if schema else {}
        content = user if image is None else [{"type": "text", "text": user}, {"type": "image_url", "image_url": {"url": image}}]
        retries, rate_retried = 0, False
        while True:
            self.limit.wait()
            try:
                response = self.client.chat.completions.create(
                    model=config.LLM_MODEL,
                    messages=[{"role": "system", "content": system}, {"role": "user", "content": content}],
                    reasoning_effort="minimal", **extra,
                )
                return response.choices[0].message.content or ""
            except TRANSIENT_ERRORS:
                if retries == len(RETRY_DELAYS_SECONDS):
                    raise
                time.sleep(RETRY_DELAYS_SECONDS[retries])
                retries += 1
            except RateLimitError:
                if rate_retried:
                    raise
                rate_retried = True
                time.sleep(RATE_LIMIT_RETRY_SECONDS)

    def compile_scenario(self, prompt: str, image: str | None = None, layout: dict | None = None,
                         agents: int | None = None, agents_hint: int | None = None,
                         roles: list[dict] | None = None, setting: str | None = None) -> tuple[dict, list[str]]:
        """Prompt -> profil skenario. `setting` (map Blender bawaan pilihan pengguna) dan `layout` (denah hasil scan
        atau dari pustaka tempat) dipakai apa adanya;
        `roles` (skenario lanjutan di proyek) menetapkan kelompok dan jumlahnya, AI hanya menyusun ulang sikapnya;
        `agents` (jumlah agen pilihan pengguna) juga. `agents_hint` (perkiraan dari foto) kalah oleh jumlah di prompt."""
        hint = (f" Perkiraan dari foto tempat: {agents_hint} orang; pakai perkiraan itu HANYA bila prompt tidak "
                "menyebut jumlah orang atau jumlah per kelompok." if agents_hint and not agents else "")
        system = (
            "Kamu menyusun profil skenario untuk simulasi masyarakat sintetis: satu kebijakan atau kejadian yang "
            "membuat orang setuju atau menolak. "
            "Prompt yang berupa kejadian, tren, atau isu (misalnya harga barang naik, teknologi baru, bencana, berita) "
            "JANGAN ditolak: ubah menjadi satu pertanyaan sikap yang bisa diperdebatkan sekelompok orang yang terdampak, "
            "lalu tulis di main_question (misalnya harga RAM naik -> \"Apakah kantor sebaiknya menunda pembelian laptop "
            "baru sampai harga RAM turun?\"). "
            'Balas {"error": "<alasan singkat>"} HANYA bila prompt sama sekali bukan situasi sosial (salam, soal hitungan, '
            "permintaan kode) atau meminta konten yang berbahaya. "
            "Selain itu balas HANYA JSON dengan struktur dan aturan yang sama persis seperti contoh: "
            "3-5 kepentingan, 3-7 peran dengan total count sama dengan population, 3-8 argumen dengan minimal satu direction 1 dan satu -1, "
            "release_round 1-5, impact -1..1, strength 0..1, appearance salah satu casual/formal/uniform/worker/student, "
            "speech_style formal/informal. Tulis dalam bahasa Indonesia.\n"
            "Peran dan count WAJIB persis seperti yang disebut prompt (nama kelompok dan jumlahnya). SIKAP tiap kelompok "
            "yang disebut prompt WAJIB diikuti: kelompok yang ingin/mendukung beri impact positif (0.3..1); yang ragu "
            "beri impact negatif ringan (-0.2..-0.5); yang khawatir/keberatan/menolak beri impact negatif (-0.5..-1); "
            "kelompok yang sikapnya tidak disebut boleh mendekati 0. Untuk setiap sikap yang disebut prompt, buat "
            "argumen yang mewakili alasan kelompok itu dengan release_round 1 dan kelompok itu di initial_holders, "
            "supaya sejak ronde pertama setiap peran berbicara sesuai sikapnya; argumen yang tidak disebut prompt "
            "boleh muncul di ronde berikutnya.\n"
            + (f"`population` WAJIB {agents} (pilihan pengguna).\n" if agents else f"{POPULATION_GUIDE}.{hint}\n")
            + (
                # Map bawaan pilihan pengguna: AI hanya menempatkan tiap peran di zona yang cocok.
                f"TEMPAT SUDAH DITETAPKAN pengguna: map bawaan {fixed_place_for_prompt(setting)} Tulis `setting` "
                f"\"{setting}\" tanpa `layout`. Setiap peran WAJIB punya `home_zone`: zona tempat peran itu biasanya "
                "berada, salah satu dari center/north/south/east/west sesuai label zonanya.\n" if setting else
                # Tempat sudah ditetapkan (scan foto atau pustaka tempat): aturan merancang denah tidak perlu dikirim.
                "TEMPAT SUDAH DITETAPKAN pengguna: pakai setting \"prosedural\" dan layout berikut persis, jangan "
                "diubah (tidak perlu ditulis ulang di balasanmu). Setiap peran WAJIB punya `home_zone`: zona tempat peran itu biasanya berada, salah satu dari "
                "center/north/south/east/west sesuai label zonanya: "
                f"{json.dumps(layout, ensure_ascii=False)}\n" if layout else
                "Rancang juga TEMPAT-nya sendiri: `setting` WAJIB \"prosedural\" dan tulis `layout` yang spesifik untuk "
                "situasi di prompt (bukan tempat umum), dengan nama tempat, landmark, label zona, jenis isi, dan warna yang "
                "khas. Misalnya kantor vendor software berbeda dari kantor bank atau kantor pemerintahan; tunjukkan itu "
                "lewat jenis zona dan labelnya. Setiap peran WAJIB punya `home_zone`: zona tempat peran itu biasanya "
                "berada, salah satu dari center/north/south/east/west sesuai label zona di layout.\n"
                f"Aturan layout: {layout_rules_for_prompt()}\n"
                "Bila pengguna melampirkan FOTO tempat, tempat diambil dari foto itu: tentukan "
                "environment indoor bila foto di dalam ruangan, pilih jenis zona sesuai benda yang terlihat (meja, kursi, rak, "
                "sofa, ranjang, pohon, gedung), isi palette dengan warna dominan lantai/tanah, dinding, dan aksen di foto, "
                "pilih landmark bila ada benda pusat (podium, patung, air mancur), dan beri label zona sesuai bagian foto. "
                "Skenario tetap mengikuti teks prompt.\n"
            )
            + (
                "ORANG SUDAH DITETAPKAN (skenario lanjutan dengan orang yang sama): `roles` WAJIB berisi peran berikut, "
                "dengan role_id, label, count, appearance, speech_style, dan home_zone (bila tertulis) yang sama persis; "
                "peran tanpa home_zone kamu tempatkan sendiri di zona tempat ini yang cocok. Yang kamu susun "
                "ulang untuk prompt ini hanya impact dan interest_weights tiap peran, lalu argumen (initial_holders "
                f"memakai role_id ini): {json.dumps(roles, ensure_ascii=False)}\n" if roles else ""
            )
            + f"Contoh:\n{json.dumps(example_with_scene('kebun-sawit') | {'population': 50}, ensure_ascii=False, indent=1)}"
        )
        user, last_error = f"Prompt: {prompt}" + ("\n(Foto tempat terlampir.)" if image else ""), None
        for _ in range(2):  # satu kali minta ulang jika profil ditolak validasi
            try:
                data = parse_json(self.ask(system, user if last_error is None else f"{user}\nPerbaiki kesalahan ini: {last_error}", image=image))
                if "error" in data:
                    raise LLMUnavailable(f"Prompt ditolak: {data['error']}")
                if setting is not None:  # map bawaan pilihan pengguna menang atas apa pun yang ditulis AI
                    data["setting"] = setting
                    data.pop("layout", None)
                elif layout is not None:  # begitu juga denah pengguna
                    data["setting"], data["layout"] = PROCEDURAL, layout
                if agents is not None:  # begitu juga jumlah agennya
                    data["population"] = agents
                if roles is not None:  # dan kelompok orangnya
                    data["roles"] = fixed_roles(data.get("roles"), roles)
                if setting is None and data.get("setting") != PROCEDURAL:
                    raise ValueError(f'setting harus "{PROCEDURAL}" dengan layout buatanmu sendiri.')
                return validate_profile(data)
            except LLMUnavailable:
                raise
            except RateLimitError as error:  # sudah dicoba ulang sekali di ask()
                raise quota_error(error) from error
            except Exception as error:  # noqa: BLE001 - JSON rusak atau profil tidak valid
                last_error = str(error)
        raise LLMUnavailable(f"Gagal menyusun skenario dari prompt: {last_error}")

    def scan_photo(self, image: str) -> tuple[dict, list[str]]:
        """Foto tempat -> ringkasan + denah (layout) dengan catatan `seen` per zona, untuk ditinjau pengguna."""
        system = (
            "Kamu memindai FOTO sebuah tempat untuk dibangun ulang sebagai map 3D sederhana. Balas HANYA JSON "
            '{"summary": "<2-3 kalimat bahasa Indonesia: tempat apa ini dan apa saja yang terlihat>", '
            '"population": <perkiraan jumlah orang yang wajar ada di tempat ini sekaligus>, "layout": {...}}. '
            f"{POPULATION_GUIDE}; ruangan kecil tertutup cukup 10-15. "
            f"Bagi foto menjadi lima zona menurut letaknya: {PHOTO_ORIENTATION}. Untuk tiap zona tulis `label` "
            "(nama bagian itu), `kind` (jenis isi yang paling mirip dengan benda di bagian itu), `amount` (banyaknya "
            "benda di bagian itu), dan `seen` (benda apa yang terlihat di bagian foto itu). environment indoor bila foto "
            "di dalam ruangan. palette = warna dominan lantai/tanah, dinding, dan aksen yang benar-benar terlihat. "
            "wall_items = benda yang menempel di dinding. JANGAN mengarang benda yang tidak terlihat: bagian foto yang "
            "kosong, terpotong, atau tidak terlihat beri kind open (indoor) atau plaza (outdoor) dengan amount few, dan "
            "tulis di seen bahwa bagian itu tidak terlihat.\n"
            "Untuk foto DI DALAM RUANGAN, tulis juga denah bebas: `objects` = SETIAP benda besar yang terlihat, satu "
            "entri per benda (sofa L = satu sofa_l, dua sofa = dua entri), di letaknya pada LANTAI menurut foto. "
            "`landmark` WAJIB none (tidak ada benda tambahan di tengah); meja bar pulau ditulis sebagai objek bar. "
            "Isi `walls` (glass bila dinding/jendela kaca dari lantai ke langit-langit) dan `size_m` = perkiraan "
            "[lebar, dalam] bagian ruangan yang terlihat dalam meter. "
            'Bila foto bukan foto tempat (wajah close-up, dokumen, tangkapan layar teks), balas {"error": "<alasan singkat>"}.\n'
            f"Aturan layout: {layout_rules_for_prompt()}"
        )
        user, last_error = "Pindai foto tempat terlampir.", None
        for _ in range(2):
            try:
                data = parse_json(self.ask(system, user if last_error is None else f"{user}\nPerbaiki kesalahan ini: {last_error}", image=image))
                if "error" in data:
                    raise LLMUnavailable(f"Foto tidak bisa dipindai: {data['error']}")
                layout, corrections = validate_layout(data.get("layout"))
                summary = data.get("summary") if isinstance(data.get("summary"), str) else ""
                result = {"summary": summary.strip()[:SCAN_SUMMARY_MAX], "layout": layout}
                population = scan_population(data.get("population"))
                if population is not None:
                    result["population"] = population
                return result, corrections
            except LLMUnavailable:
                raise
            except RateLimitError as error:
                raise quota_error(error) from error
            except Exception as error:  # noqa: BLE001 - JSON rusak atau denah tidak valid
                last_error = str(error)
        raise LLMUnavailable(f"Gagal memindai foto: {last_error}")

    def decide(self, context: dict) -> dict:
        system = (
            "Kamu memerankan SATU orang dalam simulasi masyarakat sintetis (tempatnya ada di self.place bila ada). Putuskan tindakanmu ronde ini "
            "hanya dari informasi yang kamu terima. Balas HANYA JSON: "
            '{"action": "idle|speak|approach|leave", "target_id": "<agent_id kenalan atau null>", '
            '"speech": "<1-2 kalimat, maks 200 karakter, kosong bila tidak bicara>", "argument_id": "<id argumen yang kamu ketahui atau null>", '
            '"expressed_stance": "support|neutral|oppose", "emotion": "<satu kata>", "reason_summary": "<maks 150 karakter>"}. '
            "speak dan approach wajib punya target_id dari daftar contacts (kenalan dan orang di dekatmu). Daftar itu urutannya acak, bukan peringkat: pilih lawan bicara karena alasan, misalnya hubungan (your_trust), orang yang tadi berbicara kepadamu (spoke_to_you), atau yang berada di dekatmu. Jangan menyebut fakta atau argumen yang tidak kamu ketahui. "
            "Ikuti gaya bicaramu: formal = sopan dan baku, informal = santai (gue/lu boleh). "
            "Bila self.persona ada, kamu ADALAH orang itu: bicara dengan cara_bicara-nya, bertindak sesuai sifat dan "
            "latarnya, dan dahulukan hal yang_dipedulikan-nya. "
            "Jangan memperkenalkan diri atau menyebut namamu sendiri; langsung sampaikan pendapat atau tanggapanmu. "
            "Jika ada yang berbicara kepadamu di memori, tanggapi ucapannya."
        )
        return parse_json(self.ask(system, json.dumps(context, ensure_ascii=False), decision_schema(context)))

    def write_personas(self, prompt: str, profile: dict, role: dict, names: list[str]) -> list[dict]:
        """Persona untuk satu peran. Level sifat diubah Python menjadi angka engine (lihat personas.py)."""
        level = {"type": "string", "enum": list(LEVELS)}
        item = {"type": "object", "additionalProperties": False, "properties": {
            "name": {"type": "string", "enum": names}, "age": {"type": "integer"},
            "background": {"type": "string"}, "traits": {"type": "array", "items": {"type": "string"}},
            "speech": {"type": "string"}, "worry": {"type": "string"},
            "stubbornness": level, "influence": level, "activity": level,
            "leaning": {"type": "string", "enum": list(LEANINGS)},
            "from_prompt": {"type": "boolean"}, "prompt_note": {"type": "string"},
        }}
        item["required"] = list(item["properties"])
        # `individuals` ditulis lebih dulu: daftar kutipan individu khusus untuk kelompok ini, supaya tanda
        # "dari prompt" tidak bergantung pada AI yang kadang lupa mengisi from_prompt (lihat mark_individuals).
        schema = {"type": "object", "additionalProperties": False, "required": ["individuals", "personas"],
                  "properties": {"individuals": {"type": "array", "items": {"type": "string"}},
                                 "personas": {"type": "array", "items": item}}}
        system = (
            "Kamu membuat persona orang-orang untuk simulasi masyarakat sintetis. Balas HANYA JSON "
            "{\"individuals\": [...], \"personas\": [...]}.\n"
            f"Buat TEPAT {len(names)} persona untuk kelompok \"{role['label']}\", satu per nama berikut: "
            f"{', '.join(names)}. Sikap kelompok ini terhadap pertanyaan: {stance_text(role['impact'])}.\n"
            "Aturan:\n"
            "- Bila prompt menyebut individu khusus di kelompok ini (misalnya \"satu di antaranya agak perfeksionis\", "
            "\"2 di antaranya baru lulus\", atau \"satu penengah, satu tegas\"), buat persona itu persis sebanyak yang "
            "disebut, masing-masing berbeda sesuai deskripsinya: from_prompt true dan prompt_note berisi kutipan singkat "
            "dari prompt. Ini berlaku juga bila SETIAP anggota kelompok disebut satu per satu: semuanya from_prompt true. "
            "Isi `individuals` lebih dulu: satu kutipan singkat dari prompt per individu khusus kelompok ini, "
            "berurutan seperti di prompt (kosong bila tidak ada); persona individu itu ditulis paling awal dengan "
            "urutan yang sama. "
            "Sifat yang disebut sekaligus untuk SELURUH kelompok tanpa membedakan orangnya (misalnya \"3 intern yang "
            "antusias\") menjadi watak dasar semua anggota dengan from_prompt false. "
            "Persona selain individu khusus from_prompt false dan prompt_note kosong.\n"
            "- Variasikan umur, latar, dan sifat, tetap masuk akal untuk peran ini di tempat ini. traits 2-4 kata sifat "
            "singkat; background 1-2 kalimat (maks 160 karakter); speech = gambaran GAYA bicaranya, bukan contoh kalimat "
            "(misalnya \"singkat, sering menanyakan bukti\"; maks 100 karakter); worry = "
            "hal yang paling ia pedulikan soal keputusan ini (maks 120 karakter). Bahasa Indonesia.\n"
            "- Tiga sifat perilaku (low/medium/high), pilih yang cocok dengan wataknya:\n"
            "  stubbornness = seberapa teguh memegang pendapat awal: high untuk keras kepala, perfeksionis, berprinsip "
            "kuat, atau berpengalaman lama; low untuk mudah ikut arus, baru, atau ragu-ragu.\n"
            "  influence = seberapa didengar orang lain: high untuk senior, dihormati, pemimpin informal; low untuk "
            "orang baru atau yang jarang didengar.\n"
            "  activity = seberapa sering angkat bicara: high untuk vokal atau cerewet; low untuk pendiam.\n"
            "- leaning menggeser sikap orang ini dari sikap kelompoknya: role untuk kebanyakan orang; more_oppose atau "
            "more_support bila watak atau latarnya membuat ia lebih kritis atau lebih antusias; much_more_oppose atau "
            "much_more_support hanya bila prompt atau latarnya jelas menunjukkan itu. Jangan buat semua orang sama."
        )
        user = (f"Prompt pengguna: {prompt}\nPertanyaan utama: {profile['main_question']}\n"
                f"Tempat: {place_name(profile) or '-'}")
        try:
            data = parse_json(self.ask(system, user, schema))
        except RateLimitError as error:
            raise quota_error(error) from error
        personas = data.get("personas")
        if not isinstance(personas, list):
            raise ValueError("Jawaban persona tanpa daftar personas.")
        return mark_individuals(personas, data.get("individuals"))

    def rewrite_worries(self, prompt: str, profile: dict, role: dict, personas: list[dict]) -> dict[str, str]:
        """Orang yang sama di skenario lanjutan: hal yang dipedulikan tiap orang satu peran ditulis ulang untuk prompt ini."""
        names = [p["name"] for p in personas]
        item = {"type": "object", "additionalProperties": False, "required": ["name", "worry"],
                "properties": {"name": {"type": "string", "enum": names}, "worry": {"type": "string"}}}
        schema = {"type": "object", "additionalProperties": False, "required": ["worries"],
                  "properties": {"worries": {"type": "array", "items": item}}}
        system = (
            'Orang-orang ini sama dengan skenario sebelumnya, kini menghadapi skenario baru. Balas HANYA JSON '
            '{"worries": [{"name": "...", "worry": "..."}]}, satu per orang. worry = SATU kalimat bahasa Indonesia '
            "(maks 120 karakter) tentang hal yang paling ia pedulikan soal keputusan di skenario ini, sesuai wataknya, "
            "latarnya, dan perannya. Jangan ubah wataknya."
        )
        user = json.dumps({"skenario": prompt, "pertanyaan": profile["main_question"], "peran": role["label"],
                           "sikap_kelompok": stance_text(role["impact"]),
                           "orang": [{"name": p["name"]} | persona_for_prompt(p) for p in personas]}, ensure_ascii=False)
        try:
            data = parse_json(self.ask(system, user, schema))
        except RateLimitError as error:
            raise quota_error(error) from error
        worries = {str(w.get("name")): str(w.get("worry", "")).strip() for w in data.get("worries", []) if isinstance(w, dict)}
        return {name: worry for name, worry in worries.items() if name in names and worry}

    def adapt_character(self, prompt: str, profile: dict, role: dict, persona: dict, new_role: bool) -> dict:
        """Karakter pustaka di skenario barunya: `worry` selalu ditulis ulang, `background` hanya bila perannya berganti."""
        schema = {"type": "object", "additionalProperties": False, "required": ["background", "worry"],
                  "properties": {"background": {"type": "string"}, "worry": {"type": "string"}}}
        system = (
            'Orang ini dipakai ulang di skenario baru. Balas HANYA JSON {"background": "...", "worry": "..."} dalam '
            "bahasa Indonesia. worry = SATU kalimat (maks 120 karakter) tentang hal yang paling ia pedulikan soal "
            "keputusan di skenario ini, sesuai wataknya dan perannya sekarang. "
            + ("background = latarnya ditulis ulang untuk peran barunya (1-2 kalimat, maks 160 karakter); pertahankan "
               "watak, umur, dan pengalaman hidupnya yang masih cocok." if new_role else
               "background = salin latarnya apa adanya.")
        )
        user = json.dumps({"skenario": prompt, "pertanyaan": profile["main_question"], "peran_sekarang": role["label"],
                           "sikap_kelompok": stance_text(role["impact"]), "orang": persona_for_prompt(persona)},
                          ensure_ascii=False)
        try:
            data = parse_json(self.ask(system, user, schema))
        except RateLimitError as error:
            raise quota_error(error) from error
        if not str(data.get("worry", "")).strip():
            raise ValueError("Jawaban tanpa worry.")
        return data

    def compare(self, facts: dict) -> str:
        """Penjelasan perbedaan 2-3 skenario untuk orang awam (lihat compare.py)."""
        system = (
            "Bandingkan hasil beberapa skenario simulasi masyarakat sintetis untuk orang awam dalam satu paragraf 3-5 "
            "kalimat bahasa Indonesia, tanpa daftar poin. Jelaskan perbedaan terpenting antar skenario dan dugaan "
            "penyebabnya dari perbedaan skenario dan sikap kelompoknya; bila orang_sama true, sebut bahwa orangnya sama "
            "sehingga perbedaan berasal dari skenarionya. Angka yang kamu sebut harus persis berasal dari data, jangan "
            "menghitung angka baru. Akhiri dengan pengingat bahwa ini simulasi eksploratif, bukan prediksi."
        )
        return self.ask(system, json.dumps(facts, ensure_ascii=False)).strip()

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

    def compile_scenario(self, prompt: str, image: str | None = None, layout: dict | None = None,
                         agents: int | None = None, agents_hint: int | None = None,
                         roles: list[dict] | None = None, setting: str | None = None) -> tuple[dict, list[str]]:
        # Mode tiruan tidak membaca jumlah dari prompt, jadi perkiraan foto (`agents_hint`) diabaikan.
        # Mode tiruan tidak bisa melihat foto: foto, denah hasil scan, atau map bawaan apa pun dianggap ruangan.
        # Skenario lanjutan (roles) juga: topik tiruannya bisa lain dari skenario pertama.
        text = prompt.lower() + (" ruangan" if image or layout or setting or roles else "")
        for name, keywords in MOCK_TOPICS:
            if any(word in text for word in keywords):
                raw = example_with_scene(name)
                if setting is not None:
                    raw = {k: v for k, v in raw.items() if k != "layout"} | {"setting": setting}
                elif layout is not None:
                    raw = raw | {"setting": PROCEDURAL, "layout": layout}
                if agents is not None:
                    raw = raw | {"population": agents}
                if roles is not None:
                    raw = raw | {"roles": fixed_roles(raw["roles"], roles)}
                return validate_profile(raw)
        raise LLMUnavailable("Prompt ditolak: mode tiruan hanya mengenal skenario sawit, ruangan/aula, motor, obat/klinik, dan kantor/WFO.")

    def scan_photo(self, image: str) -> tuple[dict, list[str]]:
        layout = json.loads(json.dumps(example_with_scene("ruang-rapat")["layout"]))
        for zone in layout["zones"].values():
            zone["seen"] = f"[tiruan] {zone['label']}"
        layout["wall_items"] = ["whiteboard", "clock", "screen"]
        layout |= {"landmark": "none", "walls": "glass", "size_m": [12, 9], "objects": MOCK_ROOM_OBJECTS}
        result, corrections = validate_layout(layout)
        return {"summary": "[tiruan] Mode tiruan tidak melihat foto; denah contoh ruang rapat dipakai.", "layout": result,
                "population": 20}, corrections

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

    def write_personas(self, prompt: str, profile: dict, role: dict, names: list[str]) -> list[dict]:
        # Watak contoh yang deterministik; kata "perfeksionis" di prompt menandai orang pertama sebagai persona dari prompt.
        personas = [template_persona(role, name, i) for i, name in enumerate(names)]
        if "perfeksionis" in prompt.lower() and personas:
            personas[0] |= {"traits": ["perfeksionis", "teliti"], "stubbornness": "high", "leaning": "more_oppose",
                            "from_prompt": True, "prompt_note": "agak perfeksionis"}
        return personas

    def adapt_character(self, prompt: str, profile: dict, role: dict, persona: dict, new_role: bool) -> dict:
        background = f"[tiruan] {role['label']}. {persona['background']}" if new_role else persona["background"]
        return {"background": background, "worry": f"[tiruan] Dampak keputusan ini bagi {role['label'].lower()} seperti dirinya."}

    def rewrite_worries(self, prompt: str, profile: dict, role: dict, personas: list[dict]) -> dict[str, str]:
        return {p["name"]: f"[tiruan] {profile['main_question']}" for p in personas}

    def compare(self, facts: dict) -> str:
        first, last = facts["skenario"][0], facts["skenario"][-1]
        return (f"[tiruan] Skenario 1 berakhir {first['sebaran_akhir']['oppose']} menolak, skenario {last['nomor']} "
                f"berakhir {last['sebaran_akhir']['oppose']} menolak. Ini simulasi eksploratif, bukan prediksi.")

    def explain(self, report: dict) -> str:
        final = report["final_distribution"]
        return (f"[tiruan] Di akhir simulasi: {final['support']} setuju, {final['neutral']} netral, "
                f"{final['oppose']} menolak. Ini simulasi eksploratif, bukan prediksi.")


def make_llm():
    return Mock() if config.LLM_MOCK else ChatLLM()
