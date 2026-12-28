import test from 'node:test';
import assert from 'node:assert/strict';
import {
  nanoid,
  cloneItemElements,
  layoutGroupsOnGrid,
  buildClipboardPayload,
  buildLibraryFile,
  buildSceneFile,
  elementsToSvg,
  filterAndRankItems,
} from './lib.mjs';

const rect = (over = {}) => ({
  id: 'r1', type: 'rectangle', x: 0, y: 0, width: 100, height: 60,
  strokeColor: '#1e1e1e', backgroundColor: 'transparent', strokeWidth: 2,
  strokeStyle: 'solid', opacity: 100, groupIds: [], isDeleted: false, ...over,
});
const line = (over = {}) => ({
  id: 'l1', type: 'line', x: 0, y: 0, width: 50, height: 50,
  points: [[0, 0], [50, 50]], strokeColor: '#1e1e1e', backgroundColor: 'transparent',
  strokeWidth: 2, strokeStyle: 'solid', opacity: 100, groupIds: [], isDeleted: false, ...over,
});
const text = (over = {}) => ({
  id: 't1', type: 'text', x: 0, y: 70, width: 40, height: 16,
  text: 'CVM', originalText: 'CVM', fontSize: 13, lineHeight: 1.25,
  strokeColor: '#292d2e', opacity: 100, groupIds: [], isDeleted: false, ...over,
});
const snapshot = (v) => JSON.stringify(v);
const visualMin = (els) => {
  let minX = Infinity;
  let minY = Infinity;
  for (const e of els) {
    if (Array.isArray(e.points) && e.points.length) {
      for (const p of e.points) {
        minX = Math.min(minX, e.x + p[0]);
        minY = Math.min(minY, e.y + p[1]);
      }
    } else {
      minX = Math.min(minX, e.x);
      minY = Math.min(minY, e.y);
    }
  }
  return { minX, minY };
};

test('nanoid: default length 20, alphanumeric, custom size, unique', () => {
  const id = nanoid();
  assert.equal(id.length, 20);
  assert.match(id, /^[A-Za-z0-9]{20}$/);
  assert.equal(nanoid(8).length, 8);
  const seen = new Set();
  for (let i = 0; i < 2000; i += 1) {
    const v = nanoid();
    assert.ok(!seen.has(v), 'collision');
    seen.add(v);
  }
});

test('cloneItemElements: rebases using negative line points offsets', () => {
  const input = [
    line({ id: 'neg', x: 100, y: 50, points: [[-20, -10], [30, 40]] }),
    rect({ id: 'box', x: 110, y: 60, width: 10, height: 10 }),
  ];
  const out = cloneItemElements(input);
  const neg = out.find((e) => e.type === 'line');
  const box = out.find((e) => e.type === 'rectangle');
  // visual minX = 100 + (-20) = 80, minY = 50 + (-10) = 40
  assert.equal(neg.x, 20);
  assert.equal(neg.y, 10);
  assert.equal(box.x, 30);
  assert.equal(box.y, 20);
  const { minX, minY } = visualMin(out);
  assert.ok(Math.abs(minX) < 1e-9, `visual minX should be ~0, got ${minX}`);
  assert.ok(Math.abs(minY) < 1e-9, `visual minY should be ~0, got ${minY}`);
  assert.deepEqual(neg.points, [[-20, -10], [30, 40]], 'points stay relative');
});

test('cloneItemElements: label filtering and empty-result error', () => {
  const input = [rect(), text()];
  assert.equal(cloneItemElements(input).length, 2);
  const noLabel = cloneItemElements(input, { includeLabel: false });
  assert.equal(noLabel.length, 1);
  assert.equal(noLabel[0].type, 'rectangle');
  assert.throws(() => cloneItemElements([text()], { includeLabel: false }), /没有可输出的原生元素/);
  assert.throws(() => cloneItemElements([]), /没有可输出的原生元素/);
  assert.throws(() => cloneItemElements([rect({ isDeleted: true })]), /没有可输出的原生元素/);
});

test('cloneItemElements: drops isDeleted, never mutates input', () => {
  const input = [rect(), rect({ id: 'dead', isDeleted: true }), text()];
  const before = snapshot(input);
  const out = cloneItemElements(input);
  assert.equal(out.length, 2);
  assert.ok(out.every((e) => !e.isDeleted));
  assert.equal(snapshot(input), before);
  out[0].x = 9999;
  out[0].groupIds.push('mutated');
  assert.equal(snapshot(input), before);
});

test('cloneItemElements: fresh unique ids even for duplicate input ids and repeated clones', () => {
  const input = [rect({ id: 'dup' }), line({ id: 'dup' }), text({ id: 'dup' })];
  const a = cloneItemElements(input);
  const b = cloneItemElements(input);
  const idsA = a.map((e) => e.id);
  const idsB = b.map((e) => e.id);
  assert.equal(new Set(idsA).size, 3);
  assert.equal(new Set(idsB).size, 3);
  assert.ok(idsA.every((id) => /^[A-Za-z0-9]{20}$/.test(id)));
  assert.ok(idsA.every((id) => !idsB.includes(id)), 'two clones must not share ids');
});

test('cloneItemElements: groupIds mapped consistently within clone, distinct across clones', () => {
  const input = [
    rect({ id: 'a', groupIds: ['g1', 'g2'] }),
    line({ id: 'b', groupIds: ['g1'] }),
    text({ id: 'c', groupIds: [] }),
  ];
  const out = cloneItemElements(input);
  const [a, b, c] = out;
  assert.equal(a.groupIds.length, 2);
  assert.equal(a.groupIds[0], b.groupIds[0], 'same old group -> same new group within clone');
  assert.notEqual(a.groupIds[0], 'g1');
  assert.notEqual(a.groupIds[0], a.groupIds[1]);
  assert.deepEqual(c.groupIds, []);
  const other = cloneItemElements(input);
  assert.notEqual(other[0].groupIds[0], a.groupIds[0], 'distinct group ids across clones');
  const allIds = new Set([...out.map((e) => e.id), ...a.groupIds, ...b.groupIds]);
  assert.equal(allIds.size, 3 + 2, 'group ids must not collide with element ids');
});

test('cloneItemElements: remaps frameId, containerId, boundElements, bindings', () => {
  const input = [
    rect({ id: 'frame' }),
    rect({ id: 'container' }),
    text({
      id: 'label',
      frameId: 'frame',
      containerId: 'container',
      boundElements: [{ id: 'arrow1', type: 'arrow' }, { id: 'outside', type: 'arrow' }],
    }),
    line({
      id: 'arrow1',
      frameId: 'missing-frame',
      containerId: 'missing-container',
      boundElements: ['label', 'ghost'],
      startBinding: { elementId: 'container', focus: 0.1, gap: 2 },
      endBinding: { elementId: 'ghost', focus: 0, gap: 1 },
    }),
  ];
  const out = cloneItemElements(input);
  const byType = out;
  const frame = byType[0];
  const label = byType[2];
  const arrow = byType[3];
  assert.equal(label.frameId, frame.id);
  assert.equal(label.containerId, byType[1].id);
  assert.deepEqual(label.boundElements, [{ id: arrow.id, type: 'arrow' }]);
  assert.equal(arrow.frameId, null);
  assert.equal(arrow.containerId, null);
  assert.deepEqual(arrow.boundElements, [label.id]);
  assert.equal(arrow.startBinding.elementId, byType[1].id);
  assert.equal(arrow.startBinding.focus, 0.1);
  assert.equal(arrow.endBinding, null);
});

test('layoutGroupsOnGrid: placement math with startX/startY and explicit cols', () => {
  const g0 = [rect({ id: 'same', x: 100, y: 100, width: 100, height: 50 })];
  const g1 = [rect({ id: 'same', x: 0, y: 0, width: 100, height: 50 })];
  const out = layoutGroupsOnGrid([g0, g1], { cols: 2, cellWidth: 280, cellHeight: 300, startX: 10, startY: 20 });
  assert.equal(out.length, 2);
  // group0: origin (10,20); centered dx = 10 + (280-100)/2 - 100 = 0 -> x=100; dy = 20-100 -> y=20
  assert.equal(out[0].x, 100);
  assert.equal(out[0].y, 20);
  // group1: origin (290,20); dx = 290 + 90 - 0 = 380; dy = 20
  assert.equal(out[1].x, 380);
  assert.equal(out[1].y, 20);
  assert.notEqual(out[0].id, out[1].id, 'shared input ids must become unique output ids');
});

test('layoutGroupsOnGrid: default cols = ceil(sqrt(n)), row math', () => {
  const groups = Array.from({ length: 5 }, (_, i) => [rect({ id: `r${i}`, x: 0, y: 0, width: 100, height: 50 })]);
  const out = layoutGroupsOnGrid(groups, { startX: 0, startY: 0 });
  // cols = ceil(sqrt(5)) = 3 -> group index 3 sits at col 0, row 1
  assert.equal(out[3].y, 300);
  assert.equal(out[3].x, 90); // (280-100)/2
  assert.equal(out[4].x, 280 + 90);
  assert.equal(out[4].y, 300);
  assert.equal(new Set(out.map((e) => e.id)).size, 5);
});

test('layoutGroupsOnGrid: centers using visual bbox of negative points', () => {
  const g = [line({ x: 100, y: 100, points: [[-20, -10], [30, 40]] })];
  const out = layoutGroupsOnGrid([g], { cols: 1, cellWidth: 280, cellHeight: 300 });
  // visual bbox: minX 80, maxX 130 -> width 50; dx = 0 + (280-50)/2 - 80 = 35
  assert.equal(out[0].x, 135);
  // visual minY 90 -> dy = -90 -> y = 10
  assert.equal(out[0].y, 10);
  const { minX, minY } = visualMin(out);
  assert.equal(minX, 115); // (280-50)/2
  assert.equal(minY, 0);
});

test('layoutGroupsOnGrid: groupIds preserved per group, boundaries kept, input untouched', () => {
  const g0 = [rect({ id: 'x', groupIds: ['shared'] }), line({ id: 'y', groupIds: ['shared'] })];
  const g1 = [rect({ id: 'x', groupIds: ['shared'] })];
  const before = snapshot([g0, g1]);
  const out = layoutGroupsOnGrid([g0, g1], { cols: 2 });
  assert.equal(snapshot([g0, g1]), before);
  assert.equal(out[0].groupIds[0], out[1].groupIds[0], 'within group consistent');
  assert.notEqual(out[0].groupIds[0], out[2].groupIds[0], 'across groups distinct');
  assert.equal(new Set(out.map((e) => e.id)).size, 3);
  assert.deepEqual(layoutGroupsOnGrid([]), []);
});

test('buildClipboardPayload: exact clipboard shape', () => {
  const els = [rect()];
  const payload = buildClipboardPayload(els);
  assert.deepEqual(payload, { type: 'excalidraw/clipboard', elements: els, files: {} });
});

test('buildLibraryFile: shape, unique ids across items, created, labels preserved', () => {
  const els = [rect({ id: 'dup' }), text({ id: 'dup' })];
  const file = buildLibraryFile([
    { name: '图标 A', elements: els },
    { name: '图标 B', elements: els },
  ], { created: 1234567890 });
  assert.equal(file.type, 'excalidrawlib');
  assert.equal(file.version, 2);
  assert.equal(file.source, 'https://excalidraw.com');
  assert.equal(file.libraryItems.length, 2);
  const [a, b] = file.libraryItems;
  assert.equal(a.name, '图标 A');
  assert.equal(a.status, 'unpublished');
  assert.equal(a.created, 1234567890);
  assert.equal(b.created, 1234567890);
  assert.notEqual(a.id, b.id);
  const allIds = [...a.elements, ...b.elements].map((e) => e.id);
  assert.equal(new Set(allIds).size, 4, 'element ids globally unique across libraryItems');
  assert.ok(a.elements.some((e) => e.type === 'text'), 'labels preserved');
  const dflt = buildLibraryFile([{ name: 'x', elements: [rect()] }]);
  assert.equal(dflt.libraryItems[0].created, 1790006400000);
});

test('buildSceneFile: exact scene shape', () => {
  const els = [rect()];
  const scene = buildSceneFile(els);
  assert.deepEqual(scene, {
    type: 'excalidraw',
    version: 2,
    source: 'https://excalidraw.com',
    elements: els,
    appState: { gridSize: null, viewBackgroundColor: '#ffffff' },
    files: {},
  });
});

test('elementsToSvg: standalone svg with viewBox padding and ~512 max dimension', () => {
  const svg = elementsToSvg([rect({ x: 0, y: 0, width: 100, height: 50 })], { padding: 16 });
  assert.ok(svg.startsWith('<svg xmlns="http://www.w3.org/2000/svg"'));
  assert.ok(svg.endsWith('</svg>'));
  assert.ok(svg.includes('viewBox="-16 -16 132 82"'), svg);
  const w = Number(svg.match(/width="(\d+)"/)[1]);
  const h = Number(svg.match(/height="(\d+)"/)[1]);
  assert.equal(Math.max(w, h), 512);
  assert.ok(Math.abs(w / h - 132 / 82) < 0.02);
  assert.ok(svg.includes('<rect x="0" y="0" width="100" height="50"'));
  assert.ok(svg.includes('fill="none"'));
  assert.ok(svg.includes('stroke-linecap="round"'));
});

test('elementsToSvg: polyline vs polygon, dash styles, opacity', () => {
  const open = elementsToSvg([line({ points: [[0, 0], [10, 10]], backgroundColor: '#aabbcc' })]);
  assert.ok(open.includes('<polyline'), '2 points stays polyline even with bg');
  const closed = elementsToSvg([line({ points: [[0, 0], [10, 0], [5, 10]], backgroundColor: '#aabbcc', strokeStyle: 'dashed', opacity: 48 })]);
  assert.ok(closed.includes('<polygon'));
  assert.ok(closed.includes('fill="#aabbcc"'));
  assert.ok(closed.includes('stroke-dasharray="6 4"'));
  assert.ok(closed.includes('opacity="0.48"'));
  const dotted = elementsToSvg([line({ strokeStyle: 'dotted' })]);
  assert.ok(dotted.includes('stroke-dasharray="2 4"'));
  assert.ok(dotted.includes('points="0,0 50,50"'));
});

test('elementsToSvg: ellipse and multi-line text with tspans', () => {
  const svg = elementsToSvg([
    { id: 'e', type: 'ellipse', x: 10, y: 20, width: 40, height: 30, strokeColor: '#333', opacity: 100, isDeleted: false },
    text({ x: 5, y: 80, text: '第一行\n第二行', originalText: '第一行\n第二行', fontSize: 14 }),
  ]);
  assert.ok(svg.includes('<ellipse cx="30" cy="35" rx="20" ry="15"'));
  assert.ok(svg.includes('<text x="5" y="80" text-anchor="start" font-size="14"'));
  assert.ok(svg.includes('font-family="system-ui, -apple-system, sans-serif"'));
  assert.ok(svg.includes('<tspan x="5" dy="0.85em">第一行</tspan>'));
  assert.ok(svg.includes('<tspan x="5" dy="1.25em">第二行</tspan>'));
  assert.ok(svg.includes('stroke="none"'));
});

test('elementsToSvg: XML escaping, isDeleted skipped, empty list valid', () => {
  const svg = elementsToSvg([
    text({ text: '<a> & "b" \'c\'', originalText: '<a> & "b" \'c\'' }),
    rect({ id: 'gone', isDeleted: true }),
  ]);
  assert.ok(svg.includes('&lt;a&gt; &amp; &quot;b&quot; &apos;c&apos;'));
  assert.ok(!svg.includes('<a>'));
  assert.ok(!svg.includes('<rect'), 'deleted element skipped');
  const empty = elementsToSvg([]);
  assert.ok(empty.startsWith('<svg'));
  assert.ok(empty.endsWith('</svg>'));
  assert.ok(empty.includes('xmlns="http://www.w3.org/2000/svg"'));
  const allDeleted = elementsToSvg([rect({ isDeleted: true })]);
  assert.ok(allDeleted.includes('width="1"'));
});

const mkItem = (over) => ({
  id: 'x', name: '', title: '', aliases: [], tags: [],
  collection: 'tencent-cloud-all', style: 'tencent-outline', category: 'compute-container',
  variant: 'blue', preview: '', library: '', itemId: '', sourceNote: '', sourceUrl: '', search: '',
  ...over,
});
const FIXTURES = [
  mkItem({ id: 'a', name: '容器服务 TKE', title: '容器服务 TKE — Kubernetes', aliases: ['TKE', 'Kubernetes'], search: '容器服务 tke tke kubernetes 计算与容器 compute-container' }),
  mkItem({ id: 'b', name: '容器镜像服务', title: '容器镜像服务 TCR', aliases: ['TCR'], variant: 'mono', search: '容器镜像服务 tcr 计算与容器 compute-container' }),
  mkItem({ id: 'c', name: 'Redis', title: '云数据库 Redis', aliases: ['缓存'], category: 'database', search: 'redis 云数据库 redis 缓存 数据库 database' }),
  mkItem({ id: 'd', name: 'TKE Stack', title: 'TKE Stack', collection: 'tencent-pencil-v2', style: 'pencil-v2', variant: 'default', search: 'tke stack 计算与容器 compute-container' }),
  mkItem({ id: 'e', name: '塞尔达传说', title: '塞尔达传说 · 旷野之息', aliases: ['Zelda', '旷野之息'], collection: 'switch-classics', style: 'pencil-brand', category: 'games', variant: 'default', search: '塞尔达传说 zelda 旷野之息 游戏 games' }),
  mkItem({ id: 'f', name: 'TKE Pro', title: 'TKE Pro', aliases: [], search: 'tke pro 计算与容器 compute-container' }),
];

test('filterAndRankItems: Chinese query and multi-token AND', () => {
  const zh = filterAndRankItems(FIXTURES, { query: '容器' });
  // name-prefix matches (a, b) rank above haystack-only matches (d, f via 计算与容器)
  assert.deepEqual(zh.slice(0, 2).map((i) => i.id).sort(), ['a', 'b']);
  assert.deepEqual(zh.map((i) => i.id).sort(), ['a', 'b', 'd', 'f']);
  const and = filterAndRankItems(FIXTURES, { query: 'redis 缓存' });
  assert.deepEqual(and.map((i) => i.id), ['c']);
  const noOverlap = filterAndRankItems(FIXTURES, { query: 'tke zelda' });
  assert.deepEqual(noOverlap, []);
  const none = filterAndRankItems(FIXTURES, { query: '不存在的东西' });
  assert.deepEqual(none, []);
});

test('filterAndRankItems: exact alias match outranks prefix/substring matches', () => {
  // tier 0: a (alias "TKE" exact). tier 1: f and d (name prefix), ordered by collection order.
  const out = filterAndRankItems(FIXTURES, { query: 'tke' });
  assert.deepEqual(out.map((i) => i.id), ['a', 'f', 'd']);
  const upper = filterAndRankItems(FIXTURES, { query: '  TKE  ' });
  assert.deepEqual(upper.map((i) => i.id), ['a', 'f', 'd']);
  const zelda = filterAndRankItems(FIXTURES, { query: 'zelda' });
  assert.deepEqual(zelda.map((i) => i.id), ['e']);
});

test('filterAndRankItems: facet filters incl. blue/mono variants', () => {
  assert.deepEqual(filterAndRankItems(FIXTURES, { variant: 'blue' }).map((i) => i.id).sort(), ['a', 'c', 'f']);
  assert.deepEqual(filterAndRankItems(FIXTURES, { variant: 'mono' }).map((i) => i.id), ['b']);
  assert.deepEqual(filterAndRankItems(FIXTURES, { variant: 'default' }).map((i) => i.id).sort(), ['d', 'e']);
  assert.equal(filterAndRankItems(FIXTURES, { variant: '' }).length, FIXTURES.length, 'empty variant must not hide mono');
  assert.deepEqual(filterAndRankItems(FIXTURES, { collection: 'switch-classics' }).map((i) => i.id), ['e']);
  assert.deepEqual(filterAndRankItems(FIXTURES, { style: 'pencil-brand' }).map((i) => i.id), ['e']);
  assert.deepEqual(filterAndRankItems(FIXTURES, { category: 'games' }).map((i) => i.id), ['e']);
  assert.deepEqual(filterAndRankItems(FIXTURES, { collection: 'tencent-cloud-all', variant: 'mono' }).map((i) => i.id), ['b']);
});

test('filterAndRankItems: no query keeps input order, never mutates input', () => {
  const before = snapshot(FIXTURES);
  const out = filterAndRankItems(FIXTURES, {});
  assert.notEqual(out, FIXTURES);
  assert.deepEqual(out.map((i) => i.id), FIXTURES.map((i) => i.id));
  filterAndRankItems(FIXTURES, { query: 'tke' });
  assert.equal(snapshot(FIXTURES), before);
});

test('filterAndRankItems: haystack falls back to name/title/aliases when search empty', () => {
  const bare = [mkItem({ id: 'z', name: '负载均衡 CLB', title: 'CLB', aliases: ['Load Balancer'], search: '' })];
  assert.deepEqual(filterAndRankItems(bare, { query: 'clb' }).map((i) => i.id), ['z']);
  assert.deepEqual(filterAndRankItems(bare, { query: 'load balancer' }).map((i) => i.id), ['z']);
});

test('elementsToSvg: prefers rendered wrapped text over unwrapped originalText', () => {
  const svg = elementsToSvg([{
    id: 't-wrap', type: 'text', x: -34, y: 208, width: 260, height: 35,
    fontSize: 14, textAlign: 'center', originalText: 'Elasticsearch Service', text: 'Elasticsearch \nService', strokeColor: '#0052d9',
  }]);
  assert.ok(svg.includes('<tspan x="96" dy="0.85em">Elasticsearch </tspan>'), svg);
  assert.ok(svg.includes('<tspan x="96" dy="1.25em">Service</tspan>'), svg);
  assert.ok(!svg.includes('>Elasticsearch Service</tspan>'));
});

test('elementsToSvg: textAlign maps to text-anchor and centered/right anchor X', () => {
  const mk = (align, id) => ({ id, type: 'text', x: 10, y: 20, width: 160, height: 27.5, fontSize: 22, textAlign: align, originalText: '第一行\n第二行', strokeColor: '#111' });
  const svg = elementsToSvg([mk('center', 'c'), mk('right', 'r'), mk('left', 'l')]);
  assert.ok(svg.includes('x="90" y="20" text-anchor="middle"'));
  assert.ok(svg.includes('x="170" y="20" text-anchor="end"'));
  assert.ok(svg.includes('x="10" y="20" text-anchor="start"'));
  assert.equal((svg.match(/<tspan /g) || []).length, 6);
});

test('elementsToSvg: arrow and freedraw render as polyline paths', () => {
  const arrow = { id: 'a1', type: 'arrow', x: 10, y: 10, width: 50, height: 20, points: [[0, 0], [50, 20]], strokeColor: '#111111' };
  const free = { id: 'f1', type: 'freedraw', x: 0, y: 0, width: 10, height: 10, points: [[0, 0], [5, 5], [10, 0]], strokeColor: '#222222' };
  const svg = elementsToSvg([arrow, free]);
  assert.equal((svg.match(/<polyline /g) || []).length, 2);
  assert.ok(svg.includes('10,10 60,30'));
});