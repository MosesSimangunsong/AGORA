// Contoh 50 persona (fixture). Di MVP, daftar ini dikirim backend saat run dimulai
// (GET /api/v1/simulations/{id}/agents, lihat 09-API-EVENT-CONTRACTS.md).
// Peran ditentukan profil skenario; `appearance` memilih badan dari kosakata tetap
// (casual | formal | uniform | worker | student, lihat vocab.js).
// Komponen 3D tidak menyimpan persona; persona dipasangkan ke badan saat casting.
//
// Susunan: agent_01..05 = persona awal, agent_06..50 = tambahan.
// Tiap zona (center, north, south, east, west) diisi 10 agent.
// stance_score: -100 (menolak) .. +100 (setuju); -20..20 = netral.

const p = (n, display_name, role_label, appearance, zone_id, stance_score) => ({
  agent_id: `agent_${String(n).padStart(2, '0')}`,
  display_name,
  role_label,
  appearance,
  zone_id,
  stance_score,
});

export const DEMO_PERSONAS = [
  // --- Persona awal (5) ---
  p(1, 'Rani', 'Mahasiswa', 'student', 'center', -42),
  p(2, 'Bu Sari', 'Dosen', 'formal', 'west', 5),
  p(3, 'Pak Budi', 'Petugas Keamanan', 'uniform', 'north', -30),
  p(4, 'Dimas', 'Ketua Organisasi', 'casual', 'south', 28),
  p(5, 'Mbak Tini', 'Pedagang', 'worker', 'east', 12),

  // --- Tambahan (45) ---
  p(6, 'Fajar', 'Mahasiswa', 'student', 'center', 55),
  p(7, 'Putri', 'Mahasiswa Baru', 'student', 'north', -8),
  p(8, 'Galih', 'Anggota UKM', 'student', 'south', 34),
  p(9, 'Nadia', 'Asisten Lab', 'student', 'east', 18),
  p(10, 'Yoga', 'Mahasiswa', 'student', 'west', -61),
  p(11, 'Citra', 'Mahasiswa', 'student', 'center', 3),
  p(12, 'Reza', 'Mahasiswa Pascasarjana', 'student', 'north', 22),
  p(13, 'Bayu', 'Anggota UKM', 'student', 'south', -47),
  p(14, 'Salsa', 'Mahasiswa Baru', 'student', 'east', 41),
  p(15, 'Kevin', 'Mahasiswa', 'student', 'west', -15),

  p(16, 'Pak Hendra', 'Dosen', 'formal', 'center', 26),
  p(17, 'Bu Rina', 'Rektor', 'formal', 'north', 48),
  p(18, 'Pak Agus', 'Dekan', 'formal', 'south', -23),
  p(19, 'Bu Wulan', 'Staf Administrasi', 'formal', 'east', 9),
  p(20, 'Pak Teguh', 'Kepala Perpustakaan', 'formal', 'west', 14),
  p(21, 'Bu Dewi', 'Dosen Tamu', 'formal', 'center', -5),
  p(22, 'Pak Anwar', 'Kepala Prodi', 'formal', 'north', 37),
  p(23, 'Bu Lestari', 'Staf Kemahasiswaan', 'formal', 'south', 31),
  p(24, 'Pak Surya', 'Dosen', 'formal', 'east', -38),

  p(25, 'Pak Joko', 'Petugas Keamanan', 'uniform', 'center', -52),
  p(26, 'Pak Darto', 'Petugas Parkir', 'uniform', 'north', -66),
  p(27, 'Mas Eko', 'Sopir Shuttle', 'uniform', 'south', 19),
  p(28, 'Bu Marni', 'Petugas Kebersihan', 'uniform', 'east', -11),
  p(29, 'Pak Slamet', 'Petugas Keamanan', 'uniform', 'west', -44),
  p(30, 'Mas Rudi', 'Petugas Parkir', 'uniform', 'center', -27),
  p(31, 'Bu Yati', 'Petugas Kebersihan', 'uniform', 'north', 6),
  p(32, 'Pak Ujang', 'Sopir Shuttle', 'uniform', 'west', 43),

  p(33, 'Alya', 'Ketua BEM', 'casual', 'center', 62),
  p(34, 'Kak Rendra', 'Alumni', 'casual', 'north', 16),
  p(35, 'Mira', 'Fotografer Kampus', 'casual', 'south', 8),
  p(36, 'Arif', 'Barista Kafe Kampus', 'casual', 'east', 25),
  p(37, 'Tasya', 'Content Creator', 'casual', 'west', 51),
  p(38, 'Kak Doni', 'Alumni', 'casual', 'center', -34),
  p(39, 'Intan', 'Ketua Komunitas', 'casual', 'south', -18),
  p(40, 'Hasan', 'Pengemudi Ojek Online', 'casual', 'east', -58),

  p(41, 'Bu Nur', 'Penjual Kantin', 'worker', 'center', 2),
  p(42, 'Pak Karyo', 'Tukang Kebun', 'worker', 'north', -20),
  p(43, 'Mas Anto', 'Teknisi Gedung', 'worker', 'south', 29),
  p(44, 'Mbak Wati', 'Pedagang', 'worker', 'west', -7),
  p(45, 'Pak Gito', 'Tukang Fotokopi', 'worker', 'east', 35),
  p(46, 'Bu Ani', 'Penjual Kantin', 'worker', 'west', 47),
  p(47, 'Mas Joni', 'Teknisi Lab', 'worker', 'north', 13),
  p(48, 'Bu Ratmi', 'Pedagang', 'worker', 'south', -40),
  p(49, 'Pak Tono', 'Tukang Parkir Motor', 'worker', 'east', -72),
  p(50, 'Mbak Lia', 'Pelayan Kantin', 'worker', 'west', 21),
];
