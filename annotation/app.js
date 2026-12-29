'use strict';
(function () {
  const app = document.getElementById('app');
  const q = new URLSearchParams(location.search);
  const key = (q.get('k') || '').toLowerCase();
  const test = q.get('test') === '1';
  const UNLOCK = 3;           // seconds of a recording to hear before answering
  let T = window.TEXT.en, S = null, screen = '', view = null;

  // ---------- state, kept in this browser so a listener can stop and come back
  const STORE = 'listening1:' + key + (test ? ':test' : '');
  let st = {session: 's' + Math.random().toString(36).slice(2, 10), seq: 0, pos: 0, answers: {}, out: [], log: [], stage: 'welcome'};
  try { const old = JSON.parse(localStorage.getItem(STORE)); if (old && old.session) st = Object.assign(st, old); } catch (e) {}
  const keep = () => { try { localStorage.setItem(STORE, JSON.stringify(st)); } catch (e) {} };

  // ---------- sending: every item stays in st.out until the sheet confirms it
  let sending = false, failures = 0, timer = 0;
  function record(kind, data) {
    const item = Object.assign({kind, session: st.session, seq: ++st.seq, client_time: new Date().toISOString()}, data);
    st.out.push(item); st.log.push(item); keep(); send();
  }
  async function send() {
    if (sending || !st.out.length) { showSave(); return; }
    sending = true; clearTimeout(timer); showSave();
    const batch = st.out.slice(0, 100);
    try {
      const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 30000);
      const body = JSON.stringify({key: S.send_key || key, test, items: batch});
      // text/plain keeps this a simple request, which is what a Google web app accepts
      const r = await fetch(window.STUDY.endpoint, {method: 'POST', body, signal: ctl.signal, keepalive: body.length < 60000});
      const ok = (await r.json()).ok; clearTimeout(t);
      if (!ok) throw new Error('not saved');
      const done = new Set(batch.map(i => i.seq));
      st.out = st.out.filter(i => !done.has(i.seq)); failures = 0; keep();
    } catch (e) { failures++; }
    sending = false; showSave();
    if (st.out.length) timer = setTimeout(send, failures ? Math.min(60000, 2000 * 2 ** failures) : 0);
  }
  window.addEventListener('online', () => { failures = 0; send(); });
  function showSave() {
    const el = document.getElementById('save');
    if (el) el.textContent = failures > 1 ? T.offline : st.out.length ? T.saving : Object.keys(st.answers).length ? T.saved : '';
    if (screen === 'done') drawDone();
  }

  // ---------- small helpers
  function h(tag, attrs, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
      else if (v === true) n.setAttribute(k, '');
      else if (v !== false && v != null) n.setAttribute(k, v);
    }
    n.append(...kids.flat(3).filter(x => x != null && x !== false));
    return n;
  }
  const fill = (s, o) => s.replace(/\{(\w)\}/g, (_, k) => o[k]);
  function show(name, cls, ...kids) {
    screen = name; app.className = 'page ' + (cls || ''); app.replaceChildren(...kids.flat(3).filter(x => x != null && x !== false));
    window.scrollTo(0, 0); app.tabIndex = -1; app.focus({preventScroll: true});
  }
  const byId = id => S.instruments.find(i => i.id === id);
  const defs = () => (S.groups || [{items: S.instruments.map(i => i.id)}]).map(g => [g.name && h('h3', {}, g.name),
    h('dl', {class: 'defs'}, g.items.map(byId).map(i => [h('dt', {}, i.name), h('dd', {}, i.desc)]))]);

  // ---------- audio: one player for the whole visit, so phones allow it to start by itself
  const audio = new Audio(); audio.preload = 'auto';
  const ready = {}, loading = {};
  function preload(i) {
    const c = S.clips[i]; if (!c || ready[i] || loading[i]) return;
    loading[i] = fetch('a/' + c.c + '.mp3').then(r => { if (!r.ok) throw new Error(r.status); return r.blob(); })
      .then(b => { ready[i] = URL.createObjectURL(b); }).catch(() => {}).then(() => { delete loading[i]; });
  }

  // ---------- screens
  function welcome() {
    const n = S.clips.length, m = S.minutes || Math.max(5, Math.round(n * 15 / 60 / 5) * 5);
    const bell = new Audio('sound_check.mp3');
    show('welcome', '', h('h1', {}, T.title), h('p', {}, fill(T.intro, {n, m})),
      h('p', {class: 'row'}, h('span', {}, T.sound), h('button', {class: 'plain', onclick: () => { bell.currentTime = 0; bell.play().catch(() => {}); }}, T.testSound)),
      h('h2', {}, T.before), h('ul', {}, T.consent.map(x => h('li', {}, x))), h('p', {}, T.resumeNote),
      h('button', {class: 'main', onclick: () => { record('consent', {lang: S.lang}); st.stage = 'guide'; keep(); guide(); }}, T.agree));
  }
  function guide(returning) {
    show('guide', '', h('h1', {}, returning ? T.yours : T.how),
      !returning && [h('ol', {}, T.steps.map(x => h('li', {}, x))), h('p', {}, T.trust), h('h2', {}, T.yours)], defs(),
      h('button', {class: 'main', onclick: () => { if (!returning) { st.stage = 'listen'; keep(); } listen(); }}, returning ? T.close : T.start));
  }

  function listen() {
    if (st.pos >= S.clips.length) { st.stage = 'form'; keep(); audio.pause(); return form(); }
    const i = st.pos, c = S.clips[i], old = st.answers[c.c];
    const v = view = {i, c, heard: old ? UNLOCK : 0, plays: 0, open: !!old, t0: 0, last: 0, also: !!(old && old.also)};
    const W = 720, w = W / c.p.length, NS = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('viewBox', '0 0 ' + W + ' 100'); svg.setAttribute('preserveAspectRatio', 'none'); svg.setAttribute('aria-hidden', 'true');
    v.bars = c.p.map((p, k) => {
      const r = document.createElementNS(NS, 'rect'), y = Math.max(3, p * 0.94);
      r.setAttribute('x', k * w + w * 0.2); r.setAttribute('width', w * 0.6); r.setAttribute('y', 50 - y / 2); r.setAttribute('height', y);
      svg.append(r); return r;
    });
    const keyOf = n => (S.keys ? S.keys[n - 1].toUpperCase() : String(n)), N = S.instruments.length;
    const btn = (id, name, n, minor) => h('button', {class: 'choice' + (minor ? ' minor' : '') + (old && old.answer === id ? ' was' : ''),
      'aria-disabled': 'true', 'data-id': id, onclick: () => choose(id)}, h('kbd', {'aria-hidden': 'true'}, keyOf(n)), name);
    v.ask = h('p', {class: 'ask', role: 'status'}, T.wait);
    v.replay = h('button', {class: 'replay', onclick: toggle}, T.play);
    v.sw = h('input', {type: 'checkbox', role: 'switch', checked: v.also, onchange: e => { v.also = e.target.checked; }});
    show('listen', 'listen',
      h('div', {class: 'top'}, h('strong', {}, fill(T.of, {i: i + 1, n: S.clips.length})), h('span', {id: 'save'})),
      h('div', {class: 'bar'}, h('i', {style: 'width:' + (100 * i / S.clips.length) + '%'})),
      h('button', {class: 'wave', 'aria-label': T.replay, onclick: restart}, svg),
      h('div', {class: 'controls'}, v.replay), v.ask,
      h('label', {class: 'switch'}, v.sw, h('span', {}, T.also)),
      S.groups && h('div', {class: 'groups'}, S.groups.map(g => [h('h2', {}, g.name), g.items.map(id => btn(id, byId(id).name, S.instruments.indexOf(byId(id)) + 1))])),
      h('div', {class: 'choices'}, !S.groups && S.instruments.map((x, k) => btn(x.id, x.name, k + 1)), btn('something_else', T.else, N + 1, true), btn('cant_tell', T.cant, N + 2, true)),
      h('div', {class: 'under'}, h('button', {class: 'plain', disabled: i === 0, onclick: back}, T.back),
        h('button', {class: 'plain', onclick: () => { audio.pause(); guide(true); }}, T.help)));
    if (v.open) unlock();
    showSave(); begin(v);
  }
  async function begin(v) {
    audio.pause();
    // play() runs inside the tap or key press, with no waiting before it: phones block sound otherwise
    audio.src = ready[v.i] || 'a/' + v.c.c + '.mp3';
    try {
      await audio.play();
      preload(v.i + 1); preload(v.i + 2);
    } catch (e) {
      if (view !== v || screen !== 'listen' || e.name === 'AbortError') return;
      if (e.name === 'NotAllowedError') { v.ask.textContent = T.tapPlay; return; }
      v.ask.replaceChildren(h('span', {class: 'bad'}, T.loadError + ' '), h('button', {class: 'plain', onclick: () => { v.ask.textContent = T.wait; begin(v); }}, T.retry));
    }
  }
  function toggle() { if (audio.paused) { if (audio.ended) audio.currentTime = 0; audio.play().catch(() => {}); } else audio.pause(); }
  function restart() { if (!audio.src) return; audio.currentTime = 0; audio.play().catch(() => {}); }
  function unlock() {
    const v = view; v.open = true; v.ask.textContent = T.ready;
    app.querySelectorAll('.choice').forEach(b => b.setAttribute('aria-disabled', 'false'));
  }
  audio.addEventListener('play', () => { const v = view; if (!v) return; v.plays += audio.currentTime < 0.3 ? 1 : 0; if (!v.t0) v.t0 = performance.now(); v.last = audio.currentTime; v.replay.textContent = T.pause; if (!v.open) v.ask.textContent = T.wait; });
  audio.addEventListener('pause', () => { if (view) view.replay.textContent = audio.ended ? T.replay : T.play; });
  audio.addEventListener('ended', () => { if (!view) return; view.replay.textContent = T.replay; if (!view.open && screen === 'listen') unlock(); });
  (function tick() {
    const v = view;
    if (v && screen === 'listen' && audio.src) {
      const t = audio.currentTime, d = v.c.d || 10;
      if (!audio.paused) { const dt = t - v.last; if (dt > 0 && dt < 1) v.heard += dt; v.last = t; if (!v.open && v.heard >= UNLOCK) unlock(); }
      const on = audio.ended ? v.bars.length : Math.floor(t / d * v.bars.length);
      if (on !== v.on) { v.on = on; v.bars.forEach((r, k) => r.classList.toggle('on', k < on)); }
    }
    requestAnimationFrame(tick);
  })();

  function choose(id) {
    const v = view; if (!v || !v.open) return;
    if (id === 'something_else') return somethingElse();
    answer(id, '');
  }
  function answer(id, other) {
    const v = view, a = {answer: id, other, also: v.also};
    st.answers[v.c.c] = a; st.pos = v.i + 1;
    record('answer', {clip: v.c.c, position: v.i + 1, answer: id, other, also_other: v.also ? 'y' : 'n', ms: Math.round(performance.now() - v.t0), plays: v.plays});
    listen();
  }
  function somethingElse() {
    const v = view, old = st.answers[v.c.c];
    const box = h('input', {class: 'text', id: 'elsebox', maxlength: 80, autocomplete: 'off', value: old && old.answer === 'something_else' && !S.others.some(o => o.id === old.other) && old.other !== 'none' ? old.other : ''});
    const go = x => answer('something_else', x);
    show('else', '', h('h1', {}, T.elseQ), h('p', {}, T.elseHint),
      h('div', {class: 'chips'}, S.others.map(o => h('button', {class: 'chip', onclick: () => go(o.id)}, o.name)), h('button', {class: 'chip', onclick: () => go('none')}, T.none)),
      h('form', {onsubmit: e => { e.preventDefault(); go(box.value.trim()); }}, h('label', {class: 'label', for: 'elsebox'}, T.write), h('div', {class: 'field'}, box),
        h('div', {class: 'row'}, h('button', {class: 'main'}, T.next), h('button', {class: 'plain', type: 'button', onclick: listen}, T.cancel))));
  }
  function back() { if (view && view.i > 0) { st.pos = view.i - 1; keep(); listen(); } }

  document.addEventListener('keydown', e => {
    if (screen !== 'listen' || e.metaKey || e.ctrlKey || e.altKey || e.repeat) return;
    const at = (S.keys || '123456').indexOf(e.key.toLowerCase());
    const b = e.key.length === 1 && at >= 0 && app.querySelectorAll('.choice')[at];
    if (b) { e.preventDefault(); b.click(); }
    else if (e.key === ' ' && !/^(BUTTON|INPUT)$/.test(document.activeElement.tagName)) { e.preventDefault(); toggle(); }
  });

  function form() {
    const req = () => h('span', {class: 'req'}, ' (' + T.req + ')');
    const radios = (name, opts, vals, type) => opts.map((o, k) => h('label', {class: 'opt'}, h('input', {type: type || 'radio', name, value: vals[k]}), o));
    const text = (name, label, a) => h('div', {class: 'field'}, h('label', {class: 'label', for: name}, label), h('input', Object.assign({class: 'text', id: name, name, maxlength: 200, autocomplete: 'off'}, a)));
    const nameBox = text('name', T.nameQ); nameBox.classList.add('hidden');
    const err = h('p', {class: 'bad', role: 'alert'});
    const famOf = S.groups ? S.groups.map(g => ({id: g.id, name: g.name + ': ' + g.items.map(id => byId(id).name).join(', ')})) : S.instruments;
    const fam = h('fieldset', {}, h('legend', {}, T.fam, req()), famOf.map(i => h('div', {class: 'fam'},
      h('label', {class: 'label', style: 'font-weight:500', for: 'fam_' + i.id}, i.name),
      h('select', {class: 'text', id: 'fam_' + i.id, name: 'fam_' + i.id}, h('option', {value: ''}, ''), T.famOpts.map((o, k) => h('option', {value: k + 1}, o))))));
    const f = h('form', {novalidate: true, onsubmit: e => {
      e.preventDefault();
      const d = new FormData(f), famv = famOf.map(i => [i.id, d.get('fam_' + i.id)]);
      if (famv.some(x => !x[1]) || !d.get('credit')) { err.textContent = T.missing; return; }
      if (d.get('credit') === 'name' && !d.get('name').trim()) { err.textContent = T.missingName; return; }
      record('profile', {credit: d.get('credit'), name: d.get('credit') === 'name' ? d.get('name').trim() : '', learned_where: d.get('where').trim(),
        plays: d.get('plays').trim(), years: d.get('years').trim(), training: d.getAll('training').join('; '),
        familiarity: famv.map(x => x.join(':')).join('; '), device: d.get('device') || '', comments: d.get('comments').trim(), lang: S.lang});
      st.stage = 'done'; keep(); done();
    }}, fam,
      h('fieldset', {}, h('legend', {}, T.train), radios('training', T.trainOpts, ['degree', 'private', 'community', 'self', 'none'], 'checkbox')),
      text('plays', T.playsQ), text('years', T.yearsQ, {inputmode: 'numeric', maxlength: 20}), text('where', T.whereQ),
      h('fieldset', {}, h('legend', {}, T.deviceQ), radios('device', T.deviceOpts, ['headphones', 'speakers', 'built_in'])),
      h('fieldset', {onchange: e => nameBox.classList.toggle('hidden', e.target.value !== 'name')}, h('legend', {}, T.creditQ, req()), radios('credit', T.creditOpts, ['name', 'anonymous'])),
      nameBox, h('div', {class: 'field'}, h('label', {class: 'label', for: 'comments'}, T.commentQ), h('textarea', {class: 'text', id: 'comments', name: 'comments', rows: 3, maxlength: 1000})),
      err, h('div', {class: 'row'}, h('button', {class: 'main'}, T.send),
        h('button', {class: 'plain', type: 'button', onclick: () => { st.stage = 'listen'; st.pos = S.clips.length - 1; keep(); listen(); }}, T.back)));
    show('form', '', h('h1', {}, T.formTitle), h('p', {}, T.formIntro), f);
  }

  function done() { screen = 'done'; send(); drawDone(); }
  function drawDone() {
    const left = st.out.length;
    show('done', '', h('h1', {}, T.doneTitle), h('p', {role: 'status'}, !left ? T.done : failures > 1 ? T.pendingLong : T.pending),
      left > 0 && failures > 1 && h('button', {class: 'main', onclick: download}, T.download),
      h('p', {class: 'foot'}, h('a', {href: 'credits.html', target: '_blank', rel: 'noopener'}, T.credits)));
  }
  function download() {
    const a = h('a', {href: URL.createObjectURL(new Blob([JSON.stringify({key: S.send_key || key, test, items: st.log})], {type: 'application/json'})), download: 'listening-answers.json'});
    a.click();
  }

  // ---------- start
  (async function () {
    try {
      if (!/^k[a-z0-9]{11}$/.test(key)) throw new Error('link');
      const r = await fetch('sets/' + key + '.json'); if (!r.ok) throw new Error('link');
      S = await r.json(); T = Object.assign({}, window.TEXT[S.lang], S.ui);
      if (S.tag && !st.session.startsWith(S.tag)) st.session = S.tag + st.session; document.documentElement.lang = S.lang; document.title = T.title;
    } catch (e) { return show('bad', '', h('h1', {}, T.badLink), h('p', {}, T.badLinkText)); }
    if (test) document.body.prepend(h('div', {class: 'testbar'}, T.test));
    send();
    if (st.stage === 'listen') { view = null; guide(); st.stage = 'listen'; }
    else ({welcome, guide, form, done})[st.stage]();
  })();
})();
