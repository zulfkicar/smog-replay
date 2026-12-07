// Optional AI for the chat: a small language model (Qwen3-1.7B) that runs in the visitor's browser with WebGPU.
// It never supplies numbers or facts. It does three jobs:
//   1. classify(): reads a question and picks the kind of query (the app has already found places and dates);
//   2. pickPassage(): for a general question, picks which of a few retrieved notes (knowledge.json) answers it;
//      the note is then shown as written;
//   3. summarize(): writes one or two English sentences from facts the app computed. A summary containing
//      any number that is in neither those facts nor the question is thrown away.
// The model (about 1 GB) is downloaded from Hugging Face only after the visitor turns AI on, then cached.
const LIB = 'https://esm.run/@mlc-ai/web-llm@0.2.89';
export const MODEL = 'Qwen3-1.7B-q4f16_1-MLC';
export const MODEL_MB = 984;
const KEY = 'smog.ai';

let engine = null, worker = null, loading = null, lib = null, queue = Promise.resolve();
const lostListeners = new Set();
const getLib = () => (lib ??= import(LIB));

export const supported = () => !!navigator.gpu;
export const ready = () => !!engine;
export const wanted = () => localStorage.getItem(KEY) === '1';
export const onLost = fn => lostListeners.add(fn); // called if the model stops working (e.g. the GPU was reset)
export async function cached() {
  try { return await (await getLib()).hasModelInCache(MODEL); } catch { return false; }
}

function drop() {
  engine = null;
  try { worker?.terminate(); } catch { /* gone */ }
  worker = null;
}
// Free the GPU when the page goes away, so the next page (or a reload) does not start while the old model still holds it.
addEventListener('pagehide', drop);

// Load the model; onProgress(fraction 0..1). Resolves true when ready, false if it cannot run here.
export function enable(onProgress = () => {}) {
  if (engine) return Promise.resolve(true);
  return loading ??= (async () => {
    try {
      if (!(await navigator.gpu?.requestAdapter())) throw Error('no WebGPU adapter');
      const { CreateWebWorkerMLCEngine } = await getLib();
      worker = new Worker(new URL('./easy-ai-worker.js', import.meta.url), { type: 'module' });
      engine = await CreateWebWorkerMLCEngine(worker, MODEL, { initProgressCallback: r => onProgress(r.progress ?? 0) });
      localStorage.setItem(KEY, '1');
      return true;
    } catch (err) {
      console.warn('AI unavailable:', err);
      drop();
      return false;
    } finally { loading = null; }
  })();
}
export async function disable() {
  localStorage.removeItem(KEY);
  const e = engine; engine = null;
  try { await e?.unload(); } catch { /* already gone */ }
  drop();
}

// One request at a time: the engine is shared by every question.
function call(body) {
  const run = queue.then(async () => {
    if (!engine) return null;
    try {
      const r = await engine.chat.completions.create({ ...body, extra_body: { enable_thinking: false } });
      return (r.choices[0].message.content || '').replace(/<think>[\s\S]*?<\/think>/g, '').trim();
    } catch (err) {
      // A lost GPU device or a disposed engine will not recover: switch AI off and tell the page.
      if (/disposed|device (was )?lost|GPUDevice|DXGI/i.test(String(err?.message || err))) {
        console.warn('AI stopped:', err); drop(); lostListeners.forEach(fn => fn());
      } else console.warn('AI request failed:', err);
      return null;
    }
  });
  queue = run.catch(() => null);
  return run;
}

const TYPES = ['day', 'range', 'rank', 'compare', 'monitors', 'chance', 'forecast_check', 'learn', 'none'];
const SCHEMA = JSON.stringify({
  type: 'object',
  properties: { type: { type: 'string', enum: TYPES }, order: { type: 'string', enum: ['worst', 'cleanest'] } },
  required: ['type', 'order'],
});
const CLASSIFY = `You sort questions for an archive of daily air pollution (PM2.5 smog) in Pakistan's districts, 2018 to 2026.
Pick the one type that answers the question:
- day: how the air was in one place on one day, or whether it was safe to go out or needed a mask.
- range: how the air was in one place over a period: its average, worst day or number of smog days.
- rank: which districts were worst or cleanest, on a day or over a period.
- compare: two or more places compared with each other.
- monitors: which monitors, sensors or stations there were or what they read.
- chance: the chance or probability of a smog day that was issued.
- forecast_check: whether the forecast was right or accurate.
- learn: what a word, unit or level means, how the data, estimates, forecasts or this site work, where the data comes from, or why smog happens. Not about one place's air on a date.
- none: anything not about air pollution in Pakistan, or a place outside Pakistan.
order is "cleanest" if the question asks for the cleanest, best or least polluted; otherwise "worst".
The app has already found the places and dates. "Which districts", "which areas", "most polluted", "top 5" mean rank, even over a period.
A short follow-up ("and the week before?", "what about Multan?") keeps the kind of the previous question unless it asks something new.
Examples:
"Which areas had the dirtiest air on 3 March 2025?" -> {"type":"rank","order":"worst"}
"Best air in Sindh during 2024" -> {"type":"rank","order":"cleanest"}
"Average PM2.5 in Multan in 2025" -> {"type":"range","order":"worst"}
"How many smog days did Sukkur have last winter?" -> {"type":"range","order":"worst"}
"What sensors does Sukkur have?" -> {"type":"monitors","order":"worst"}
"Which stations reported in Hyderabad on 2 Dec 2026?" -> {"type":"monitors","order":"worst"}
"Odds of smog in Karachi on 2 Jan 2023" -> {"type":"chance","order":"worst"}
"How accurate was the prediction for Peshawar on 1 Dec 2026?" -> {"type":"forecast_check","order":"worst"}
"Is Hyderabad dirtier than Sukkur in winter 2025?" -> {"type":"compare","order":"worst"}
"How was Quetta on 9 Feb 2025?" -> {"type":"day","order":"worst"}
"What does µg/m³ mean?" -> {"type":"learn","order":"worst"}
"Are the model maps reliable?" -> {"type":"learn","order":"worst"}
"Why is there smog in winter?" -> {"type":"learn","order":"worst"}
"Tell me a joke" -> {"type":"none","order":"worst"}
"سب سے صاف اضلاع کون سے تھے؟" -> {"type":"rank","order":"cleanest"}
"ملتان میں کون سے مانیٹر تھے؟" -> {"type":"monitors","order":"worst"}
"کراچی میں سموگ والے دن کا امکان کیا تھا؟" -> {"type":"chance","order":"worst"}
"AQI کا کیا مطلب ہے؟" -> {"type":"learn","order":"worst"}
Answer with JSON only.`;

// {type, order} or null if the model is off or its answer is unusable.
export async function classify(question, hint, previous) {
  const user = (previous ? `Previous question: ${previous}\n` : '') + `Question: ${question}\n${hint}`;
  const out = await call({
    messages: [{ role: 'system', content: CLASSIFY }, { role: 'user', content: user }],
    temperature: 0, max_tokens: 40, response_format: { type: 'json_object', schema: SCHEMA },
  });
  try { const plan = out && JSON.parse(out); return plan && TYPES.includes(plan.type) ? plan : null; } catch { return null; }
}

// candidates: [{id, title, text}] from the search; returns one id, or null for "none of these".
export async function pickPassage(question, candidates) {
  if (!candidates.length) return null;
  const ids = candidates.map(c => c.id);
  const out = await call({
    messages: [
      { role: 'system', content: 'Pick the note that best answers the question. If none of them answers it, pick "none". Answer with JSON only.' },
      { role: 'user', content: `Question: ${question}\n\n` + candidates.map(c => `[${c.id}] ${c.title}: ${c.text}`).join('\n\n') },
    ],
    temperature: 0, max_tokens: 20,
    response_format: { type: 'json_object', schema: JSON.stringify({ type: 'object', properties: { note: { type: 'string', enum: [...ids, 'none'] } }, required: ['note'] }) },
  });
  try { const id = out && JSON.parse(out).note; return ids.includes(id) ? id : null; } catch { return null; }
}

const SUMMARY = `You answer questions about air pollution in Pakistan using only the facts given in JSON.
Write one or two short, plain sentences. Use only numbers and dates that appear in the facts, as given.
PM2.5 values are in µg/m³. A smog day means a daily average above 75 µg/m³. Do not give medical advice. Do not mention JSON or "the facts".
A level describes an average, not every day: never say a place was at that level "throughout" or "every day".
Describe a value only with the level word given for it in the facts; do not call a day "clean" or "good" unless its level says so.`;

// Every number in the text must appear in the facts (dates included) or in the question, or the summary is not used.
export function numbersOk(text, facts, question = '') {
  const allowed = new Set();
  (JSON.stringify(facts) + ' ' + question).replace(/\d+(?:\.\d+)?/g, n => { allowed.add(String(+n)); allowed.add(String(Math.round(+n))); return n; });
  const used = text.replace(/µg\/m³|pm\s?2\.5/gi, ' ').match(/\d+(?:[.,]\d+)?/g) || [];
  return used.every(n => allowed.has(String(+n.replace(',', ''))) || allowed.has(n.replace(',', '')));
}

export async function summarize(question, facts) {
  const raw = await call({
    messages: [{ role: 'system', content: SUMMARY }, { role: 'user', content: `Question: ${question}\nFacts: ${JSON.stringify(facts)}` }],
    temperature: 0.2, max_tokens: 110,
  });
  if (raw == null) return null;
  const text = raw.replace(/\s+/g, ' ');
  // Also rejected: Chinese characters (a known slip of this model) and claims about every day of a period.
  if (!text || text.length > 420 || /[一-鿿]/.test(text) || /\b(throughout|every day|all month|all year)\b/i.test(text) || !numbersOk(text, facts, question)) {
    console.info('AI summary not used (failed the checks):', text); return null;
  }
  return text;
}
