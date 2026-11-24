import { ZONE_IDS } from '../vocab.js';
import { pick, randRange } from '../utils/random.js';

// Gerak santai (dekoratif) supaya dunia tetap hidup saat tidak ada event.
// Aturan: ambient hanya jalan dan diam. Tidak pernah memunculkan gelembung
// atau mengubah sikap, karena itu wajib berasal dari event backend.

export class AmbientWander {
  constructor(map, rng = Math.random) {
    this.map = map;
    this.rng = rng;
    this.state = new Map();
  }

  attach(character) {
    this.state.set(character.id, { idleFor: randRange(this.rng, 0.3, 2.5), walking: false });
  }

  update(dt, characters) {
    for (const character of characters) {
      // Karakter yang sedang dipakai sutradara tidak diganggu.
      if (character.scripted) continue;
      const state = this.state.get(character.id);
      if (!state || state.walking) continue;

      state.idleFor -= dt;
      if (state.idleFor > 0) continue;

      state.walking = true;
      character.walkTo(this._pickDestination(character)).then(() => {
        state.walking = false;
        state.idleFor = randRange(this.rng, 1, 4.5);
      });
    }
  }

  // Tujuan menyebar di seluruh map. Titik yang terhalang bangunan/pohon dicoret
  // dan dicari ulang, supaya agent tidak berjalan menabrak dinding.
  _pickDestination(character) {
    const from = character.position;
    for (let attempt = 0; attempt < 12; attempt++) {
      const roll = this.rng();
      let point;
      if (roll < 0.2) point = this.map.randomPointNear(from, 10, this.rng);
      else if (roll < 0.3) point = this.map.getZonePoint(pick(this.rng, ZONE_IDS), this.rng);
      else point = this.map.randomPoint(this.rng);
      if (!this.map.isBlocked(point.x, point.z) && this.map.segmentClear(from, point)) return point;
    }
    return this.map.getZonePoint(pick(this.rng, ZONE_IDS), this.rng);
  }
}
