# Social Simulation Ruleset v0.2

> **Penting:** ini **hipotesis model yang dirancang**, bukan aturan yang terbukti menggambarkan manusia. Koefisien adalah config yang diuji dengan test. Output bukan prediksi sosial nyata.

**Perubahan dari v0.1:** angka dampak, kepentingan, dan argumen kini berasal dari **profil skenario** (dibuat AI, divalidasi, dikunci) agar prompt bebas bisa disimulasikan. Lihat [Decisions](14-DECISIONS-ASSUMPTIONS.md) D-07.

## 1. Model overview

- **Populasi** `N = 50`. **Ronde** `T = 5`.
- **Input skenario:** profil skenario terkunci (bagian 3).
- **Graf** `G=(V,E)` sparse dan berarah; setiap edge punya trust dan influence weight.
- **Event-driven:** hanya event/transisi valid yang mengubah state.
- **Deterministik:** seeded PRNG untuk scheduler dan rumus. Dialog AI bisa berbeda saat rerun; replay dari rekaman selalu sama.

## 2. Per-agent state

```text
AgentState = {
  agent_id,
  role_id,                          // dari profil
  stance_score: integer [-100,100],
  confidence: float [0,1],
  persuadability: float [0,1],
  influence_strength: float [0,1],
  interests: {interest_id: weight [0,1]},   // id dari profil
  policy_impact: float [-1,1],      // dari peran + variasi
  known_information: set<argument_id>,
  memories: list<MemoryRef> (maks 5),
  zone_id: center | north | south | east | west,
  activity: IDLE | WALK | TALK | LISTEN | REACT
}
```

Label sikap diturunkan dari skor:
- `score ≤ -21` → `oppose` (menolak)
- `-20 ≤ score ≤ 20` → `neutral` (netral)
- `score ≥ 21` → `support` (setuju)

Edge: `SocialEdge(source, target, relation_type, trust, influence_weight, interaction_likelihood)`, semua di [0,1].

## 3. Profil skenario (input dari AI)

```text
ScenarioProfile = {
  main_question: string,                 // patokan "setuju"
  announcement: string,                  // teks pengumuman ronde 1
  interests: [{id, label}] (3..5),
  roles: [{
    role_id, label, count,               // total count = 50
    appearance: casual | formal | uniform | worker | student,
    speech_style: informal | formal,
    impact: [-1,1],                      // + diuntungkan, - dirugikan
    interest_weights: {interest_id: [0,1]}
  }] (3..7),
  arguments: [{
    argument_id, summary,
    direction: -1 | +1,                  // +1 mendukung, -1 menolak
    strength: [0,1],
    interests: [interest_id],
    initial_holders: [role_id],          // peran yang sudah tahu di awal
    release_round: 1..5                  // kapan argumen mulai beredar
  }] (3..8),
  assumptions: [string]
}
```

### Validasi oleh engine

| Aturan | Jika gagal |
|---|---|
| Semua angka dalam batas | Di-clamp ke batas |
| Total `count` = 50 | Diskalakan proporsional, sisa dibulatkan ke peran terbesar |
| Minimal 3 peran, 3 kepentingan, 2 argumen dengan arah berbeda | Tolak profil, minta AI ulang sekali, lalu pesan ramah |
| `appearance` dan `speech_style` dari kosakata tetap | Diganti default (`casual`, `informal`) |
| Referensi `interest_id` / `role_id` valid | Referensi tidak valid dihapus |

Profil yang lolos **dikunci** dan disimpan dengan `profile_version`. Setelah itu AI tidak menentukan angka apa pun.

## 4. Populasi dari profil

Untuk setiap agent di peran `r` (seeded):
- `policy_impact = clamp(r.impact + noise(±0.2), -1, 1)`
- `interests = r.interest_weights + noise(±0.1)`, di-clamp
- `stance_score_awal = clamp(round(policy_impact × 60 + noise(±15)), -100, 100)`
- `confidence`, `persuadability`, `influence_strength` dari distribusi seeded (config)
- `zone_id` acak berbobot (lihat [3D](07-3D-VISUALIZATION.md))
- `known_information` = argumen dengan `release_round = 1` yang `initial_holders`-nya mencakup `r`

## 5. Lifecycle per ronde

```mermaid
flowchart LR
    A[Perceive / release argumen] --> B[Schedule pasangan]
    B --> C[Propose diskusi]
    C --> D{Validate}
    D -- valid --> E[Apply rumus]
    D -- invalid --> F[No-op / fallback]
    E --> G[Persist event + bukti]
    F --> G
    G --> H[Update memori / snapshot]
    H --> I[Interaksi / ronde berikutnya]
```

1. **Perceive:** ronde 1 berisi `ANNOUNCEMENT` ke sebagian agent. Argumen dengan `release_round` = ronde ini diberikan ke `initial_holders`.
2. **Schedule:** pilih pasangan dari edge graf; satu agent hanya di satu percakapan per slot.
3. **Propose:** pembicara memilih argumen yang ia ketahui dan paling relevan dengan kepentingannya.
4. **Validate:** ID valid, pembicara tahu argumennya, batas interaksi belum terlampaui.
5. **Apply:** hitung delta (bagian 6), clamp skor.
6. **Log:** event dengan before/after, koefisien, referensi penyebab.
7. **Memory + snapshot:** memori diperbarui; snapshot di akhir ronde.

## 6. Event P0

| Event | Efek | Bukti wajib |
|---|---|---|
| `ANNOUNCEMENT` | Penerima mengetahui kebijakan | Teks pengumuman + daftar penerima |
| `DISCUSSION` | Pembicara menyampaikan satu argumen ke pendengar; pendengar mengetahui argumen itu | actor, target, argument_id, edge, zona, dialog, faktor pengaruh |
| `STANCE_CHANGE` | Skor pendengar berubah | before/after, delta, `cause_event_ids` = DISCUSSION terkait |
| `LLM_FALLBACK` (meta) | Tidak ada efek sosial | Alasan fallback |

Event P1 (`PERSUASION`, `RUMOR`, `BROADCAST`, `REACTION`) dan `COALITION_EVENT` (Later) belum aktif di engine. Tidak ada visual untuk event yang tidak tercatat.

## 7. Rumus pengaruh

Pembicara `j` menyampaikan argumen `a` ke pendengar `i`:

```text
base         = a.direction × a.strength
relationship = trust[i,j] × influence_strength[j]
receptivity  = persuadability[i] × (1 - confidence[i])
relevance    = rata-rata interests[i][k] untuk k di a.interests
raw_delta    = K × base × relationship × receptivity × relevance
stance_next  = clamp(round(stance_prev + raw_delta), -100, 100)
```

- `K` config (awal `K = 40`, belum divalidasi).
- **Dampak kebijakan** sudah tertanam di sikap awal (bagian 4), tidak dihitung ulang di setiap interaksi.
- Argumen yang sama dari pembicara yang sama ke pendengar yang sama hanya berpengaruh sekali.
- `STANCE_CHANGE` dicatat jika skor integer berubah. Metrik `stance_switch` hanya naik jika label berubah.
- Rumus dijalankan di engine saja, tidak di UI.

### Contoh (ilustrasi)

- Rani (skor awal -42, menolak) mendengar argumen "bisa wajib surat dokter" (+1, kuat 0.6) dari Kevin.
- trust 0.8, influence 0.6, persuadability 0.7, confidence 0.4, relevance 0.9.
- `raw_delta = 40 × 0.6 × 0.48 × 0.42 × 0.9 ≈ +4` → skor -38, label tetap menolak.
- Reason Explorer menampilkan faktor yang benar-benar dipakai. Dialog AI tidak pernah diklaim "menghitung" delta.

## 8. Eksposur dan memori

- Argumen punya ID unik, asal, ronde rilis, dan event asal.
- Agent hanya tahu argumen dari pengumuman, rilis awal perannya, atau diskusi dengan edge valid.
- **Tidak ada telepati:** agent tidak boleh menyebut argumen yang belum ia terima. Prompt dialog AI hanya berisi argumen yang diketahui agent.
- Memori maks 5 referensi (prioritas: dampak + kebaruan). Event asli tidak dihapus.

## 9. Scheduler

- Target 10 sampai 20 interaksi bermakna per ronde.
- Kandidat dari edge graf, diprioritaskan agent yang punya argumen baru.
- Maks satu percakapan aktif per agent per slot.
- Fairness: tidak ada agent yang mendominasi tanpa alasan eksplisit.
- Seed disimpan; urutan stabil sebelum sampling.

## 10. Invarian

1. `len(agents) = 50` dan total `count` peran = 50.
2. Skor di [-100,100]; confidence, trust, dan bobot di [0,1]; impact di [-1,1].
3. `setuju + netral + menolak = 50` di setiap snapshot.
4. Setiap `STANCE_CHANGE` punya parent valid.
5. `sequence_no` monoton dan unik per run.
6. Semua actor/target adalah agent terdaftar.
7. Tidak ada argumen diketahui tanpa jejak eksposur.
8. Replay event + snapshot menghasilkan state akhir identik.
9. Rerun dengan seed + profil sama tanpa AI dialog menghasilkan hasil sama.

## 11. Failure dan fallback

- Profil AI tidak valid → minta ulang sekali → pesan ramah. Tidak ada run dengan profil kosong.
- Dialog AI gagal atau timeout (maks 1 retry) → kalimat cadangan dari template argumen + event `LLM_FALLBACK`.
- Tidak ada interaksi yang layak → tidak ada event; jangan mengarang interaksi.
- Backend crash → run `failed`; log parsial tetap ada.

## 12. Change control

Setiap run menyimpan `ruleset_version`, koefisien, seed, `profile_version`, dan model AI. Perubahan rumus atau ambang menaikkan versi ruleset dan regression test.
