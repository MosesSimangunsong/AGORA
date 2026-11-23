import * as THREE from 'three';

// Sutradara: menerjemahkan event dari backend menjadi perintah ke komponen.
// Event diantrekan dan dimainkan berurutan sesuai sequence_no.
// Di prototipe ini belum ada event yang dikirim; sutradara bisa dicoba dari console
// (lihat README.md).

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function dialogueDuration(text) {
  return Math.min(6000, Math.max(2000, 1500 + text.length * 45));
}

export class Director {
  constructor({ registry, map }) {
    this.registry = registry;
    this.map = map;
    this.queue = [];
    this.lastSequence = 0;
    this.running = false;

    // Satu penerjemah per jenis event. Jenis lain menyusul sesuai prioritas.
    this.handlers = {
      ANNOUNCEMENT: (event) => this._announcement(event),
      DISCUSSION: (event) => this._discussion(event),
      STANCE_CHANGE: (event) => this._stanceChange(event),
    };
  }

  enqueue(event) {
    if (!Number.isInteger(event.sequence_no) || event.sequence_no <= this.lastSequence) {
      console.info(`Event dilewati (duplikat atau urutan tidak valid): ${event.sequence_no}`);
      return;
    }
    this.lastSequence = event.sequence_no;
    this.queue.push(event);
    this.queue.sort((a, b) => a.sequence_no - b.sequence_no);
    this._pump();
  }

  get backlog() {
    return this.queue.length;
  }

  async _pump() {
    if (this.running) return;
    this.running = true;
    while (this.queue.length > 0) {
      const event = this.queue.shift();
      const handler = this.handlers[event.type];
      try {
        if (handler) await handler(event);
        else console.info(`Jenis event belum punya visual: ${event.type}`);
      } catch (error) {
        console.error('Gagal memainkan event', event, error);
      }
    }
    this.running = false;
  }

  _characters(ids = []) {
    return ids.map((id) => this.registry.get(id)).filter(Boolean);
  }

  async _announcement(event) {
    this.map.highlightZone(event.zone_id ?? 'center', 2500);
    for (const character of this._characters(event.target_ids)) character.react('notice');
    await sleep(1500);
  }

  async _discussion(event) {
    const [speaker] = this._characters(event.actor_ids);
    const [listener] = this._characters(event.target_ids);
    if (!speaker || !listener) return;

    speaker.scripted = true;
    listener.scripted = true;
    try {
      const meetingPoint = this.map.getZonePoint(event.zone_id ?? 'center');
      const offset = new THREE.Vector3(0.7, 0, 0);
      await Promise.all([
        speaker.walkTo(meetingPoint.clone().sub(offset)),
        listener.walkTo(meetingPoint.clone().add(offset)),
      ]);
      speaker.faceTo(listener.position);
      listener.faceTo(speaker.position);

      const text = event.payload?.dialogue ?? '';
      const duration = dialogueDuration(text);
      listener.listen(duration);
      await speaker.say(text, duration);
    } finally {
      speaker.scripted = false;
      listener.scripted = false;
    }
  }

  async _stanceChange(event) {
    for (const [agentId, patch] of Object.entries(event.state_patch ?? {})) {
      const character = this.registry.get(agentId);
      if (!character || !patch.label_after) continue;
      character.react('think');
      character.setStance(patch.label_after);
    }
    await sleep(800);
  }
}
