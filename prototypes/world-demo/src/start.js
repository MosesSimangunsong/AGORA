import { DEMO_PERSONAS } from './data/personas.js';
import { STANCE, toCssColor } from './vocab.js';

const query = new URLSearchParams(location.search);
const replay = query.get('replay') === '1';
const el = (id) => document.getElementById(id);
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const PARALLEL_LANES = 6;
const FEED_SIZE = 4;
const STANCE_ORDER = ['support', 'neutral', 'oppose'];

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

const node = (tag, className, text) => {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
};

// Bar distribusi sikap yang bergeser setiap kali event STANCE_CHANGE melewati ambang.
function opinionBar(counts) {
  const bar = el('dist-bar');
  const legend = el('dist-legend');
  const segments = {};
  const values = {};
  for (const label of STANCE_ORDER) {
    const color = toCssColor(STANCE[label].color);
    segments[label] = bar.appendChild(node('span'));
    segments[label].style.background = color;
    const item = legend.appendChild(node('li'));
    item.appendChild(node('i')).style.background = color;
    values[label] = item.appendChild(node('b'));
    item.append(` ${STANCE[label].label}`);
  }
  const render = () => {
    for (const label of STANCE_ORDER) {
      segments[label].style.flexGrow = counts[label];
      values[label].textContent = counts[label];
    }
    bar.setAttribute('aria-label',
      STANCE_ORDER.map((label) => `${counts[label]} ${STANCE[label].label.toLowerCase()}`).join(', '));
  };
  render();
  return (from, to) => {
    counts[from] -= 1;
    counts[to] += 1;
    render();
    bar.classList.remove('pulse');
    void bar.offsetWidth; // mulai ulang animasi
    bar.classList.add('pulse');
  };
}

async function playRecording() {
  document.body.classList.add('replaying');
  el('replay').hidden = false;
  el('scenario').textContent = 'Memuat rekaman simulasi…';
  const response = await fetch('/examples/campus-motor-run.json');
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const { profile, agents, events, report, seed } = await response.json();
  const names = new Map(agents.map((agent) => [agent.agent_id, agent.display_name]));
  const roles = new Map(agents.map((agent) => [agent.agent_id, agent.role_label]));
  el('scenario').textContent = profile.main_question;
  const offline = events.some((e) => e.type === 'LLM_FALLBACK');
  el('run-info').textContent = `Seed ${seed} · ${agents.length} agen${offline ? ' · dialog offline' : ''}`;
  const final = report.final_distribution;
  const initial = report.initial_distribution;
  const delta = (label) => {
    const change = final[label] - initial[label];
    return change ? ` (${change > 0 ? '+' : ''}${change})` : '';
  };
  el('distribution').textContent = STANCE_ORDER
    .map((label) => `${final[label]} ${STANCE[label].label.toLowerCase()}${delta(label)}`).join(' · ');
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

  const counts = { support: 0, neutral: 0, oppose: 0 };
  for (const agent of cast.values()) counts[agent.stance_label] += 1;
  const shiftOpinion = opinionBar(counts);

  const lastRound = Math.max(...events.map((e) => e.round));
  const roundStrip = el('rounds');
  roundStrip.style.setProperty('--round-count', lastRound);
  const roundCells = Array.from({ length: lastRound }, () => roundStrip.appendChild(node('li')));
  const showRound = (round) => {
    el('round-label').textContent = `Ronde ${round}/${lastRound}`;
    roundCells.forEach((cell, index) => {
      cell.className = index + 1 < round ? 'done' : index + 1 === round ? 'current' : '';
    });
  };

  const totalDiscussions = events.slice(startIndex, endIndex).filter((e) => e.type === 'DISCUSSION').length;
  let discussionNo = 0;
  const feed = el('feed');
  const feedItems = new Map();
  function displayEvent(event) {
    showRound(event.round);
    if (event.type === 'DISCUSSION') {
      discussionNo += 1;
      el('event-status').textContent = `${discussionNo}/${totalDiscussions}`;
      const item = node('li');
      item.title = event.event_id;
      const who = item.appendChild(node('div', 'who'));
      who.append(names.get(event.actor_ids[0]), node('small', '', roles.get(event.actor_ids[0])), ' → ',
        names.get(event.target_ids[0]), node('small', '', roles.get(event.target_ids[0])));
      item.appendChild(node('q', '', event.payload.dialogue));
      feed.prepend(item);
      feedItems.set(event.event_id, item);
      while (feed.children.length > FEED_SIZE) feed.lastElementChild.remove();
    } else if (event.type === 'STANCE_CHANGE') {
      const patch = event.state_patch[event.target_ids[0]];
      const switched = patch.label_before !== patch.label_after;
      if (switched) shiftOpinion(patch.label_before, patch.label_after);
      const chip = node('span', switched ? 'shift switch' : 'shift',
        `${names.get(event.target_ids[0])} ${patch.stance_before} → ${patch.stance_after}` +
        (switched ? ` · ${STANCE[patch.label_before].label} → ${STANCE[patch.label_after].label}` : ''));
      chip.title = `${event.event_id}, penyebab ${event.cause_event_ids.join(', ')}`;
      feedItems.get(event.cause_event_ids[0])?.appendChild(chip);
    } else if (event.type === 'ANNOUNCEMENT') {
      const item = node('li');
      item.append(node('div', 'who', 'Pengumuman'), node('q', '', event.payload.text));
      feed.prepend(item);
    }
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

  showRound(events[startIndex]?.round ?? 1);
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
  el('event-status').textContent = 'Selesai';
  if (!excerpt) {
    roundCells.forEach((cell) => { cell.className = 'done'; });
    el('report').hidden = false;
  }
}

if (replay) {
  playRecording().catch((error) => {
    console.error(error);
    el('event-status').textContent = 'Gagal';
    el('feed').replaceChildren(node('li', '',
      'Rekaman tidak dapat diputar. Periksa examples/campus-motor-run.json dan jalankan server dari root repo.'));
  });
} else {
  openWorld(DEMO_PERSONAS);
}
