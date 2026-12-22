// The chat's notes on what things mean and how the archive works (knowledge.json), and a small search over them.
// The search is lexical (BM25 over title, text and keywords, plus a bonus for whole keyword phrases), which is
// enough for a couple of dozen short notes and needs no second model. Notes are always shown as written.
import { LANG } from './easy-i18n.js';

let kb = null;
const STOP = new Set(('a an the is are was were be been do does did of in on at to for from by with and or what which who how ' +
  'why when where this that these those it its i you me my your we our can could would should will about tell me please ' +
  'there here than then so if as any some much many more most mean means meaning stand explain define').split(' ').concat(
  'کیا ہے ہیں تھا تھی تھے کا کی کے میں سے کو یہ وہ اور پر بھی ہو ہوتا ہوتی کون کس جو نے'.split(' ')));

// Lowercase words; "PM 2.5", "pm2.5" and "pm25" become one token.
export const tokens = s => (s || '').toLowerCase().replace(/pm\s?2\.?5/g, 'pm25').replace(/µg\/m³|ug\/m3/g, 'ugm3')
  .match(/[a-z0-9]+|[؀-ۿ]+/g)?.filter(w => !STOP.has(w)) || [];

async function load() {
  if (kb) return kb;
  const { passages } = await (await fetch(new URL('./knowledge.json', import.meta.url))).json();
  const docs = passages.map(p => {
    const words = [...tokens(p.title.en), ...tokens(p.title.ur), ...tokens(p.title.en), ...tokens(p.title.ur),
      ...tokens(p.text.en), ...tokens(p.text.ur), ...p.keys.en.flatMap(tokens), ...p.keys.ur.flatMap(tokens),
      ...p.keys.en.flatMap(tokens), ...p.keys.ur.flatMap(tokens)];
    const tf = new Map(); for (const w of words) tf.set(w, (tf.get(w) || 0) + 1);
    return { p, tf, len: words.length, phrases: [...p.keys.en, ...p.keys.ur].filter(k => /[\s/µ³%]/.test(k)).map(k => k.toLowerCase()) }; // multi-word keys and units
  });
  const df = new Map();
  for (const d of docs) for (const w of d.tf.keys()) df.set(w, (df.get(w) || 0) + 1);
  const avg = docs.reduce((s, d) => s + d.len, 0) / docs.length;
  return (kb = { docs, df, avg, n: docs.length });
}

// [{id, title, text, score}] best first, in the page's language.
export async function search(question, k = 4) {
  const { docs, df, avg, n } = await load(), q = [...new Set(tokens(question))], lq = question.toLowerCase();
  return docs.map(d => {
    let score = 0;
    for (const w of q) {
      const f = d.tf.get(w); if (!f) continue;
      const idf = Math.log(1 + (n - df.get(w) + 0.5) / (df.get(w) + 0.5));
      score += idf * (f * 2.2) / (f + 1.2 * (0.25 + 0.75 * d.len / avg));
    }
    for (const ph of d.phrases) if (lq.includes(ph)) score += 2;
    return { id: d.p.id, title: d.p.title[LANG] || d.p.title.en, text: d.p.text[LANG] || d.p.text.en, score };
  }).filter(r => r.score > 0).sort((a, b) => b.score - a.score).slice(0, k);
}

export async function passage(id) {
  const d = (await load()).docs.find(x => x.p.id === id);
  return d && { id, title: d.p.title[LANG] || d.p.title.en, text: d.p.text[LANG] || d.p.text.en };
}

// Questions that ask what something means or how something works, rather than about the air somewhere.
// "What is the AQI?" is not one (it asks for a reading); "What is a smog day?" and "What does AQI mean?" are.
export const LEARN_CUE = new RegExp([
  String.raw`\b(mean|means|meaning|stand for|explain|define|definition|difference between|come from|comes from|sources?|calculated|worked out|accurate|accuracy|reliable|research|study|paper|live|updated|why)\b`,
  String.raw`^what('s| is| are) an? [a-z0-9.µ³/ -]{2,24}$`, // "what is a smog day" (a definition), not "what is the chance …"
  String.raw`^\S+(\s\S+){0,3}\s(کیا ہے|کیا ہیں)$`, // "PM2.5 کیا ہے"
  'مطلب|کیوں|کہاں سے|وضاحت|فرق|درست',
].join('|'));
