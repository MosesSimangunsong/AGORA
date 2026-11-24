import { DEMO_PERSONAS } from './data/personas.js';
import { STANCE } from './vocab.js';

const query = new URLSearchParams(location.search);
const replay = query.get('replay') === '1';
const el = (id) => document.getElementById(id);
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const PARALLEL_LANES = 6;

async function openWorld(personas) {
  try {
    const { startWorld } = await import('./main.js');
    return startWorld(personas);
  } catch (error) {
    console.error(error);
    if (replay) {
      el('render-status').textContent = '3D tidak tersedia. Rekaman ditampilkan dalam teks.';
      document.querySelector('.hint').hidden = true;
    } else {
      el('no-webgl').hidden = false;
    }
  }
}

function describe(event, names) {
  const actor = names.get(event.actor_ids[0]);
  const target = names.get(event.target_ids[0]);
  if (event.type === 'ANNOUNCEMENT') {
    return `${event.payload.text} (${event.target_ids.length} penerima)`;
  }
  if (event.type === 'DISCUSSION') {
    return `${actor} kepada ${target} · “${event.payload.dialogue}”`;
  }
  if (event.type === 'STANCE_CHANGE') {
    const patch = event.state_patch[event.target_ids[0]];
    return `${target} · ${patch.stance_before} (${STANCE[patch.label_before].label}) → ${patch.stance_after} (${STANCE[patch.label_after].label}). Penyebab: ${event.cause_event_ids.join(', ')}.`;
  }
  return `Dialog cadangan · ${event.payload.reason}`;
}

async function playRecording() {
  document.body.classList.add('replaying');
  el('replay').hidden = false;
  el('scenario').textContent = 'Memuat rekaman simulasi…';
  const response = await fetch('/examples/campus-motor-run.json');
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const { profile, agents, events, report, seed } = await response.json();
  const names = new Map(agents.map((agent) => [agent.agent_id, agent.display_name]));
  el('scenario').textContent = profile.main_question;
  const offline = events.some((e) => e.type === 'LLM_FALLBACK');
  el('run-info').textContent =
    `Replay · Seed ${seed} · ${agents.length} agent${offline ? ' · dialog cadangan (offline)' : ''}`;
  const counts = report.final_distribution;
  el('distribution').textContent = `${counts.support} setuju · ${counts.neutral} netral · ${counts.oppose} menolak`;
  el('synthetic-warning').textContent = report.synthetic_warning;

  const turningPoint = events.find((e) => e.event_id === report.turning_points[0]?.event_id);
  const parent = turningPoint && events.find((e) =>
    e.type === 'DISCUSSION' && turningPoint.cause_event_ids.includes(e.event_id));
  const excerpt = parent && query.get('focus') === 'turning-point';
  el('turning-point').hidden = !parent;
  const startIndex = excerpt ? events.indexOf(parent) : 0;
  const endIndex = excerpt ? events.indexOf(turningPoint) + 1 : events.length;
  const cast = new Map(agents.map((agent) => [agent.agent_id, { ...agent }]));
  if (excerpt) {
    // Casting cuplikan memakai kondisi sebelum percakapan penyebab.
    for (const event of events.slice(0, startIndex)) {
      if (event.type === 'DISCUSSION') {
        for (const id of [...event.actor_ids, ...event.target_ids]) cast.get(id).zone_id = event.zone_id;
      }
      for (const [id, patch] of Object.entries(event.state_patch)) {
        Object.assign(cast.get(id), { stance_score: patch.stance_after, stance_label: patch.label_after });
      }
    }
    // Tata kedua peserta di zona pertemuan saat membuka cuplikan.
    for (const id of [...parent.actor_ids, ...parent.target_ids]) cast.get(id).zone_id = parent.zone_id;
    el('evidence').hidden = false;
    el('evidence').textContent = `Titik balik ronde ${turningPoint.round} · ${describe(turningPoint, names)}`;
  }

  const lastRound = Math.max(...events.map((e) => e.round));
  const totalDiscussions = events.slice(startIndex, endIndex).filter((e) => e.type === 'DISCUSSION').length;
  let discussionNo = 0;
  const byId = new Map(events.map((e) => [e.event_id, e]));
  const line = (e) => `${e.event_id} · ${describe(e, names)}`;
  function displayEvent(event) {
    // Event meta cukup diringkas di run-info agar tidak menimpa bukti sosial.
    if (event.type === 'LLM_FALLBACK') return;
    if (event.type === 'DISCUSSION') discussionNo += 1;
    el('event-status').textContent =
      `Ronde ${event.round}/${lastRound} · Diskusi ${discussionNo}/${totalDiscussions}`;
    const cause = event.type === 'STANCE_CHANGE' && byId.get(event.cause_event_ids[0]);
    // Perubahan skor tetap ditampilkan bersama kutipan percakapan penyebabnya.
    el('event-description').textContent = cause ? `${line(cause)}\n${line(event)}` : line(event);
  }

  // Susun langkah: pengumuman berdiri sendiri, diskusi satu ronde dikumpulkan
  // bersama perubahan sikap dan event meta yang disebabkannya.
  const steps = [];
  const chains = new Map();
  for (const event of events.slice(startIndex, endIndex)) {
    const chain = chains.get(event.cause_event_ids[0]);
    if (event.type === 'DISCUSSION') {
      const fresh = [event];
      chains.set(event.event_id, fresh);
      const last = steps.at(-1);
      if (last?.round === event.round) last.chains.push(fresh);
      else steps.push({ round: event.round, chains: [fresh] });
    } else if (chain) {
      chain.push(event);
    } else {
      steps.push({ round: null, chains: [[event]] });
    }
  }

  // Bukti pertama dapat dibaca sambil renderer dan modul Three.js dimuat.
  if (events[startIndex]) el('event-description').textContent = line(events[startIndex]);
  const world = await openWorld([...cast.values()]);
  const active = new Set();
  const syncTags = () => {
    if (world) for (const character of world.registry.list) character.nameTag.visible = active.has(character.id);
  };
  async function runChain(chain) {
    const head = chain[0];
    const people = head.type === 'ANNOUNCEMENT' ? [] : [...head.actor_ids, ...head.target_ids];
    for (const id of people) active.add(id);
    syncTags();
    for (const event of chain) {
      displayEvent(event);
      if (world) await world.director.play(event);
      else if (event.type !== 'LLM_FALLBACK') await wait(event.type === 'DISCUSSION' ? 2600 : 1100);
    }
    for (const id of people) active.delete(id);
    syncTags();
  }
  // Engine menjamin satu percakapan per agen per slot, jadi diskusi satu ronde
  // aman diputar bersamaan. Batas jalur menjaga gelembung tetap terbaca.
  const lanes = world ? PARALLEL_LANES : 1;
  for (const step of steps) {
    let next = 0;
    await Promise.all(Array.from({ length: Math.min(lanes, step.chains.length) }, async (_, lane) => {
      await wait(lane * 700);
      while (next < step.chains.length) await runChain(step.chains[next++]);
    }));
  }
  el('event-status').textContent = excerpt
    ? `Cuplikan titik balik selesai · ${parent.event_id} → ${turningPoint.event_id}`
    : `Replay selesai · ${totalDiscussions} diskusi`;
  el('report').hidden = false;
  el('report').open = true;
}

if (replay) {
  playRecording().catch((error) => {
    console.error(error);
    el('event-status').textContent = 'Rekaman tidak dapat diputar.';
    el('event-description').textContent = 'Periksa file examples/campus-motor-run.json dan jalankan server dari root repo.';
  });
} else {
  openWorld(DEMO_PERSONAS);
}
