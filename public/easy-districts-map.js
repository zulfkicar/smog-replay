// District map: each district filled with its smog level for the chosen day. Tap to select.
// Zoom with the buttons, Ctrl or Cmd and the mouse wheel (the wheel alone once zoomed in), a pinch, or + / - / 0 and the arrow keys; drag to move when zoomed.
// The map is one tab stop: the search box is the keyboard way to pick a district by name.
import { load, districts, level } from './easy-data.js';
import { t } from './easy-i18n.js';

const NS = 'http://www.w3.org/2000/svg';
const W = 60.5, E = 78, S = 23.3, N = 37.4, K = 40, C = Math.cos(30 * Math.PI / 180);
const X = lon => (lon - W) * K, Y = lat => (N - lat) * K / C;
const FW = X(E), FH = Y(S), MAXK = 80; // 80x: a city's monitors spread out even on a phone
const svgEl = (tag, attrs = {}) => { const n = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); return n; };
const path = rings => rings.map(r => 'M' + r.map(([lo, la]) => X(lo).toFixed(1) + ',' + Y(la).toFixed(1)).join('L') + 'Z').join('');
const btn = (text, label, onclick) => Object.assign(document.createElement('button'),
  { type: 'button', textContent: text, ariaLabel: label, title: label, onclick });

export async function districtMap(root, { onPick, selected, onPickMonitor }) {
  const [region, { list, byId }] = await Promise.all([load('region.json'), districts()]);
  const svg = svgEl('svg', { viewBox: `0 0 ${FW} ${FH}`, role: 'img', tabindex: 0, 'aria-label': t('map.label') });
  svg.append(svgEl('rect', { x: -FW, y: -FH, width: FW * 3, height: FH * 3, fill: 'var(--map-sea)' }));
  for (const c of region) if (c.id !== 'PAK') svg.append(svgEl('path', { d: path(c.rings), fill: 'var(--map-land)', stroke: 'var(--map-edge)', 'stroke-width': 1.5, 'vector-effect': 'non-scaling-stroke' }));
  const shapes = new Map(), values = new Map();
  for (const d of list) {
    const p = svgEl('path', { d: path(d.rings), class: 'dist', 'data-id': d.id, 'vector-effect': 'non-scaling-stroke' });
    const tt = svgEl('title'); tt.textContent = d.name; p.append(tt);
    svg.append(p); shapes.set(d.id, p);
  }
  const ring = svgEl('path', { class: 'dist-sel', fill: 'none', 'pointer-events': 'none', 'vector-effect': 'non-scaling-stroke' });
  const label = svgEl('text', { class: 'dist-label', 'text-anchor': 'middle', 'pointer-events': 'none' });
  const dotLayer = svgEl('g', { class: 'dots' });
  svg.append(ring, dotLayer, label);
  let dotList = [], selDot = null;

  // ---------- zoom and pan (through the viewBox) ----------
  let vb = { x: 0, y: 0, w: FW, h: FH }, sel = null;
  const zoomK = () => FW / vb.w;
  function setView(v) {
    const w = Math.min(FW, Math.max(FW / MAXK, v.w)), h = w * FH / FW;
    const cx = v.x + v.w / 2, cy = v.y + v.h / 2;
    vb = { w, h, x: Math.min(FW - w, Math.max(0, cx - w / 2)), y: Math.min(FH - h, Math.max(0, cy - h / 2)) };
    svg.setAttribute('viewBox', `${vb.x} ${vb.y} ${vb.w} ${vb.h}`);
    svg.classList.toggle('zoomed', zoomK() > 1.01); // only then does dragging pan (and block page scroll)
    placeLabel();
  }
  const zoomAt = (f, cx = vb.x + vb.w / 2, cy = vb.y + vb.h / 2) => {
    const w = Math.min(FW, Math.max(FW / MAXK, vb.w / f)), r = w / vb.w;
    setView({ x: cx - (cx - vb.x) * r, y: cy - (cy - vb.y) * r, w, h: w * FH / FW });
  };
  const toSvg = (cx, cy) => { const b = svg.getBoundingClientRect(); return [vb.x + (cx - b.left) / b.width * vb.w, vb.y + (cy - b.top) / b.height * vb.h]; };

  svg.addEventListener('wheel', e => { // only take the wheel when it changes the zoom, so the page still scrolls
    const k = zoomK(); if (k <= 1.01 && !e.ctrlKey && !e.metaKey) return; // the whole country: let the page scroll
    if (e.deltaY > 0 ? k <= 1.01 : k >= MAXK - 0.01) return;
    e.preventDefault(); zoomAt(e.deltaY < 0 ? 1.25 : 0.8, ...toSvg(e.clientX, e.clientY));
  }, { passive: false });
  const pts = new Map(); let start = null, moved = false;
  svg.addEventListener('pointerdown', e => {
    pts.set(e.pointerId, [e.clientX, e.clientY]); moved = false;
    start = { vb: { ...vb }, pts: new Map(pts) };
    if (zoomK() > 1.01 || pts.size > 1) svg.setPointerCapture?.(e.pointerId);
  });
  svg.addEventListener('pointermove', e => {
    if (!pts.has(e.pointerId) || !start) return;
    pts.set(e.pointerId, [e.clientX, e.clientY]);
    const b = svg.getBoundingClientRect(), s = start.vb.w / b.width;
    if (pts.size === 2 && start.pts.size === 2) { // pinch
      const [a0, b0] = [...start.pts.values()], [a1, b1] = [...pts.values()];
      const f = Math.hypot(a1[0] - b1[0], a1[1] - b1[1]) / Math.max(1, Math.hypot(a0[0] - b0[0], a0[1] - b0[1]));
      const mx = (a0[0] + b0[0]) / 2, my = (a0[1] + b0[1]) / 2;
      const cx = start.vb.x + (mx - b.left) * s, cy = start.vb.y + (my - b.top) * s;
      const w = Math.min(FW, Math.max(FW / MAXK, start.vb.w / f)), r = w / start.vb.w;
      setView({ x: cx - (cx - start.vb.x) * r, y: cy - (cy - start.vb.y) * r, w, h: w * FH / FW });
      moved = true; return;
    }
    if (pts.size !== 1 || zoomK() <= 1.01) return;
    const [sx, sy] = start.pts.values().next().value, dx = e.clientX - sx, dy = e.clientY - sy;
    if (Math.hypot(dx, dy) > 5) moved = true;
    if (moved) setView({ ...start.vb, x: start.vb.x - dx * s, y: start.vb.y - dy * s });
  });
  const up = e => { pts.delete(e.pointerId); start = pts.size ? { vb: { ...vb }, pts: new Map(pts) } : null; };
  svg.addEventListener('pointerup', up); svg.addEventListener('pointercancel', up);
  svg.addEventListener('click', e => {
    if (moved) { moved = false; return; } // the end of a drag is not a tap
    const hit = document.elementFromPoint(e.clientX, e.clientY);
    const dot = e.target.closest?.('.dot') || hit?.closest?.('.dot');
    if (dot) { onPickMonitor?.(dot.dataset.id); return; }
    const p = e.target.closest?.('.dist') || hit?.closest?.('.dist');
    if (p) onPick(p.dataset.id);
  });
  svg.addEventListener('keydown', e => {
    const step = vb.w * 0.15, k = e.key;
    if (k === '+' || k === '=') zoomAt(1.5); else if (k === '-' || k === '_') zoomAt(1 / 1.5); else if (k === '0') setView({ x: 0, y: 0, w: FW, h: FH });
    else if (k === 'ArrowLeft') setView({ ...vb, x: vb.x - step }); else if (k === 'ArrowRight') setView({ ...vb, x: vb.x + step });
    else if (k === 'ArrowUp') setView({ ...vb, y: vb.y - step }); else if (k === 'ArrowDown') setView({ ...vb, y: vb.y + step });
    else return;
    e.preventDefault();
  });

  const ctl = document.createElement('div'); ctl.className = 'mapctl';
  ctl.append(btn('+', t('map.in'), () => zoomAt(1.6)), btn('−', t('map.out'), () => zoomAt(1 / 1.6)),
    btn('⤢', t('map.reset'), () => setView({ x: 0, y: 0, w: FW, h: FH })));
  const wrap = document.createElement('div'); wrap.className = 'mapwrap'; wrap.dir = 'ltr';
  wrap.append(svg, ctl);
  root.replaceChildren(wrap);

  // ---------- selected district: outline and a name label ----------
  function placeLabel() {
    sizeDots();
    const d = sel && byId.get(sel); if (!d) { label.textContent = ''; return; }
    const px = vb.w / (svg.clientWidth || FW); // svg units per screen pixel
    const v = values.get(d.id);
    label.textContent = d.name + (v == null ? '' : ' · ' + level(v).word);
    label.setAttribute('font-size', (14 * px).toFixed(2));
    label.setAttribute('stroke-width', (4 * px).toFixed(2));
    const [x0, y0, x1] = bbox(d);
    let half = 40 * px; try { half = label.getComputedTextLength() / 2 + 6 * px; } catch {}
    label.setAttribute('x', Math.min(vb.x + vb.w - half - (zoomK() > 0 ? 44 * px : 0), Math.max(vb.x + half, (x0 + x1) / 2)).toFixed(1));
    label.setAttribute('y', Math.max(vb.y + 18 * px, y0 - 6 * px).toFixed(1));
  }
  const bbox = d => {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const r of d.rings) for (const [lo, la] of r) { const x = X(lo), y = Y(la); x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
    return [x0, y0, x1, y1];
  };
  function select(id, { zoom = false } = {}) {
    sel = id; const d = byId.get(id);
    ring.setAttribute('d', d ? path(d.rings) : '');
    if (d && zoom) { // frame the district with room around it
      const [x0, y0, x1, y1] = bbox(d), w = Math.max((x1 - x0) * 3, (y1 - y0) * 3 * FW / FH, FW / 6);
      setView({ x: (x0 + x1) / 2 - w / 2, y: (y0 + y1) / 2 - w * FH / FW / 2, w, h: w * FH / FW });
    } else placeLabel();
  }
  function paint(vals) { // Map id -> µg/m³ or null
    for (const [id, p] of shapes) {
      const v = vals?.get(id); values.set(id, v ?? null);
      p.style.fill = v == null ? 'var(--map-nodata)' : level(v).bg;
      p.querySelector('title').textContent = v == null ? t('map.nodata', { d: byId.get(id).name }) : `${byId.get(id).name}: ${level(v).word}`;
    }
    placeLabel();
  }
  // ---------- monitor dots (sized in screen pixels) ----------
  function sizeDots() {
    const px = vb.w / (svg.clientWidth || FW);
    for (const c of dotLayer.children) {
      const on = c.dataset.id === selDot;
      c.setAttribute('r', ((on ? 8 : 5.5) * px).toFixed(2)); c.setAttribute('stroke-width', ((on ? 2.5 : 1.2) * px).toFixed(2));
    }
  }
  // list: [{id, name, lat, lon, v}] (v null = no full day of readings)
  function dots(list, selectedId = null) {
    dotList = list; selDot = selectedId; svg.classList.toggle('hasdots', list.length > 0);
    dotLayer.replaceChildren(...list.map(m => {
      const c = svgEl('circle', { class: 'dot' + (m.id === selectedId ? ' on' : '') + (m.v == null ? ' nodata' : ''), 'data-id': m.id, cx: X(m.lon).toFixed(2), cy: Y(m.lat).toFixed(2) });
      c.style.fill = m.v == null ? '#fff' : level(m.v).bg;
      const tt = svgEl('title'); tt.textContent = m.name + (m.v == null ? '' : ' · ' + level(m.v).word); c.append(tt);
      return c;
    }));
    const on = dotLayer.querySelector('.on'); if (on) dotLayer.append(on); // selected on top
    sizeDots();
  }
  // Frame a set of points (a city's monitors) with some room around them.
  function focusPoints(pts, minDeg = 0.08) {
    if (!pts.length) return;
    const xs = pts.map(p => X(p.lon)), ys = pts.map(p => Y(p.lat)), m = minDeg * K;
    const x0 = Math.min(...xs) - m, x1 = Math.max(...xs) + m, y0 = Math.min(...ys) - m, y1 = Math.max(...ys) + m;
    const w = Math.max(x1 - x0, (y1 - y0) * FW / FH) * 1.3;
    setView({ x: (x0 + x1) / 2 - w / 2, y: (y0 + y1) / 2 - w * FH / FW / 2, w, h: w * FH / FW });
  }
  new ResizeObserver(placeLabel).observe(svg);
  select(selected);
  return { select, paint, dots, focusPoints, zoom: () => zoomK() };
}
