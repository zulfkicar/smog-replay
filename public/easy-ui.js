// Small shared UI pieces: search box, level swatches and rows.
import { level } from './easy-data.js';
import { t } from './easy-i18n.js';

export const $ = (sel, root = document) => root.querySelector(sel);
export const el = (tag, props = {}, ...kids) => {
  const n = Object.assign(document.createElement(tag), props);
  for (const k of kids.flat()) if (k != null) n.append(k);
  return n;
};

// ---------- level visuals ----------
export const swatch = (v, cls = 'sw') => {
  const l = level(v); return el('span', { className: cls, style: `background:${l.bg}`, ariaHidden: 'true' });
};
export const pill = v => {
  const l = level(v); return el('span', { className: 'pill', textContent: l.word, style: `background:${l.bg};color:${l.fg}` });
};
export const fmt = v => Math.round(v).toLocaleString('en-GB');

// A ranked row: swatch, name, level word (+ note), value.
export function rankRow({ name, v, note, onPick, key }) {
  const none = v == null, l = none ? null : level(v); // a row without a value shows its note only
  const label = el(onPick ? 'button' : 'div', { className: 'nm' },
    el('b', { textContent: name }), el('span', { textContent: none ? (note || '') : l.word + (note ? ' · ' + note : '') }));
  if (onPick) { label.type = 'button'; label.onclick = () => onPick(key ?? name); }
  return el('li', {}, none ? el('span', { className: 'sw', ariaHidden: 'true' }) : swatch(v), label, el('span', { className: 'v', textContent: none ? '–' : fmt(v) }));
}

// ---------- search box with suggestions ----------
// items: [{ key, label, hint }]; near: async (lat, lon) => key
export function listSearch(form, items, onPick, { near: nearFn, empty = 'No match', nearNone = '' } = {}) {
  const input = $('input', form), box = el('ul', { className: 'suggest', role: 'listbox', id: 'searchlist', hidden: true });
  form.append(box);
  input.setAttribute('role', 'combobox'); input.setAttribute('aria-controls', 'searchlist');
  input.setAttribute('aria-autocomplete', 'list'); input.setAttribute('aria-expanded', 'false');
  let shown = [], active = -1;
  const close = () => { box.hidden = true; input.setAttribute('aria-expanded', 'false'); input.removeAttribute('aria-activedescendant'); active = -1; };
  const choose = it => { input.value = ''; input.placeholder = it.label; close(); input.blur(); onPick(it.key); };
  const show = () => {
    const q = input.value.trim().toLowerCase();
    const rank = c => { const i = c.label.toLowerCase().indexOf(q); return i >= 0 ? i : c.alt?.some(a => a.includes(q)) ? 99 : -1; };
    shown = (q ? items.filter(c => rank(c) >= 0).sort((a, b) => rank(a) - rank(b)) : []).slice(0, 10);
    box.replaceChildren(...shown.map((c, i) => el('li', {
      role: 'option', id: 'opt' + i, onmousedown: e => { e.preventDefault(); choose(c); },
    }, c.label, c.hint ? el('span', { className: 'small', textContent: ' · ' + c.hint }) : null)));
    if (q && !shown.length) box.append(el('li', { textContent: empty, ariaDisabled: 'true' }));
    box.hidden = !q; input.setAttribute('aria-expanded', String(!!q)); active = -1;
  };
  const mark = () => [...box.children].forEach((li, i) => {
    li.setAttribute('aria-selected', String(i === active));
    if (i === active) { input.setAttribute('aria-activedescendant', li.id); li.scrollIntoView({ block: 'nearest' }); }
  });
  input.addEventListener('input', show);
  input.addEventListener('blur', () => setTimeout(close, 100));
  input.addEventListener('keydown', e => {
    if (box.hidden || !shown.length) return;
    if (e.key === 'ArrowDown') { active = Math.min(shown.length - 1, active + 1); mark(); e.preventDefault(); }
    else if (e.key === 'ArrowUp') { active = Math.max(0, active - 1); mark(); e.preventDefault(); }
    else if (e.key === 'Escape') close();
  });
  form.addEventListener('submit', e => { e.preventDefault(); const pick = shown[Math.max(0, active)]; if (pick) choose(pick); });
  const near = $('[data-near]', form);
  if (near) {
    const label = near.textContent;
    if (!navigator.geolocation || !nearFn) near.hidden = true;
    near.onclick = () => {
      near.textContent = t('near.finding');
      navigator.geolocation.getCurrentPosition(async p => {
        near.textContent = label;
        const key = await nearFn(p.coords.latitude, p.coords.longitude);
        const it = items.find(i => i.key === key); if (it) choose(it); else if (nearNone) alert(nearNone);
      }, () => { near.textContent = label; alert(t('near.fail')); },
      { timeout: 10000, maximumAge: 600000 });
    };
  }
  return { setLabel: text => { input.placeholder = text; } };
}
