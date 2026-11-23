import { Character } from './Character.js';

// Casting: memasangkan persona (data dari backend) ke badan karakter 3D.
// Sutradara mencari karakter lewat agent_id, bukan lewat objek 3D.

export class AgentRegistry {
  constructor(scene, map) {
    this.scene = scene;
    this.map = map;
    this.byId = new Map();
    this.list = [];
  }

  cast(personas) {
    for (const persona of personas) {
      if (this.byId.has(persona.agent_id)) {
        console.warn(`agent_id ganda diabaikan: ${persona.agent_id}`);
        continue;
      }
      const character = new Character(persona);
      character.root.position.copy(this.map.getZonePoint(persona.zone_id));
      this.scene.add(character.root);
      this.byId.set(persona.agent_id, character);
      this.list.push(character);
    }
    return this.list;
  }

  get(agentId) {
    return this.byId.get(agentId);
  }

  update(dt) {
    for (const character of this.list) {
      character.update(dt, this.list);
      this.map.clamp(character.root.position);
    }
  }
}
