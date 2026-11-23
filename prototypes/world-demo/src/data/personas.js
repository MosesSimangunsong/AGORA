// Contoh 5 persona (fixture). Di MVP, daftar ini dikirim backend saat run dimulai
// (GET /api/v1/simulations/{id}/agents, lihat 09-API-EVENT-CONTRACTS.md).
// Peran ditentukan profil skenario; `appearance` memilih badan dari kosakata tetap.
// Komponen 3D tidak menyimpan persona; persona dipasangkan ke badan saat casting.

export const DEMO_PERSONAS = [
  { agent_id: 'agent_01', display_name: 'Rani', role_label: 'Mahasiswa', appearance: 'student', zone_id: 'center', stance_score: -42 },
  { agent_id: 'agent_02', display_name: 'Bu Sari', role_label: 'Dosen', appearance: 'formal', zone_id: 'west', stance_score: 5 },
  { agent_id: 'agent_03', display_name: 'Pak Budi', role_label: 'Petugas Keamanan', appearance: 'uniform', zone_id: 'north', stance_score: -30 },
  { agent_id: 'agent_04', display_name: 'Dimas', role_label: 'Ketua Organisasi', appearance: 'casual', zone_id: 'south', stance_score: 28 },
  { agent_id: 'agent_05', display_name: 'Mbak Tini', role_label: 'Pedagang', appearance: 'worker', zone_id: 'east', stance_score: 12 },
];
