// Dibuat dari assets/person/roster.json (person1 dan person2 dibuat tangan: Budi laki-laki, Sari perempuan, keduanya pelajar).
// Dipakai untuk memilih model karakter yang cocok dengan jenis kelamin nama dan `appearance` agen dari engine.
export type Gender = 'm' | 'f'
export type Appearance = 'casual' | 'student' | 'formal' | 'worker' | 'uniform'

export interface CharacterInfo {
  number: number // model: /models/person<number>.glb
  gender: Gender
  appearance: Appearance
}

export const CHARACTERS: CharacterInfo[] = [
  { number: 1, gender: 'm', appearance: 'student' },
  { number: 2, gender: 'f', appearance: 'student' },
  { number: 3, gender: 'm', appearance: 'student' },
  { number: 4, gender: 'f', appearance: 'student' },
  { number: 5, gender: 'm', appearance: 'student' },
  { number: 6, gender: 'f', appearance: 'casual' },
  { number: 7, gender: 'm', appearance: 'worker' },
  { number: 8, gender: 'f', appearance: 'student' },
  { number: 9, gender: 'm', appearance: 'casual' },
  { number: 10, gender: 'f', appearance: 'formal' },
  { number: 11, gender: 'm', appearance: 'casual' },
  { number: 12, gender: 'f', appearance: 'casual' },
  { number: 13, gender: 'm', appearance: 'uniform' },
  { number: 14, gender: 'f', appearance: 'student' },
  { number: 15, gender: 'm', appearance: 'casual' },
  { number: 16, gender: 'f', appearance: 'casual' },
  { number: 17, gender: 'm', appearance: 'student' },
  { number: 18, gender: 'f', appearance: 'casual' },
  { number: 19, gender: 'm', appearance: 'casual' },
  { number: 20, gender: 'f', appearance: 'casual' },
  { number: 21, gender: 'm', appearance: 'student' },
  { number: 22, gender: 'f', appearance: 'casual' },
  { number: 23, gender: 'm', appearance: 'student' },
  { number: 24, gender: 'f', appearance: 'worker' },
  { number: 25, gender: 'm', appearance: 'casual' },
  { number: 26, gender: 'f', appearance: 'casual' },
  { number: 27, gender: 'm', appearance: 'casual' },
  { number: 28, gender: 'f', appearance: 'student' },
  { number: 29, gender: 'm', appearance: 'student' },
  { number: 30, gender: 'f', appearance: 'uniform' },
  { number: 31, gender: 'm', appearance: 'formal' },
  { number: 32, gender: 'f', appearance: 'casual' },
  { number: 33, gender: 'm', appearance: 'uniform' },
  { number: 34, gender: 'f', appearance: 'worker' },
  { number: 35, gender: 'm', appearance: 'formal' },
  { number: 36, gender: 'f', appearance: 'student' },
  { number: 37, gender: 'm', appearance: 'casual' },
  { number: 38, gender: 'f', appearance: 'casual' },
  { number: 39, gender: 'm', appearance: 'formal' },
  { number: 40, gender: 'f', appearance: 'casual' },
  { number: 41, gender: 'm', appearance: 'student' },
  { number: 42, gender: 'f', appearance: 'casual' },
  { number: 43, gender: 'm', appearance: 'uniform' },
  { number: 44, gender: 'f', appearance: 'worker' },
  { number: 45, gender: 'm', appearance: 'uniform' },
  { number: 46, gender: 'f', appearance: 'student' },
  { number: 47, gender: 'm', appearance: 'casual' },
  { number: 48, gender: 'f', appearance: 'casual' },
  { number: 49, gender: 'm', appearance: 'uniform' },
  { number: 50, gender: 'f', appearance: 'casual' },
]
