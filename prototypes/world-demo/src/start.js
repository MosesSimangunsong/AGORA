import { DEMO_PERSONAS } from './data/personas.js';
import { STANCE, toCssColor } from './vocab.js';

const query = new URLSearchParams(location.search);
const mode = query.get('live') === '1' ? 'live' : query.get('replay') === '1' ? 'replay' : 'home';
const el = (id) => document.getElementById(id);
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const PARALLEL_LANES = 6;
const FEED_SIZE = 4;
const ROUNDS = 5;
const STANCE_ORDER = ['support', 'neutral', 'oppose'];
// User tidak memilih seed; setiap run memakai masyarakat sintetis baru. Seed tetap
// bisa dipaksa lewat ?seed= untuk demo dan pengujian.
const randomSeed = () => crypto.getRandomValues(new Uint32Array(1))[0] % 1_000_000;

async function openWorld(personas) {
  try {
    const { startWorld } = await import('./main.js');
    return startWorld(personas);
  } catch (error) {
    console.error(error);
    if (mode !== 'home') {
      el('render-status').textContent = '3D tidak tersedia. Simulasi ditampilkan dalam teks.';
      document.querySelector('.hint').hidden = true;
    } else {
      el('no-webgl').hidden = false;
    }
  }
}

function describe(event, names) {
  const target = names.get(event.target_ids[0]);
  if (event.type === 'STANCE_CHANGE') {
    const patch = event.state_patch[event.target_ids[0]];
    return `${target} · ${patch.stance_before} (${STANCE[patch.label_before].label}) → ${patch.stance_after} (${STANCE[patch.label_after].label}). Penyebab: ${event.cause_event_ids.join(', ')}.`;
  }
  return event.payload.text ?? event.payload.dialogue ?? '';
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

// Antrean event bersama untuk live (diisi SSE) dan replay (diisi sekaligus).
function createFeed() {
  let wake = null;
  const feed = {
    events: [],
    done: false,
    result: null,
    push(event) {
      feed.events.push(event);
      wake?.();
    },
    finish(result) {
      feed.done = true;
      feed.result = result;
      wake?.();
    },
    next: () => new Promise((resolve) => { wake = resolve; }),
  };
  return feed;
}

// Header run live datang dari event `run`; event simulasi masuk ke feed satu per satu.
function openLive(profileId, seed, feed) {
  return new Promise((resolve, reject) => {
    const params = new URLSearchParams({ profile: profileId, seed: String(seed) });
    const source = new EventSource(`/api/demo/stream?${params}`);
    let header = null;
    source.addEventListener('run', (message) => {
      if (!header) {
        header = JSON.parse(message.data);
        resolve(header);
      }
    });
    source.addEventListener('sim', (message) => {
      const event = JSON.parse(message.data);
      // Sambung ulang bisa mengirim ulang event; yang sudah ada dilewati.
      if (event.sequence_no > (feed.events.at(-1)?.sequence_no ?? 0)) feed.push(event);
    });
    source.addEventListener('done', (message) => {
      source.close();
      feed.finish(JSON.parse(message.data));
    });
    source.onerror = () => {
      if (!header) {
        source.close();
        reject(new Error('Server live tidak dapat dihubungi.'));
      } else if (!feed.done) {
        el('render-status').textContent = 'Koneksi terputus. Menyambung ulang dari event terakhir…';
      }
    };
  });
}

async function runSession() {
  document.body.classList.add('replaying');
  el('replay').hidden = false;
  el('scenario').textContent = mode === 'live' ? 'Menyiapkan 50 agen sintetis…' : 'Memuat rekaman simulasi…';
  const feed = createFeed();
  let header;
  if (mode === 'live') {
    let seed = Number.parseInt(query.get('seed') ?? '', 10);
    if (!(seed >= 0)) {
      seed = randomSeed();
      query.set('seed', String(seed));
      history.replaceState(null, '', `?${query}`);
    }
    header = await openLive(query.get('profile') || 'campus-motor', seed, feed);
  } else {
    const response = await fetch('/examples/campus-motor-run.json');
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    header = await response.json();
  }
  const { profile, agents, seed } = header;
  const names = new Map(agents.map((agent) => [agent.agent_id, agent.display_name]));
  const roles = new Map(agents.map((agent) => [agent.agent_id, agent.role_label]));
  el('scenario').textContent = profile.main_question;
  el('run-info').textContent = `${mode === 'live' ? 'Live' : 'Replay'} · Seed ${seed} · ${agents.length} agen · dialog offline`;
  el('again').href = location.search;

  const showReport = ({ report }) => {
    const delta = (label) => {
      const change = report.final_distribution[label] - report.initial_distribution[label];
      return change ? ` (${change > 0 ? '+' : ''}${change})` : '';
    };
    el('distribution').textContent = STANCE_ORDER
      .map((label) => `${report.final_distribution[label]} ${STANCE[label].label.toLowerCase()}${delta(label)}`)
      .join(' · ');
    el('synthetic-warning').textContent = report.synthetic_warning;
    el('report').hidden = false;
  };

  const cast = new Map(agents.map((agent) => [agent.agent_id, { ...agent }]));
  let excerpt = false;
  if (mode === 'replay') {
    const { events, report } = header;
    const turningPoint = events.find((e) => e.event_id === report.turning_points[0]?.event_id);
    const parent = turningPoint && events.find((e) =>
      e.type === 'DISCUSSION' && turningPoint.cause_event_ids.includes(e.event_id));
    excerpt = Boolean(parent) && query.get('focus') === 'turning-point';
    el('turning-point').hidden = !parent;
    const startIndex = excerpt ? events.indexOf(parent) : 0;
    const endIndex = excerpt ? events.indexOf(turningPoint) + 1 : events.length;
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
    for (const event of events.slice(startIndex, endIndex)) feed.push(event);
    feed.finish({ report });
  }

  const counts = { support: 0, neutral: 0, oppose: 0 };
  for (const agent of cast.values()) counts[agent.stance_label] += 1;
  const shiftOpinion = opinionBar(counts);

  const roundStrip = el('rounds');
  roundStrip.style.setProperty('--round-count', ROUNDS);
  const roundCells = Array.from({ length: ROUNDS }, () => roundStrip.appendChild(node('li')));
  const showRound = (round) => {
    el('round-label').textContent = `Ronde ${round}/${ROUNDS}`;
    roundCells.forEach((cell, index) => {
      cell.className = index + 1 < round ? 'done' : index + 1 === round ? 'current' : '';
    });
  };

  let discussionNo = 0;
  const totalDiscussions = () => (feed.done
    ? `/${feed.events.filter((e) => e.type === 'DISCUSSION').length}` : '');
  const feedList = el('feed');
  const feedItems = new Map();
  function displayEvent(event) {
    showRound(event.round);
    if (event.type === 'DISCUSSION') {
      discussionNo += 1;
      el('event-status').textContent = `${discussionNo}${totalDiscussions()}`;
      const item = node('li');
      item.title = event.event_id;
      const who = item.appendChild(node('div', 'who'));
      who.append(names.get(event.actor_ids[0]), node('small', '', roles.get(event.actor_ids[0])), ' → ',
        names.get(event.target_ids[0]), node('small', '', roles.get(event.target_ids[0])));
      item.appendChild(node('q', '', event.payload.dialogue));
      feedList.prepend(item);
      feedItems.set(event.event_id, item);
      while (feedList.children.length > FEED_SIZE) feedList.lastElementChild.remove();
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
      feedList.prepend(item);
    }
  }

  // Pengumuman berdiri sendiri; diskusi satu ronde dikumpulkan bersama perubahan
  // sikap dan event meta yang disebabkannya.
  function buildSteps(batch) {
    const steps = [];
    const chains = new Map();
    for (const event of batch) {
      const chain = chains.get(event.cause_event_ids[0]);
      if (event.type === 'DISCUSSION') {
        const fresh = [event];
        chains.set(event.event_id, fresh);
        const last = steps.at(-1);
        if (last?.discussions) last.chains.push(fresh);
        else steps.push({ discussions: true, chains: [fresh] });
      } else if (chain) {
        chain.push(event);
      } else {
        steps.push({ discussions: false, chains: [[event]] });
      }
    }
    return steps;
  }

  showRound(1);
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

  // Putar per ronde begitu seluruh event ronde itu tiba. Engine menjamin satu
  // percakapan per agen per slot, jadi diskusi satu ronde aman diputar bersamaan.
  const lanes = world ? PARALLEL_LANES : 1;
  let cursor = 0;
  for (let round = 1; round <= ROUNDS; round += 1) {
    while (!feed.done && !feed.events.slice(cursor).some((e) => e.round > round)) await feed.next();
    const batch = [];
    while (cursor < feed.events.length && feed.events[cursor].round === round) batch.push(feed.events[cursor++]);
    for (const step of buildSteps(batch)) {
      let next = 0;
      await Promise.all(Array.from({ length: Math.min(lanes, step.chains.length) }, async (_, lane) => {
        await wait(lane * 700);
        while (next < step.chains.length) await runChain(step.chains[next++]);
      }));
    }
  }
  el('event-status').textContent = 'Selesai';
  el('render-status').textContent = '';
  if (!excerpt) {
    roundCells.forEach((cell) => { cell.className = 'done'; });
    showReport(feed.result);
  }
}

async function showHome() {
  el('home').hidden = false;
  el('scenario').textContent = 'Pilih skenario, lalu tonton 50 agen sintetis berdiskusi secara live.';
  openWorld(DEMO_PERSONAS);
  const select = el('profile-select');
  try {
    const response = await fetch('/api/demo/profiles');
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    for (const profile of await response.json()) {
      const option = select.appendChild(node('option', '', profile.main_question));
      option.value = profile.id;
    }
    select.value = 'campus-motor'; // Skenario utama demo; tetap pilihan pertama jika tidak ada.
    if (!select.value) select.selectedIndex = 0;
  } catch (error) {
    console.error(error);
    el('home-error').hidden = false;
    el('home-error').textContent = 'Daftar skenario tidak tersedia. Jalankan npm run demo dari root repo.';
  }
  el('home').addEventListener('submit', (event) => {
    event.preventDefault();
    // Seed acak tetap ditulis di alamat agar "Putar ulang" mengulang masyarakat yang sama.
    location.search = new URLSearchParams({ live: '1', profile: select.value || 'campus-motor', seed: String(randomSeed()) });
  });
}

if (mode === 'home') {
  showHome();
} else {
  runSession().catch((error) => {
    console.error(error);
    el('event-status').textContent = 'Gagal';
    el('feed').replaceChildren(node('li', '', mode === 'live'
      ? `${error.message} Pastikan server menyala lewat npm run demo.`
      : 'Rekaman tidak dapat diputar. Periksa examples/campus-motor-run.json dan jalankan server dari root repo.'));
  });
}
