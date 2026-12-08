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
const wide = await launch(1280, 800, 9341, 1.5625);
const narrow = await launch(1000, 700, 9342, 2);
const insights = await launch(800, 800, 9343, 2);

const shots = {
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
    await insights.goto(B + '/collection', 3000);
    await insights.wait(`document.body.innerText.includes('Roles by color')`, 120000); await sleep(3000);
    await insights.shot(out + 'collection-insights.png', { x: 0, y: 0, width: 800, height: 1456 });   // the top of the page: tiles, value chart, health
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
