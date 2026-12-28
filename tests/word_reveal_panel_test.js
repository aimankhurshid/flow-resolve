// Live preview reveals word by word like Resolve (Aiman 2026-11-21), the checkbox opts out; liveSig counts it so Live applies.
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'plugin', 'index.html'), 'utf8');
const src = html.slice(html.indexOf('function revealN('), html.indexOf("join('')}", html.indexOf('function revealHtml(')) + 9);
const esc = t => String(t == null ? '' : t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
let plan = { reveal: 'word' };
eval(src + ';globalThis.revealN=revealN;globalThis.revealHtml=revealHtml');
const c = { start: 100, end: 120, text: 'podcasts and more', words: [['podcasts', 102, 106], ['and', 108, 110], ['more', 113, 118]] };
const ok = (a, m) => { if (!a) { console.log('FAIL ' + m); process.exit(1); } };
ok(revealN(c, 100) === 1 && revealN(c, 108) === 2 && revealN(c, 113) === 3, 'words on at their own frame');
ok(revealHtml('podcasts\nand more', 1) === 'podcasts\n<span style="visibility:hidden">and</span> <span style="visibility:hidden">more</span>', 'later words hidden, keep their place');
ok(revealHtml('a <b>', 9) === 'a &lt;b&gt;', 'escaped');
ok(revealN({ text: 'edited text here', words: [['x', 1, 2]] }, 0) > 50, 'text without matching words: all on');
plan.reveal = 'all'; ok(revealN(c, 100) > 50, 'opt-out shows all');
ok(/id="lpReveal" checked/.test(html) && /Show each word when it's said/.test(html), 'checkbox, on by default');
ok(/plan\.reveal\|\|'word'\]\)\}/.test(html), 'liveSig counts the setting');
ok(/reveal:prefs\.reveal\|\|'word'/.test(html), 'new plans get the saved default');
console.log('word_reveal_panel_test ok');
