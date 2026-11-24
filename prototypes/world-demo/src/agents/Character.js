import * as THREE from 'three';
import { CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';
import { STANCE, stanceFromScore, toCssColor } from '../vocab.js';
import { hashString, mulberry32, pick, randRange } from '../utils/random.js';

// Komponen karakter: "badan" low-poly yang dipakai ulang untuk setiap persona.
// Badan tidak menyimpan logika sosial; ia hanya menjalankan perintah:
//   walkTo(point)       jalan ke titik, mengembalikan Promise (true jika sampai)
//   stop()              berhenti
//   faceTo(position)    menghadap posisi tertentu
//   say(text, ms)       gelembung kalimat (teks aman, bukan HTML)
//   listen(ms)          pose mendengarkan
//   react(type, ms)     animasi singkat
//   setStance(label)    mengganti cincin sikap: support | neutral | oppose

const HIP_Y = 0.85;
const PERSONAL_SPACE = 1.0;

const SKIN = [0xf1c27d, 0xe0ac69, 0xc68642, 0x8d5524, 0xffdbac];
const HAIR = [0x1f1a17, 0x3b2a20, 0x5a3825, 0x111111, 0x6b4f3a];
const PANTS = [0x2f3b52, 0x3d3d3d, 0x4a5a3a, 0x2b2b38];

// Tampilan berdasarkan kosakata `appearance` (lihat vocab.js).
// Variasi dalam satu tampilan ditentukan dari agent_id supaya konsisten.
const APPEARANCE_STYLE = {
  student: { shirts: [0x4f9dde, 0xf2b84b, 0x7cc47f, 0xe2766b, 0xa58fd6], accessory: 'backpack' },
  formal: { shirts: [0x34495e, 0x5d4037, 0x37474f], accessory: 'tie' },
  uniform: { shirts: [0x2e7d6b], accessory: 'cap' },
  casual: { shirts: [0xc0392b, 0x8e44ad, 0x2980b9, 0x27ae60], accessory: 'armband' },
  worker: { shirts: [0xf39c12, 0x16a085], accessory: 'apron' },
};

// Geometri dipakai bersama oleh semua karakter (hemat memori untuk 50 agent).
const GEO = {
  leg: new THREE.BoxGeometry(0.22, 0.8, 0.24).translate(0, -0.4, 0),
  shoe: new THREE.BoxGeometry(0.24, 0.1, 0.32),
  torso: new THREE.BoxGeometry(0.62, 0.72, 0.34),
  arm: new THREE.BoxGeometry(0.16, 0.66, 0.18).translate(0, -0.33, 0),
  hand: new THREE.BoxGeometry(0.15, 0.12, 0.16),
  head: new THREE.BoxGeometry(0.42, 0.42, 0.42),
  hairTop: new THREE.BoxGeometry(0.46, 0.12, 0.46),
  hairBack: new THREE.BoxGeometry(0.46, 0.3, 0.1),
  eye: new THREE.BoxGeometry(0.06, 0.06, 0.02),
  backpack: new THREE.BoxGeometry(0.44, 0.5, 0.18),
  cap: new THREE.BoxGeometry(0.46, 0.1, 0.46),
  visor: new THREE.BoxGeometry(0.4, 0.04, 0.18),
  apron: new THREE.BoxGeometry(0.5, 0.75, 0.04),
  armband: new THREE.BoxGeometry(0.18, 0.1, 0.2),
  tie: new THREE.BoxGeometry(0.08, 0.4, 0.02),
  ring: new THREE.RingGeometry(0.42, 0.56, 32).rotateX(-Math.PI / 2),
};

const materialCache = new Map();
function flatMaterial(color) {
  if (!materialCache.has(color)) {
    materialCache.set(color, new THREE.MeshStandardMaterial({ color, flatShading: true, roughness: 0.85 }));
  }
  return materialCache.get(color);
}

const tmpTo = new THREE.Vector3();
const tmpDesired = new THREE.Vector3();
const tmpSeparation = new THREE.Vector3();
const tmpDiff = new THREE.Vector3();

function damp(rate, dt) {
  return 1 - Math.exp(-rate * dt);
}

function wrapAngle(angle) {
  let a = angle;
  while (a > Math.PI) a -= Math.PI * 2;
  while (a < -Math.PI) a += Math.PI * 2;
  return a;
}

export class Character {
  constructor(persona) {
    this.id = persona.agent_id;
    this.persona = persona;
    // true saat sutradara sedang memakai karakter ini; gerak ambient berhenti.
    this.scripted = false;

    const rng = mulberry32(hashString(this.id));
    this.root = new THREE.Group();
    this.root.name = `agent:${this.id}`;
    this.root.userData.agentId = this.id;
    this.body = new THREE.Group();
    this.root.add(this.body);

    this._buildBody(rng, persona.appearance);
    this._buildRing();
    this._buildLabels(persona);

    this.speed = randRange(rng, 1.3, 1.8);
    this.velocity = new THREE.Vector3();
    this.target = null;
    this._resolveArrival = null;
    this._stuckTime = 0;
    this._lastPos = new THREE.Vector3();

    this.yaw = rng() * Math.PI * 2;
    this.root.rotation.y = this.yaw;
    this._faceYaw = null;

    this._phase = rng() * Math.PI * 2;
    this._amplitude = 0;
    this._breathOffset = rng() * 10;
    this._clock = 0;
    this._listenLeft = 0;
    this._reactLeft = 0;
    this._reactDuration = 0;
    this._sayTimer = null;
    this._resolveSay = null;

    this.setStance(persona.stance_label ?? stanceFromScore(persona.stance_score ?? 0));
  }

  get position() {
    return this.root.position;
  }

  _buildBody(rng, appearance) {
    const style = APPEARANCE_STYLE[appearance] ?? APPEARANCE_STYLE.casual;
    const skin = flatMaterial(pick(rng, SKIN));
    const hair = flatMaterial(pick(rng, HAIR));
    const shirt = flatMaterial(pick(rng, style.shirts));
    const pants = flatMaterial(pick(rng, PANTS));
    const shoes = flatMaterial(0x2a2a2a);

    const part = (geometry, material, x, y, z, parent = this.body, shadow = true) => {
      const mesh = new THREE.Mesh(geometry, material);
      mesh.position.set(x, y, z);
      mesh.castShadow = shadow;
      parent.add(mesh);
      return mesh;
    };

    // Kaki dengan titik putar di pinggul.
    this.legLeft = new THREE.Group();
    this.legLeft.position.set(-0.16, HIP_Y, 0);
    this.legRight = new THREE.Group();
    this.legRight.position.set(0.16, HIP_Y, 0);
    this.body.add(this.legLeft, this.legRight);
    for (const leg of [this.legLeft, this.legRight]) {
      part(GEO.leg, pants, 0, 0, 0, leg);
      part(GEO.shoe, shoes, 0, -0.78, 0.04, leg);
    }

    part(GEO.torso, shirt, 0, HIP_Y + 0.36, 0);

    // Lengan dengan titik putar di bahu.
    this.armLeft = new THREE.Group();
    this.armLeft.position.set(-0.4, HIP_Y + 0.68, 0);
    this.armRight = new THREE.Group();
    this.armRight.position.set(0.4, HIP_Y + 0.68, 0);
    this.body.add(this.armLeft, this.armRight);
    for (const arm of [this.armLeft, this.armRight]) {
      part(GEO.arm, shirt, 0, 0, 0, arm);
      part(GEO.hand, skin, 0, -0.7, 0, arm);
    }

    // Kepala dengan titik putar di leher.
    this.head = new THREE.Group();
    this.head.position.set(0, HIP_Y + 0.72, 0);
    this.body.add(this.head);
    part(GEO.head, skin, 0, 0.23, 0, this.head);
    part(GEO.hairTop, hair, 0, 0.47, 0, this.head);
    part(GEO.hairBack, hair, 0, 0.3, -0.2, this.head);
    const eyeMaterial = flatMaterial(0x1b1b1b);
    part(GEO.eye, eyeMaterial, -0.09, 0.26, 0.215, this.head, false);
    part(GEO.eye, eyeMaterial, 0.09, 0.26, 0.215, this.head, false);

    switch (style.accessory) {
      case 'backpack':
        part(GEO.backpack, flatMaterial(pick(rng, [0x2c3e50, 0x7f8c8d, 0x8e5a2b])), 0, HIP_Y + 0.38, -0.27);
        break;
      case 'tie':
        part(GEO.tie, flatMaterial(0x8e2b2b), 0, HIP_Y + 0.42, 0.175, this.body, false);
        break;
      case 'cap':
        part(GEO.cap, flatMaterial(0x1f5f52), 0, 0.5, 0, this.head);
        part(GEO.visor, flatMaterial(0x1f5f52), 0, 0.46, 0.3, this.head);
        break;
      case 'armband':
        part(GEO.armband, flatMaterial(0xf2c94c), 0, -0.2, 0, this.armLeft, false);
        break;
      case 'apron':
        part(GEO.apron, flatMaterial(0xf4f4f0), 0, HIP_Y + 0.2, 0.19);
        break;
      default:
        break;
    }
  }

  _buildRing() {
    const material = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.9, depthWrite: false });
    this.ring = new THREE.Mesh(GEO.ring, material);
    this.ring.position.y = 0.08;
    this.root.add(this.ring);
  }

  _buildLabels(persona) {
    const tag = document.createElement('div');
    tag.className = 'name-tag';
    this._stanceIcon = document.createElement('span');
    this._stanceIcon.className = 'stance-icon';
    const name = document.createElement('span');
    name.textContent = persona.display_name;
    const role = document.createElement('span');
    role.className = 'role';
    role.textContent = persona.role_label ?? '';
    tag.append(this._stanceIcon, name, role);
    this.nameTag = new CSS2DObject(tag);
    this.nameTag.position.set(0, 2.3, 0);
    this.nameTag.center.set(0.5, 1);
    this.root.add(this.nameTag);

    // Wrapper terpisah karena CSS2DRenderer menimpa transform elemen luar.
    const anchor = document.createElement('div');
    anchor.className = 'bubble-anchor';
    this._bubble = document.createElement('div');
    this._bubble.className = 'bubble';
    anchor.append(this._bubble);
    this.bubbleTag = new CSS2DObject(anchor);
    this.bubbleTag.position.set(0, 2.75, 0);
    this.bubbleTag.center.set(0.5, 1);
    this.root.add(this.bubbleTag);
  }

  walkTo(point) {
    this._settleArrival(false);
    this.target = new THREE.Vector3(point.x, 0, point.z);
    this._faceYaw = null;
    this._stuckTime = 0;
    return new Promise((resolve) => {
      this._resolveArrival = resolve;
    });
  }

  stop() {
    this.target = null;
    this._settleArrival(false);
  }

  faceTo(position) {
    this._faceYaw = Math.atan2(position.x - this.root.position.x, position.z - this.root.position.z);
  }

  say(text, durationMs = 3000) {
    if (this._sayTimer) clearTimeout(this._sayTimer);
    this._finishSay();
    // Tidak ada teks berarti tidak ada gelembung. Browser tidak boleh mengarang dialog.
    if (!text) return Promise.resolve();
    this._bubble.textContent = text;
    this._bubble.classList.add('visible');
    return new Promise((resolve) => {
      this._resolveSay = resolve;
      this._sayTimer = setTimeout(() => this._finishSay(), durationMs);
    });
  }

  listen(durationMs = 3000) {
    this._listenLeft = durationMs / 1000;
  }

  react(type = 'notice', durationMs = 700) {
    this._reactType = type;
    this._reactLeft = durationMs / 1000;
    this._reactDuration = this._reactLeft;
  }

  setStance(label) {
    const stance = STANCE[label] ?? STANCE.neutral;
    this.stance = STANCE[label] ? label : 'neutral';
    this.ring.material.color.setHex(stance.color);
    this._stanceIcon.textContent = stance.icon;
    this._stanceIcon.style.background = toCssColor(stance.color);
    this._stanceIcon.title = stance.label;
  }

  _finishSay() {
    this._sayTimer = null;
    this._bubble.classList.remove('visible');
    const resolve = this._resolveSay;
    this._resolveSay = null;
    if (resolve) resolve();
  }

  _settleArrival(arrived) {
    const resolve = this._resolveArrival;
    this._resolveArrival = null;
    if (resolve) resolve(arrived);
  }

  update(dt, others) {
    const position = this.root.position;
    // Perpindahan nyata sejak frame lalu (sudah termasuk dorongan keluar dari dinding).
    const moved = dt > 0 ? position.distanceTo(this._lastPos) / dt : Infinity;
    this._lastPos.copy(position);
    tmpDesired.set(0, 0, 0);

    if (this.target) {
      tmpTo.subVectors(this.target, position);
      tmpTo.y = 0;
      const distance = tmpTo.length();
      if (distance < 0.15) {
        this.target = null;
        this._settleArrival(true);
      } else {
        const slowDown = Math.max(Math.min(1, distance / 0.8), 0.35);
        tmpDesired.copy(tmpTo).multiplyScalar((this.speed * slowDown) / distance);
      }
    }

    // Anti tumpuk sederhana: saling menjauh jika terlalu dekat.
    tmpSeparation.set(0, 0, 0);
    for (const other of others) {
      if (other === this) continue;
      tmpDiff.subVectors(position, other.root.position);
      tmpDiff.y = 0;
      const distance = tmpDiff.length();
      if (distance > 0.0001 && distance < PERSONAL_SPACE) {
        tmpSeparation.addScaledVector(tmpDiff, ((PERSONAL_SPACE - distance) / distance) * 2.2);
      }
    }
    if (!this.target) tmpSeparation.multiplyScalar(0.6);
    tmpDesired.add(tmpSeparation);

    this.velocity.lerp(tmpDesired, damp(6, dt));
    position.addScaledVector(this.velocity, dt);
    const speed = this.velocity.length();
    const moving = speed > 0.2;

    // Jika terhalang terlalu lama, anggap sudah cukup dekat supaya Promise tidak menggantung.
    if (this.target) {
      this._stuckTime = speed < 0.3 || moved < 0.3 ? this._stuckTime + dt : 0;
      if (this._stuckTime > 1.5) {
        this.target = null;
        this._settleArrival(true);
      }
    }

    let wantedYaw = null;
    if (moving && this.target) wantedYaw = Math.atan2(this.velocity.x, this.velocity.z);
    else if (this._faceYaw !== null) wantedYaw = this._faceYaw;
    if (wantedYaw !== null) {
      this.yaw += wrapAngle(wantedYaw - this.yaw) * damp(8, dt);
      this.root.rotation.y = this.yaw;
    }

    this._animate(dt, moving, speed);
  }

  _animate(dt, moving, speed) {
    this._clock += dt;
    const targetAmplitude = moving ? Math.min(1, speed / 1.5) : 0;
    this._amplitude += (targetAmplitude - this._amplitude) * damp(8, dt);
    if (this._amplitude > 0.01) this._phase += dt * (4 + speed * 2.6);

    const swing = Math.sin(this._phase) * 0.7 * this._amplitude;
    this.legLeft.rotation.x = swing;
    this.legRight.rotation.x = -swing;
    this.armLeft.rotation.x = -swing * 0.8;
    this.armRight.rotation.x = swing * 0.8;

    let bob = Math.abs(Math.sin(this._phase)) * 0.07 * this._amplitude;
    bob += Math.sin(this._clock * 2 + this._breathOffset) * 0.01;

    if (this._reactLeft > 0) {
      this._reactLeft -= dt;
      const progress = 1 - Math.max(this._reactLeft, 0) / this._reactDuration;
      bob += Math.sin(progress * Math.PI) * 0.25;
    }
    this.body.position.y = bob;

    if (this._listenLeft > 0) this._listenLeft -= dt;
    const tilt = this._listenLeft > 0 ? 0.15 : 0;
    this.head.rotation.z += (tilt - this.head.rotation.z) * damp(6, dt);
  }
}
