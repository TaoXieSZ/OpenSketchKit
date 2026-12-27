// OpenSketchKit gallery — DOM-free helpers shared by app.js and Node tests.

const ID_ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';

export function nanoid(size = 20) {
  let out = '';
  const cryptoObj = globalThis.crypto;
  if (cryptoObj && typeof cryptoObj.getRandomValues === 'function') {
    const bytes = new Uint8Array(size);
    cryptoObj.getRandomValues(bytes);
    for (let i = 0; i < size; i += 1) out += ID_ALPHABET[bytes[i] % ID_ALPHABET.length];
  } else {
    for (let i = 0; i < size; i += 1) out += ID_ALPHABET[Math.floor(Math.random() * ID_ALPHABET.length)];
  }
  return out;
}

function makeFreshId(usedIds) {
  let id = nanoid(20);
  while (usedIds.has(id)) id = nanoid(20);
  usedIds.add(id);
  return id;
}

function hasPoints(e) {
  return Array.isArray(e.points) && e.points.length > 0;
}

// Visual bounds: line-like elements extend to x + min/max(points), others use width/height.
function visualBounds(elements) {
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (const e of elements) {
    const x = e.x ?? 0;
    const y = e.y ?? 0;
    if (hasPoints(e)) {
      let pxMin = Infinity;
      let pxMax = -Infinity;
      let pyMin = Infinity;
      let pyMax = -Infinity;
      for (const p of e.points) {
        if (p[0] < pxMin) pxMin = p[0];
        if (p[0] > pxMax) pxMax = p[0];
        if (p[1] < pyMin) pyMin = p[1];
        if (p[1] > pyMax) pyMax = p[1];
      }
      if (x + pxMin < minX) minX = x + pxMin;
      if (x + pxMax > maxX) maxX = x + pxMax;
      if (y + pyMin < minY) minY = y + pyMin;
      if (y + pyMax > maxY) maxY = y + pyMax;
    } else {
      if (x < minX) minX = x;
      if (x + (e.width ?? 0) > maxX) maxX = x + (e.width ?? 0);
      if (y < minY) minY = y;
      if (y + (e.height ?? 0) > maxY) maxY = y + (e.height ?? 0);
    }
  }
  if (!Number.isFinite(minX)) return { minX: 0, minY: 0, maxX: 0, maxY: 0, width: 0, height: 0 };
  return { minX, minY, maxX, maxY, width: maxX - minX, height: maxY - minY };
}

const round4 = (v) => Math.round(v * 10000) / 10000;

// Assign fresh globally-unique ids and remap every internal reference.
// Mutates the (already deep-cloned) array in place; never touches caller data.
function reidentify(clones, usedIds) {
  const idMap = new Map();
  const newIds = clones.map(() => makeFreshId(usedIds));
  clones.forEach((e, i) => idMap.set(e.id, newIds[i]));
  const groupMap = new Map();
  const remapGroup = (gid) => {
    if (!groupMap.has(gid)) groupMap.set(gid, makeFreshId(usedIds));
    return groupMap.get(gid);
  };
  clones.forEach((e, i) => {
    e.id = newIds[i];
    e.groupIds = Array.isArray(e.groupIds) ? e.groupIds.map(remapGroup) : [];
    if ('frameId' in e) e.frameId = idMap.has(e.frameId) ? idMap.get(e.frameId) : null;
    if ('containerId' in e) e.containerId = idMap.has(e.containerId) ? idMap.get(e.containerId) : null;
    if (Array.isArray(e.boundElements)) {
      const kept = [];
      for (const b of e.boundElements) {
        if (typeof b === 'string') {
          if (idMap.has(b)) kept.push(idMap.get(b));
        } else if (b && typeof b === 'object' && idMap.has(b.id)) {
          kept.push({ ...b, id: idMap.get(b.id) });
        }
      }
      e.boundElements = kept;
    }
    for (const key of ['startBinding', 'endBinding']) {
      const b = e[key];
      if (b && typeof b === 'object' && 'elementId' in b) {
        e[key] = idMap.has(b.elementId) ? { ...b, elementId: idMap.get(b.elementId) } : null;
      }
    }
  });
  return clones;
}

export function cloneItemElements(elements, { includeLabel = true, usedIds } = {}) {
  const source = Array.isArray(elements) ? elements : [];
  const kept = source.filter((e) => e && !e.isDeleted && (includeLabel || e.type !== 'text'));
  if (kept.length === 0) throw new Error('没有可输出的原生元素');
  const clones = kept.map((e) => JSON.parse(JSON.stringify(e)));
  reidentify(clones, usedIds instanceof Set ? usedIds : new Set());
  const bounds = visualBounds(clones);
  for (const e of clones) {
    e.x = round4((e.x ?? 0) - bounds.minX);
    e.y = round4((e.y ?? 0) - bounds.minY);
  }
  return clones;
}

export function layoutGroupsOnGrid(elementGroups, { cols, cellWidth = 280, cellHeight = 300, startX = 0, startY = 0 } = {}) {
  const groups = (Array.isArray(elementGroups) ? elementGroups : []).filter((g) => Array.isArray(g) && g.length > 0);
  const n = groups.length;
  if (n === 0) return [];
  const columns = Number.isFinite(cols) && cols > 0 ? Math.floor(cols) : Math.max(1, Math.ceil(Math.sqrt(n)));
  const usedIds = new Set();
  const out = [];
  groups.forEach((group, i) => {
    const clones = group.map((e) => JSON.parse(JSON.stringify(e)));
    reidentify(clones, usedIds);
    const bounds = visualBounds(clones);
    const col = i % columns;
    const row = Math.floor(i / columns);
    const originX = startX + col * cellWidth;
    const originY = startY + row * cellHeight;
    const dx = originX + (cellWidth - bounds.width) / 2 - bounds.minX;
    const dy = originY - bounds.minY;
    for (const e of clones) {
      e.x = round4((e.x ?? 0) + dx);
      e.y = round4((e.y ?? 0) + dy);
      out.push(e);
    }
  });
  return out;
}

export function buildClipboardPayload(elements) {
  return { type: 'excalidraw/clipboard', elements, files: {} };
}

export function buildLibraryFile(namedGroups, { created } = {}) {
  const usedIds = new Set();
  const stamp = created ?? 1790006400000;
  const libraryItems = (Array.isArray(namedGroups) ? namedGroups : []).map((entry) => {
    const elements = cloneItemElements(entry.elements, { includeLabel: true, usedIds });
    return {
      id: makeFreshId(usedIds),
      status: 'unpublished',
      created: stamp,
      name: entry.name,
      elements,
    };
  });
  return { type: 'excalidrawlib', version: 2, source: 'https://excalidraw.com', libraryItems };
}

export function buildSceneFile(elements) {
  return {
    type: 'excalidraw',
    version: 2,
    source: 'https://excalidraw.com',
    elements,
    appState: { gridSize: null, viewBackgroundColor: '#ffffff' },
    files: {},
  };
}

const xmlEscape = (s) => String(s)
  .replace(/&/g, '&amp;')
  .replace(/</g, '&lt;')
  .replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;')
  .replace(/'/g, '&apos;');

const svgNum = (v) => String(Math.round((Number(v) || 0) * 1000) / 1000);

export function elementsToSvg(elements, { padding = 16 } = {}) {
  const els = (Array.isArray(elements) ? elements : []).filter((e) => e && !e.isDeleted);
  if (els.length === 0) {
    return '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1" viewBox="0 0 1 1"></svg>';
  }
  const bounds = visualBounds(els);
  const vw = Math.max(bounds.width + padding * 2, 1);
  const vh = Math.max(bounds.height + padding * 2, 1);
  const scale = 512 / Math.max(vw, vh);
  const width = Math.max(1, Math.round(vw * scale));
  const height = Math.max(1, Math.round(vh * scale));
  const parts = [];
  for (const e of els) {
    const x = e.x ?? 0;
    const y = e.y ?? 0;
    const stroke = xmlEscape(e.strokeColor || '#1e1e1e');
    const opacity = svgNum((e.opacity ?? 100) / 100);
    const common = `stroke="${stroke}" stroke-width="${svgNum(e.strokeWidth ?? 2)}" opacity="${opacity}" stroke-linecap="round" stroke-linejoin="round"`;
    const dash = e.strokeStyle === 'dashed' ? ' stroke-dasharray="6 4"'
      : e.strokeStyle === 'dotted' ? ' stroke-dasharray="2 4"' : '';
    const bg = e.backgroundColor && e.backgroundColor !== 'transparent' ? e.backgroundColor : null;
    if (hasPoints(e) && (e.type === 'line' || e.type === 'arrow' || e.type === 'freedraw' || e.type === 'draw')) {
      const pts = e.points.map((p) => `${svgNum(x + p[0])},${svgNum(y + p[1])}`).join(' ');
      if (bg && e.points.length >= 3) {
        parts.push(`<polygon points="${pts}" fill="${xmlEscape(bg)}" ${common}${dash}/>`);
      } else {
        parts.push(`<polyline points="${pts}" fill="none" ${common}${dash}/>`);
      }
    } else if (e.type === 'rectangle') {
      parts.push(`<rect x="${svgNum(x)}" y="${svgNum(y)}" width="${svgNum(e.width ?? 0)}" height="${svgNum(e.height ?? 0)}" fill="${bg ? xmlEscape(bg) : 'none'}" ${common}${dash}/>`);
    } else if (e.type === 'ellipse') {
      const rx = (e.width ?? 0) / 2;
      const ry = (e.height ?? 0) / 2;
      parts.push(`<ellipse cx="${svgNum(x + rx)}" cy="${svgNum(y + ry)}" rx="${svgNum(rx)}" ry="${svgNum(ry)}" fill="${bg ? xmlEscape(bg) : 'none'}" ${common}${dash}/>`);
    } else if (e.type === 'text') {
      const fontSize = e.fontSize || 16;
      const lineHeight = e.lineHeight || 1.25;
      const renderedText = typeof e.text === 'string' && e.text.length > 0 ? e.text : (e.originalText || '');
      const lines = String(renderedText).split('\n');
      const align = e.textAlign || 'left';
      const boxW = e.width ?? 0;
      const anchorX = align === 'center' ? x + boxW / 2 : align === 'right' ? x + boxW : x;
      const anchor = align === 'center' ? 'middle' : align === 'right' ? 'end' : 'start';
      const tspans = lines.map((ln, i) => `<tspan x="${svgNum(anchorX)}" dy="${i === 0 ? '0.85em' : `${svgNum(lineHeight)}em`}">${xmlEscape(ln)}</tspan>`).join('');
      parts.push(`<text x="${svgNum(anchorX)}" y="${svgNum(y)}" text-anchor="${anchor}" font-size="${svgNum(fontSize)}" fill="${stroke}" stroke="none" font-family="system-ui, -apple-system, sans-serif" opacity="${opacity}">${tspans}</text>`);
    }
  }
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${svgNum(bounds.minX - padding)} ${svgNum(bounds.minY - padding)} ${svgNum(vw)} ${svgNum(vh)}" width="${width}" height="${height}">${parts.join('')}</svg>`;
}

export function filterAndRankItems(items, { query = '', collection = '', style = '', category = '', variant = '' } = {}) {
  const list = Array.isArray(items) ? items : [];
  const q = String(query || '').trim().toLowerCase();
  const tokens = q ? q.split(/\s+/) : [];
  const collectionOrder = new Map();
  for (const it of list) {
    if (!collectionOrder.has(it.collection)) collectionOrder.set(it.collection, collectionOrder.size);
  }
  const filtered = list.filter((it) => {
    if (collection && it.collection !== collection) return false;
    if (style && it.style !== style) return false;
    if (category && it.category !== category) return false;
    if (variant && it.variant !== variant) return false;
    if (tokens.length === 0) return true;
    const haystack = [it.search || '', it.name || '', it.title || '', ...(it.aliases || [])].join(' ').toLowerCase();
    return tokens.every((t) => haystack.includes(t));
  });
  if (!q) return filtered;
  const tierOf = (it) => {
    const name = String(it.name || '').toLowerCase();
    const aliases = (it.aliases || []).map((a) => String(a).toLowerCase());
    if (name === q || aliases.includes(q)) return 0;
    if (name.startsWith(q) || aliases.some((a) => a.startsWith(q))) return 1;
    if (name.includes(q) || String(it.title || '').toLowerCase().includes(q)) return 2;
    return 3;
  };
  return filtered.sort((a, b) => {
    const ta = tierOf(a);
    const tb = tierOf(b);
    if (ta !== tb) return ta - tb;
    const ca = collectionOrder.get(a.collection) ?? 0;
    const cb = collectionOrder.get(b.collection) ?? 0;
    if (ca !== cb) return ca - cb;
    const cmp = String(a.name || '').localeCompare(String(b.name || ''), 'zh-Hans-CN');
    if (cmp !== 0) return cmp;
    return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
  });
}