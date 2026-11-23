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

  _pickDestination(character) {
    const roll = this.rng();
    if (roll < 0.55) return this.map.randomPointNear(character.position, 6, this.rng);
    if (roll < 0.85) return this.map.getZonePoint(pick(this.rng, ZONE_IDS), this.rng);
    return this.map.randomPoint(this.rng);
  }
}
