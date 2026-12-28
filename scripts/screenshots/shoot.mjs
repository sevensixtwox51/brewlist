// Takes the README pictures from the screenshot sandbox (see setup.sh) with headless Chrome. Needs node 22+ and Chrome.
//   node shoot.mjs                 every picture, into ./out/shots
//   node shoot.mjs decks analyze   only those
import { launch, sleep } from './cdp.mjs';
import { writeFileSync, mkdirSync } from 'node:fs';

const here = new URL('.', import.meta.url).pathname;
const out = here + 'out/shots/';
mkdirSync(out, { recursive: true });
const B = 'http://127.0.0.1:5053';
const KUTZIL = B + '/builder?id=brew-3c7a404d94d0';   // a saved sample brew (scripts/screenshots/sample/projects)
const only = process.argv.slice(2);
// a sticky header lies over whatever is cut from further down a page, so let it stay at the top for those pictures
const UNSTICK = `document.querySelectorAll('.sticky-top, .filter-bar').forEach((e) => { e.style.position = 'static'; }); window.scrollTo(0, 0); 1`;
const port = Number(process.env.SHOOT_PORT || 9341);   // give a second run its own to take pictures side by side
const log = (ok, name, e) => console.log(ok ? 'ok  ' : 'FAIL', name, e ? String(e).slice(0, 300) : '');

// a comparison report, made by the app and kept in its static folder so its pictures and links work
async function report(archidekt) {
  const form = new FormData();
  form.set('moxfield_url', 'https://archidekt.com/decks/' + archidekt); form.set('break_out_basics', 'on');
  const { job_id } = await (await fetch(B + '/compare/start', { method: 'POST', body: form })).json();
  for (let i = 0; i < 120; i++) {
    const p = await (await fetch(B + '/compare/progress/' + job_id)).json();
    if (p.status === 'error') throw new Error(p.error);
    if (p.status === 'done') break;
    await sleep(2000);
  }
  const html = await (await fetch(B + '/compare/result/' + job_id)).text();
  writeFileSync(here + 'static/report-' + archidekt + '.html', html);
  return B + '/static/report-' + archidekt + '.html';
}

// 1280 x 800 CSS pixels at 1.5625 = 2000 x 1250: the size of the builder pictures; the others are narrower, at 2x
const wide = await launch(1280, 800, port, 1.5625);
const narrow = await launch(1000, 700, port + 1, 2);
const insights = await launch(800, 800, port + 2, 2);

const shots = {
  async home() {   // the launch page: a tile for each part of Brewlist
    await narrow.resize(1000, 800);
    await narrow.goto(B + '/', 4000);
    const h = await narrow.ev('document.body.scrollHeight');
    await narrow.shot(out + 'home.png', { x: 0, y: 0, width: 1000, height: h });
  },
  async fastest() {   // needs saved results in the sandbox: setup.sh makes them (fastest_sample.py)
    await wide.goto(B + '/fastest', 1500);                              // over 1100px wide, so the two sides sit side by side
    await wide.ev(`localStorage.setItem('brewlist-fastest-bracket', '3'); localStorage.setItem('brewlist-fastest-budget', '100'); 1`);
    await wide.goto(B + '/fastest', 1500);
    await wide.wait(`['fk-budget', 'fk-any'].every((id) => document.querySelector('#' + id + ' .fk-deck'))`, 60000); await sleep(3000);
    // down to the end of the first deck on each side
    const h = await wide.ev(`Math.ceil(Math.max(...['fk-budget', 'fk-any'].map((id) => document.querySelector('#' + id + ' .fk-deck').getBoundingClientRect().bottom + scrollY)) + 16)`);
    await wide.shot(out + 'fastest.png', { x: 0, y: 0, width: 1280, height: h });
  },
  async legalizer() {   // a public high-powered list against bracket 3, so there is something to fix
    await wide.goto(B + '/legalizer', 2500);
    await wide.ev(`document.getElementById('lg-url').value = 'https://archidekt.com/decks/6541122'; document.getElementById('lg-go').click(); 1`);
    await wide.wait(`!document.getElementById('lg-bracket-box').hidden`, 90000); await sleep(1500);
    await wide.ev(`document.querySelector('#lg-brackets [data-b="3"]').click(); 1`);
    await sleep(5000);
    await wide.ev(`document.getElementById('lg-result').scrollIntoView({block: 'start'}); window.scrollBy(0, -200); 1`);
    // the header is a touch see-through as it sticks: in a still picture the text under it reads as a smudge
    await wide.ev(`document.querySelector('.sticky-top').style.background = 'var(--bg)'; 1`);
    await sleep(1500); await wide.shot(out + 'legalizer.png');
  },
  async decks() {
    await narrow.goto(B + '/decks', 2500);
    const h = await narrow.ev('document.body.scrollHeight');
    await narrow.resize(1000, 800);
    await narrow.shot(out + 'decks.png', { x: 0, y: 0, width: 1000, height: h });
  },
  async 'deck-builder'() { await wide.goto(KUTZIL, 4000); await wide.shot(out + 'deck-builder.png'); },
  async results() { const url = await report(9189744); await wide.goto(url, 3500); await wide.shot(out + 'results.png'); },
  async 'commander-research'() {
    await narrow.resize(1000, 656);
    await narrow.goto(B + '/research?commander=' + encodeURIComponent('Teysa Karlov'), 3000);
    await narrow.wait(`document.body.innerText.includes('What you own of it')`, 90000); await sleep(1500);
    await narrow.shot(out + 'commander-research.png');
  },
  async 'collection-insights'() {
    await insights.goto(B + '/collection#insights', 3000);
    await insights.wait(`document.body.innerText.includes('Roles by color')`, 120000); await sleep(3000);
    // the top of the page: tiles, value chart, health. A taller window, not a clip past its edge: the pinned header lands in the wrong place in one
    await insights.resize(800, 1456); await sleep(800);
    await insights.shot(out + 'collection-insights.png');
  },
  async 'commander-ratings'() {
    await wide.goto(B + '/builder', 4000);
    await wide.ev(`const s = [...document.querySelectorAll('select')].find(x => [...x.options].some(o => o.value === 'complete')); s.value = 'complete'; s.dispatchEvent(new Event('change', {bubbles: true})); 1`);
    await sleep(3000); await wide.shot(out + 'commander-ratings.png');
  },
  async 'drag-to-add'() {
    await wide.goto(KUTZIL, 4000);
    await wide.ev(`window.scrollTo(0, 150); document.querySelector('.deck-panel').classList.add('drop-target'); document.body.classList.add('dragging-card'); const t = document.querySelector('.builder-tile'); t && t.classList.add('dragging'); 1`);
    await sleep(600); await wide.shot(out + 'drag-to-add.png');
  },
  async suggest() {   // a new deck: star the first commander in the list, then open the guided Suggest
    await wide.goto(B + '/builder', 4000);
    await wide.ev(`(() => { const t = document.querySelector('.builder-tile'); [...t.querySelectorAll('button')].find(x => /commander|star|★/i.test((x.title || '') + x.textContent)).click(); })()`);
    await sleep(1500);
    await wide.ev(`document.getElementById('guided-suggest-btn').click(); 1`);
    await wide.wait(`document.body.innerText.includes('choose a deck type') || /step 1 of/i.test(document.body.innerText)`, 90000);
    if (await wide.ev(`document.body.innerText.includes('choose a deck type')`)) { await sleep(1500); await wide.ev(`document.getElementById('wizard-next').click(); 1`); }
    await wide.wait(`/step 1 of 5/i.test(document.body.innerText)`, 120000);
    await sleep(3500); await wide.shot(out + 'suggest.png');
  },
  async analyze() {
    await wide.goto(KUTZIL, 4000);
    await wide.ev(`document.getElementById('analyze-btn').click(); 1`);
    await wide.wait(`document.body.innerText.includes('Tokens You May Need') && !document.body.innerText.includes('Analyzing')`, 240000); await sleep(3000);
    await wide.ev(`[...document.querySelectorAll('*')].find(x => x.children.length === 0 && x.textContent.trim().endsWith('Deck Shape')).scrollIntoView({block: 'start'}); 1`);
    await sleep(800); await wide.shot(out + 'analyze.png');
  },
  async 'budget-alternatives'() {   // two missing cards of a public list, with what could stand in for them
    const url = await report(6541122);
    await narrow.resize(1100, 900);
    await narrow.goto(url, 3500);
    await narrow.ev(UNSTICK);
    const box = await narrow.ev(`(() => {
      const notes = [...document.querySelectorAll('.card.missing .budget-alt-note')];
      const note = notes.find((n) => /already own/i.test(n.textContent) && /cheaper to buy/i.test(n.textContent)) || notes[0];
      const card = note.closest('.card');
      for (let d = card.closest('details'); d; d = d.parentElement.closest('details')) d.open = true;
      const row = [...card.parentElement.children].filter((c) => c.offsetParent && Math.abs(c.offsetTop - card.offsetTop) < 4).map((c) => c.getBoundingClientRect());
      const x = Math.min(...row.map((r) => r.left)), right = Math.max(...row.map((r) => r.right)), h = Math.max(...row.map((r) => r.height));
      return { x: x + scrollX - 6, y: card.getBoundingClientRect().top + scrollY - 6, width: right - x + 12, height: h + 12 };
    })()`);
    await sleep(2000); await narrow.shot(out + 'budget-alternatives.png', box);
  },
  async combos() {   // the combos a public high-powered list holds, opened on its report
    const url = await report(6541122);
    await narrow.resize(1100, 900);
    await narrow.goto(url, 3500);
    await narrow.ev(UNSTICK);
    const box = await narrow.ev(`(() => {
      const d = [...document.querySelectorAll('details')].find((x) => /Combos/.test(x.querySelector('summary').textContent));
      d.open = true;
      const r = d.getBoundingClientRect();
      return { x: r.left + scrollX, y: r.top + scrollY, width: r.width, height: Math.min(r.height, 580) };
    })()`);
    await sleep(1000); await narrow.shot(out + 'combos.png', box);
  },
  async 'collection-browse'() {   // green creatures worth $1 or more, dearest first
    await narrow.resize(1000, 800);
    await narrow.goto(B + '/collection#browse', 2500);
    await narrow.wait(`typeof BR !== 'undefined' && BR.loaded`, 120000); await sleep(1000);
    await narrow.ev(`(() => {
      const set = (id, v, kind) => { const e = document.getElementById(id); e.value = v; e.dispatchEvent(new Event(kind, { bubbles: true })); };
      set('br-cat', [...document.getElementById('br-cat').options].find((o) => /creature/i.test(o.textContent)).value, 'change');
      document.querySelector('#br-pips .br-pip[data-c="G"]').click();
      set('br-pmin', '1', 'input'); set('br-sort', 'value', 'change');
    })()`);
    await sleep(4000);
    await narrow.ev(UNSTICK);
    const top = await narrow.ev(`document.getElementById('ins-view-tabs').getBoundingClientRect().top + scrollY - 6`);
    await narrow.shot(out + 'collection-browse.png', { x: 0, y: top, width: 1000, height: 615 });
  },
  async 'collection-health'() {   // needs the sample commanders rated (the button on that card, a few minutes)
    await narrow.resize(900, 900);
    await narrow.goto(B + '/collection#insights', 3000);
    await narrow.wait(`/Commanders you can build/.test(document.body.innerText)`, 120000); await sleep(2000);
    if (await narrow.ev(`!!document.getElementById('hl-pack-go')`)) {
      await narrow.ev(`document.getElementById('hl-pack-go').click(); 1`);
      await narrow.wait(`/at once/i.test(document.body.innerText) && /Show the \\d+ deck/.test(document.body.innerText)`, 400000);
    }
    await sleep(3000);
    await narrow.ev(UNSTICK);
    // the card pictures wait to be scrolled to: ask for them all, then wait for them to arrive
    await narrow.ev(`document.querySelectorAll('img[loading="lazy"]').forEach((i) => { i.loading = 'eager'; }); 1`);
    await narrow.wait(`[...document.images].every((i) => i.complete)`, 90000); await sleep(1500);
    const box = await narrow.ev(`(() => { const c = [...document.querySelectorAll('.card')].find((x) => /^Collection health/.test(x.innerText.trim())); const r = c.getBoundingClientRect(); return { x: r.left + scrollX, y: r.top + scrollY, width: r.width, height: r.height }; })()`);
    await narrow.shot(out + 'collection-health.png', box);
  },
  async 'collection-commander-ideas'() {   // Green clicked in the color grid: your commanders, then the most played (needs the sample ratings)
    await narrow.resize(1280, 1300);
    await narrow.goto(B + '/collection#insights', 3000);
    await narrow.wait(`!!document.querySelector('.hl-cell[data-ci="G"]')`, 120000); await sleep(1000);
    await narrow.ev(`document.querySelector('.hl-cell[data-ci="G"]').click(); 1`);
    await narrow.wait(`document.querySelectorAll('#hl-modal .rd').length > 8 && [...document.querySelectorAll('#hl-modal .rd')].every((e) => e.textContent && !e.textContent.includes('…'))`, 180000);
    await narrow.ev(`document.querySelectorAll('#hl-modal img[loading="lazy"]').forEach((i) => { i.loading = 'eager'; }); 1`);
    await narrow.wait(`[...document.querySelectorAll('#hl-modal img')].every((i) => i.complete)`, 90000); await sleep(1500);
    await narrow.shot(out + 'collection-commander-ideas.png', await narrow.rect('#hl-modal .ins-modal-panel'));
  },
  async 'view-modes'() {   // the builder's three views side by side, put together from a strip of each
    await wide.goto(B + '/builder', 4000);
    await wide.ev(`const f = document.getElementById('filter-category'); f.value = ''; f.dispatchEvent(new Event('change', { bubbles: true })); 1`);
    await sleep(2000);
    const views = [['cards', 'Cards', 'Art, type, cost and details'], ['gallery', 'Gallery', 'Just the cards; details on hover'], ['compact', 'Compact', 'One line per card']];
    let columns = '';
    for (const [mode, title, words] of views) {
      await wide.ev(`setViewMode('${mode}'); 1`); await sleep(3500);
      const r = await wide.rect('#collection-grid');
      await wide.shot(here + 'out/view-' + mode + '.png', { x: r.x, y: r.y, width: 372, height: 490 });
      columns += `<div><h2>${title}</h2><p>${words}</p><img src="view-${mode}.png" width="372" height="490"></div>`;
    }
    await wide.ev(`localStorage.removeItem('brewlist-view-mode'); 1`);
    writeFileSync(here + 'out/views.html', `<!doctype html><meta charset="utf-8"><style>body{margin:0;background:#15110f;color:#9d9484;font:14px -apple-system,sans-serif;display:flex;gap:24px;padding:18px}h2{margin:0;color:#e9c46a;font:600 24px Georgia,serif}p{margin:4px 0 14px}img{display:block}</style>${columns}`);
    await narrow.resize(1200, 570);
    await narrow.goto('file://' + here + 'out/views.html', 2000);
    await narrow.shot(out + 'view-modes.png');
  },
  async 'works-with'() {
    await wide.goto(KUTZIL, 4000);
    await wide.ev(`openSynergy('Blood Artist'); 1`);
    await wide.wait(`document.body.innerText.includes('Works with') && !document.body.innerText.includes('Looking through your collection')`, 90000); await sleep(3000);
    await wide.shot(out + 'works-with.png');
  },
};

try {
  for (const [name, fn] of Object.entries(shots)) {
    if (only.length && !only.includes(name)) continue;
    try { await fn(); log(true, name); } catch (e) { log(false, name, e); }
  }
} finally { wide.close(); narrow.close(); insights.close(); }
console.log('Pictures are in ' + out + '. Copy the ones you want into screenshots/ and read each one before you commit it.');
