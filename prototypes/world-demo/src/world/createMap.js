import { CampusMap } from './CampusMap.js';
import { MAP_TEMPLATES } from './MapTemplates.js';
import { MAP_IDS } from '../vocab.js';

// Pabrik map: ID dari kosakata (vocab.js MAP_IDS) menjadi objek map.
// ID tidak dikenal jatuh ke map generik, supaya prompt apa pun tetap bisa dijalankan.

export const MAP_LABELS = Object.fromEntries(
  MAP_IDS.map((id) => [id, id === 'generic' ? 'Generik (tanah kosong)' : MAP_TEMPLATES[id].label]),
);

export function createMap(mapId = 'generic') {
  const template = MAP_TEMPLATES[mapId] ?? null;
  return new CampusMap(template);
}
