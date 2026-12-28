import {
  cloneItemElements,
  layoutGroupsOnGrid,
  buildClipboardPayload,
  buildLibraryFile,
  buildSceneFile,
  elementsToSvg,
  filterAndRankItems,
} from './lib.mjs';

const PAGE_SIZE = 60;
const CONFIRM_THRESHOLD = 300;
const VARIANT_LABEL = { blue: '蓝', mono: '黑白', default: '铅笔' };

const $ = (id) => document.getElementById(id);
const grid = $('grid');
const sentinel = $('sentinel');
const loadMoreBtn = $('load-more');
const emptyState = $('empty-state');
const bootError = $('boot-error');
const resultCount = $('result-count');
const searchInput = $('search-input');
const searchClear = $('search-clear');
const chipsWrap = $('quick-chips');
const themeToggle = $('theme-toggle');
const selectionBar = $('selection-bar');
const selectionCount = $('selection-count');
const selectionThumbs = $('selection-thumbs');
const modalBackdrop = $('modal-backdrop');
const detailModal = $('detail-modal');
const fallbackBackdrop = $('copy-fallback-backdrop');
const fallbackText = $('copy-fallback-text');
const toastsWrap = $('toasts');

const selects = {
  collection: $('filter-collection'),
  style: $('filter-style'),
  category: $('filter-category'),
  variant: $('filter-variant'),
};

const state = {
  items: [],
  itemById: new Map(),
  meta: { collections: [], styles: [], categories: [] },
  labelById: { collection: new Map(), style: new Map(), category: new Map() },
  collectionById: new Map(),
  filtered: [],
  visibleCount: PAGE_SIZE,
  query: '',
  collection: '',
  style: '',
  category: '',
  variant: '',
  selected: new Set(),
  assetBase: new URL('.', document.baseURI),
  modalItem: null,
};

const cardEls = new Map();
const libraryCache = new Map();
let lastFocused = null;
let urlTimer = null;

/* ---------- small helpers ---------- */

const esc = (s) => String(s ?? '')
  .replace(/&/g, '&amp;')
  .replace(/</g, '&lt;')
  .replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;')
  .replace(/'/g, '&#39;');

const safeId = (item) => item.id.replace(/[^A-Za-z0-9_-]+/g, '-');

function toast(message, kind = 'success') {
  const el = document.createElement('div');
  el.className = `toast toast-${kind}`;
  el.textContent = message;
  toastsWrap.appendChild(el);
  setTimeout(() => {
    el.classList.add('out');
    setTimeout(() => el.remove(), 350);
  }, 3500);
}

function fileProtocolHint() {
  return location.protocol === 'file:'
    ? '\n浏览器禁止 file:// 页面读取本地文件。请在仓库目录运行 python3 -m http.server 8000 -d _site 后访问 http://localhost:8000 ，或改用 GitHub Pages 地址。'
    : '';
}

function friendlyError(err) {
  return (err && err.message ? err.message : '操作失败') + fileProtocolHint();
}

let lastBusyTrigger = null;

async function withBusy(btn, fn) {
  if (!btn || btn.disabled) return;
  lastBusyTrigger = btn;
  const prevText = btn.textContent;
  btn.disabled = true;
  btn.setAttribute('aria-busy', 'true');
  btn.textContent = '处理中…';
  try {
    await fn();
  } catch (err) {
    toast(friendlyError(err), 'error');
  } finally {
    btn.disabled = false;
    btn.removeAttribute('aria-busy');
    btn.textContent = prevText;
  }
}

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function downloadJson(obj, filename) {
  downloadBlob(new Blob([JSON.stringify(obj, null, 2)], { type: 'application/json' }), filename);
}

function getIncludeLabel() {
  try {
    const v = localStorage.getItem('osk-include-label');
    return v === null ? true : v === '1';
  } catch {
    return true;
  }
}

function setIncludeLabel(v) {
  try { localStorage.setItem('osk-include-label', v ? '1' : '0'); } catch { /* ignore */ }
}

/* ---------- theme ---------- */

function updateThemeButton() {
  const dark = document.documentElement.dataset.theme === 'dark';
  themeToggle.textContent = dark ? '浅色' : '深色';
  themeToggle.setAttribute('aria-label', dark ? '切换到浅色主题' : '切换到深色主题');
}

function toggleTheme() {
  const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem('osk-theme', next); } catch { /* ignore */ }
  updateThemeButton();
}

/* ---------- catalog & lazy library loading ---------- */

async function loadCatalog() {
  let res = await fetch(new URL('catalog/icons.json', document.baseURI));
  if (!res.ok) res = await fetch(new URL('../catalog/icons.json', document.baseURI));
  if (!res.ok) throw new Error(`目录加载失败（HTTP ${res.status}）`);
  // preview/library paths are site-root-relative; icons.json sits one level down in catalog/.
  state.assetBase = new URL('..', res.url);
  return res.json();
}

function loadLibrary(item) {
  const href = new URL(item.library, state.assetBase).href;
  if (!libraryCache.has(href)) {
    const promise = fetch(href)
      .then((res) => {
        if (!res.ok) throw new Error(`素材库加载失败（HTTP ${res.status}）：${item.library}`);
        return res.json();
      })
      .catch((err) => {
        libraryCache.delete(href);
        throw err;
      });
    libraryCache.set(href, promise);
  }
  return libraryCache.get(href);
}

async function resolveItemElements(item, { includeLabel = true } = {}) {
  const lib = await loadLibrary(item);
  const entries = Array.isArray(lib.libraryItems) ? lib.libraryItems : [];
  const found = entries.find((i) => i.id === item.itemId) || entries.find((i) => i.name === item.title);
  if (!found) throw new Error(`在素材库中找不到「${item.name}」对应的条目`);
  return cloneItemElements(found.elements, { includeLabel });
}

function selectedItems() {
  return [...state.selected].map((id) => state.itemById.get(id)).filter(Boolean);
}

/* ---------- clipboard ---------- */

let fallbackReturnFocus = null;

function openCopyFallback(text) {
  const active = document.activeElement;
  const validActive = active && active !== document.body && document.contains(active) ? active : null;
  if (!modalBackdrop.hidden) {
    const inDetail = (el) => el && detailModal.contains(el) ? el : null;
    fallbackReturnFocus = inDetail(validActive) || inDetail(lastBusyTrigger)
      || detailModal.querySelector('#m-copy:not([disabled])')
      || detailModal.querySelector('button:not([disabled])')
      || null;
  } else {
    fallbackReturnFocus = validActive || lastBusyTrigger || null;
  }
  fallbackText.value = text;
  fallbackBackdrop.hidden = false;
  document.body.classList.add('modal-open');
  fallbackText.focus();
  fallbackText.select();
}

function closeCopyFallback() {
  fallbackBackdrop.hidden = true;
  if (modalBackdrop.hidden) document.body.classList.remove('modal-open');
  const usable = (el) => el && document.contains(el) && !el.disabled
    && (modalBackdrop.hidden || detailModal.contains(el));
  if (usable(fallbackReturnFocus)) {
    fallbackReturnFocus.focus();
  } else if (!modalBackdrop.hidden) {
    const detailBtn = detailModal.querySelector('#m-copy:not([disabled])')
      || detailModal.querySelector('button:not([disabled])');
    if (detailBtn) detailBtn.focus();
  } else if (usable(lastBusyTrigger)) {
    lastBusyTrigger.focus();
  }
  fallbackReturnFocus = null;
}

async function copyText(text) {
  if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch { /* fall through to legacy path */ }
  }
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.setAttribute('readonly', '');
  ta.style.position = 'fixed';
  ta.style.left = '-9999px';
  ta.style.top = '0';
  document.body.appendChild(ta);
  ta.select();
  ta.setSelectionRange(0, text.length);
  let ok = false;
  try { ok = document.execCommand('copy'); } catch { ok = false; }
  ta.remove();
  if (ok) return true;
  openCopyFallback(text);
  return false;
}

async function copyElements(elements, { openWindow = null, openRequested = false } = {}) {
  let navigated = false;
  const closeUnusedWindow = () => {
    if (openWindow && !navigated) {
      try { if (!openWindow.closed) openWindow.close(); } catch { /* ignore */ }
    }
  };
  try {
    const payload = buildClipboardPayload(elements);
    const ok = await copyText(JSON.stringify(payload));
    if (!ok) {
      closeUnusedWindow();
      return false;
    }
    if (openWindow) {
      try {
        openWindow.location.replace('https://excalidraw.com');
        navigated = true;
        toast(`已复制 ${elements.length} 个原生元素，到 Excalidraw 按 ⌘V / Ctrl+V 粘贴`);
      } catch {
        closeUnusedWindow();
        toast(`已复制 ${elements.length} 个原生元素；新标签页跳转失败，请手动打开 excalidraw.com 后按 ⌘V / Ctrl+V`, 'error');
      }
      return true;
    }
    if (openRequested) {
      toast(`已复制 ${elements.length} 个原生元素；浏览器拦截了新标签页，请手动打开 excalidraw.com 后按 ⌘V / Ctrl+V`, 'error');
    } else {
      toast(`已复制 ${elements.length} 个原生元素，到 Excalidraw 按 ⌘V / Ctrl+V 粘贴`);
    }
    return true;
  } catch (err) {
    closeUnusedWindow();
    throw err;
  }
}

/* ---------- URL state ---------- */

function syncUrl() {
  const params = new URLSearchParams();
  if (state.query) params.set('q', state.query);
  if (state.collection) params.set('collection', state.collection);
  if (state.style) params.set('style', state.style);
  if (state.category) params.set('category', state.category);
  if (state.variant) params.set('variant', state.variant);
  if (state.modalItem) params.set('icon', state.modalItem.id);
  if (state.selected.size > 0) params.set('icons', [...state.selected].join(','));
  const url = new URL(location.href);
  url.search = params.toString();
  try { history.replaceState(null, '', url); } catch { /* file:// or sandboxed context */ }
}

function scheduleUrlSync() {
  clearTimeout(urlTimer);
  urlTimer = setTimeout(syncUrl, 150);
}

function readUrlState() {
  const params = new URLSearchParams(location.search);
  state.query = params.get('q') || '';
  state.collection = params.get('collection') || '';
  state.style = params.get('style') || '';
  state.category = params.get('category') || '';
  state.variant = params.get('variant') || '';
  searchInput.value = state.query;
  searchClear.hidden = !state.query;
  for (const [key, sel] of Object.entries(selects)) {
    sel.value = state[key];
    if (sel.value !== state[key]) {
      state[key] = '';
      sel.value = '';
    }
  }
  const icons = (params.get('icons') || '').split(',').filter((id) => state.itemById.has(id));
  state.selected = new Set(icons);
  return params.get('icon') || '';
}

/* ---------- filters & toolbar ---------- */

function populateFilters(catalog) {
  const fill = (sel, entries, allLabel) => {
    sel.innerHTML = '';
    const all = document.createElement('option');
    all.value = '';
    all.textContent = allLabel;
    sel.appendChild(all);
    for (const entry of entries) {
      const opt = document.createElement('option');
      opt.value = entry.id;
      opt.textContent = entry.label;
      sel.appendChild(opt);
    }
  };
  fill(selects.collection, catalog.collections, '全部素材集');
  fill(selects.style, catalog.styles, '全部画风');
  fill(selects.category, catalog.categories, '全部分类');
}

function renderChips() {
  chipsWrap.innerHTML = '';
  for (const c of state.meta.collections) {
    const chip = document.createElement('button');
    chip.type = 'button';
    chip.className = 'chip';
    chip.textContent = c.label;
    chip.setAttribute('aria-pressed', String(state.collection === c.id));
    chip.addEventListener('click', () => {
      state.collection = state.collection === c.id ? '' : c.id;
      selects.collection.value = state.collection;
      applyFilters();
    });
    chipsWrap.appendChild(chip);
  }
}

function updateChipState() {
  const chips = chipsWrap.querySelectorAll('.chip');
  state.meta.collections.forEach((c, i) => {
    if (chips[i]) chips[i].setAttribute('aria-pressed', String(state.collection === c.id));
  });
}

function resetFilters() {
  state.query = '';
  state.collection = '';
  state.style = '';
  state.category = '';
  state.variant = '';
  searchInput.value = '';
  searchClear.hidden = true;
  for (const sel of Object.values(selects)) sel.value = '';
  applyFilters();
}

function applyFilters() {
  state.filtered = filterAndRankItems(state.items, {
    query: state.query,
    collection: state.collection,
    style: state.style,
    category: state.category,
    variant: state.variant,
  });
  state.visibleCount = PAGE_SIZE;
  renderGrid();
  resultCount.textContent = `显示 ${state.filtered.length} / ${state.items.length} 个图标`;
  updateChipState();
  scheduleUrlSync();
}

/* ---------- grid ---------- */

function previewUrl(item) {
  return new URL(item.preview, state.assetBase).href;
}

function createCard(item) {
  const card = document.createElement('article');
  card.className = 'card';
  card.dataset.id = item.id;
  card.tabIndex = 0;
  card.setAttribute('aria-label', `查看 ${item.name} 详情`);

  const preview = document.createElement('div');
  preview.className = 'card-preview';
  const img = document.createElement('img');
  img.loading = 'lazy';
  img.decoding = 'async';
  img.src = previewUrl(item);
  img.alt = item.name;
  preview.appendChild(img);

  const selectBtn = document.createElement('button');
  selectBtn.type = 'button';
  selectBtn.className = 'card-select';
  syncCardSelectButton(selectBtn, item);
  selectBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    toggleSelection(item.id);
  });
  preview.appendChild(selectBtn);

  const copyBtn = document.createElement('button');
  copyBtn.type = 'button';
  copyBtn.className = 'card-copy';
  copyBtn.textContent = '复制';
  copyBtn.setAttribute('aria-label', `复制 ${item.name} 到 Excalidraw`);
  copyBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    withBusy(copyBtn, async () => {
      const elements = await resolveItemElements(item, { includeLabel: getIncludeLabel() });
      await copyElements(elements);
    });
  });
  preview.appendChild(copyBtn);

  const body = document.createElement('div');
  body.className = 'card-body';
  const name = document.createElement('div');
  name.className = 'card-name';
  name.textContent = item.name;
  const sub = document.createElement('div');
  sub.className = 'card-sub';
  const categoryLabel = state.labelById.category.get(item.category) || item.category;
  sub.textContent = `${categoryLabel} · ${item.title}`;
  sub.title = item.title;
  const badges = document.createElement('div');
  badges.className = 'card-badges';
  badges.innerHTML = `<span class="badge badge-variant">${esc(VARIANT_LABEL[item.variant] || item.variant)}</span>`
    + `<span class="badge" title="${esc(state.labelById.collection.get(item.collection) || item.collection)}">${esc(state.labelById.collection.get(item.collection) || item.collection)}</span>`;
  body.append(name, sub, badges);

  card.append(preview, body);
  card.addEventListener('click', (e) => {
    if (e.target.closest('button')) return;
    openModal(item);
  });
  card.addEventListener('keydown', (e) => {
    if (e.target !== card) return;
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      openModal(item);
    }
  });
  return card;
}

function syncCardSelectButton(btn, item) {
  const on = state.selected.has(item.id);
  btn.setAttribute('aria-pressed', String(on));
  btn.setAttribute('aria-label', on ? `将 ${item.name} 移出素材包` : `将 ${item.name} 加入素材包`);
  btn.textContent = on ? '✓' : '+';
}

function renderGrid() {
  cardEls.clear();
  grid.innerHTML = '';
  const slice = state.filtered.slice(0, state.visibleCount);
  const frag = document.createDocumentFragment();
  for (const item of slice) {
    const card = createCard(item);
    cardEls.set(item.id, card);
    frag.appendChild(card);
  }
  grid.appendChild(frag);
  emptyState.hidden = state.filtered.length > 0;
  loadMoreBtn.hidden = state.visibleCount >= state.filtered.length;
}

function loadMore() {
  if (state.visibleCount >= state.filtered.length) return;
  const prevCount = state.visibleCount;
  state.visibleCount = Math.min(state.visibleCount + PAGE_SIZE, state.filtered.length);
  if (grid.children.length === prevCount) {
    const frag = document.createDocumentFragment();
    let firstNewCard = null;
    for (const item of state.filtered.slice(prevCount, state.visibleCount)) {
      const card = createCard(item);
      cardEls.set(item.id, card);
      if (!firstNewCard) firstNewCard = card;
      frag.appendChild(card);
    }
    const hadFocusOnLoadMore = document.activeElement === loadMoreBtn;
    grid.appendChild(frag);
    loadMoreBtn.hidden = state.visibleCount >= state.filtered.length;
    if (hadFocusOnLoadMore && loadMoreBtn.hidden && firstNewCard) firstNewCard.focus();
  } else {
    renderGrid();
  }
}

/* ---------- selection ---------- */

function toggleSelection(id) {
  if (state.selected.has(id)) state.selected.delete(id);
  else state.selected.add(id);
  onSelectionChanged();
}

function onSelectionChanged() {
  renderSelectionBar();
  for (const [id, card] of cardEls) {
    const btn = card.querySelector('.card-select');
    const item = state.itemById.get(id);
    if (btn && item) syncCardSelectButton(btn, item);
  }
  syncModalSelectButton();
  scheduleUrlSync();
}

function renderSelectionBar() {
  const n = state.selected.size;
  selectionBar.hidden = n === 0;
  document.body.classList.toggle('has-selection', n > 0);
  if (n === 0) return;
  selectionCount.textContent = `已选 ${n} 个图标`;
  selectionThumbs.innerHTML = '';
  for (const item of selectedItems().slice(0, 5)) {
    const img = document.createElement('img');
    img.src = previewUrl(item);
    img.alt = item.name;
    img.title = item.name;
    img.loading = 'lazy';
    img.decoding = 'async';
    selectionThumbs.appendChild(img);
  }
}

function syncModalSelectButton() {
  const btn = $('m-select');
  if (!btn || !state.modalItem) return;
  const on = state.selected.has(state.modalItem.id);
  btn.textContent = on ? '移出素材包' : '加入素材包';
  btn.setAttribute('aria-pressed', String(on));
}

async function resolveSelectedGroups() {
  const items = selectedItems();
  const includeLabel = getIncludeLabel();
  const groups = await Promise.all(items.map((item) => resolveItemElements(item, { includeLabel })));
  return { items, groups };
}

function bindSelectionActions() {
  $('sel-copy').addEventListener('click', (e) => withBusy(e.currentTarget, async () => {
    const n = state.selected.size;
    if (n > CONFIRM_THRESHOLD && !confirm(`即将复制 ${n} 个图标（可能包含上千个元素），继续？`)) return;
    const { items, groups } = await resolveSelectedGroups();
    const elements = layoutGroupsOnGrid(groups, {
      cols: Math.ceil(Math.sqrt(items.length)),
      cellWidth: 280,
      cellHeight: 300,
    });
    await copyElements(elements);
  }));

  $('sel-lib').addEventListener('click', (e) => withBusy(e.currentTarget, async () => {
    const { items, groups } = await resolveSelectedGroups();
    const named = items.map((item, i) => ({ name: item.title, elements: groups[i] }));
    const file = buildLibraryFile(named);
    const filename = `opensketchkit-selection-${items.length}.excalidrawlib`;
    downloadJson(file, filename);
    toast(`已开始下载 ${filename}`);
  }));

  $('sel-scene').addEventListener('click', (e) => withBusy(e.currentTarget, async () => {
    const { items, groups } = await resolveSelectedGroups();
    const elements = layoutGroupsOnGrid(groups, {
      cols: Math.ceil(Math.sqrt(items.length)),
      cellWidth: 280,
      cellHeight: 300,
    });
    const filename = `opensketchkit-selection-${items.length}.excalidraw`;
    downloadJson(buildSceneFile(elements), filename);
    toast(`已开始下载 ${filename}`);
  }));

  $('sel-all').addEventListener('click', () => {
    const n = state.filtered.length;
    if (n === 0) return;
    if (n > CONFIRM_THRESHOLD && !confirm(`将选中当前全部 ${n} 个图标，继续？`)) return;
    for (const item of state.filtered) state.selected.add(item.id);
    onSelectionChanged();
  });

  $('sel-clear').addEventListener('click', () => {
    state.selected.clear();
    onSelectionChanged();
  });
}

/* ---------- detail modal ---------- */

function badgeHtml(item) {
  const parts = [
    state.labelById.collection.get(item.collection) || item.collection,
    state.labelById.category.get(item.category) || item.category,
    state.labelById.style.get(item.style) || item.style,
    VARIANT_LABEL[item.variant] || item.variant,
  ];
  return parts.map((p) => `<span class="badge">${esc(p)}</span>`).join('');
}

function openModal(item) {
  state.modalItem = item;
  lastFocused = document.activeElement;
  const collection = state.collectionById.get(item.collection);
  const aliasChips = (item.aliases || [])
    .map((a) => `<button type="button" class="chip alias-chip" data-alias="${esc(a)}">${esc(a)}</button>`)
    .join('');
  const sourceLink = /^https?:\/\//.test(item.sourceUrl || '')
    ? ` <a href="${esc(item.sourceUrl)}" target="_blank" rel="noopener">来源链接</a>`
    : '';
  detailModal.innerHTML = `
    <button type="button" class="modal-close" aria-label="关闭详情">&times;</button>
    <div class="modal-grid">
      <div class="modal-preview"><img src="${esc(previewUrl(item))}" alt="${esc(item.name)} 预览"></div>
      <div class="modal-info">
        <h2 id="modal-title">${esc(item.name)}</h2>
        <p class="modal-fulltitle">${esc(item.title)}</p>
        <div class="modal-badges">${badgeHtml(item)}</div>
        ${aliasChips ? `<div class="alias-chips" aria-label="别名">${aliasChips}</div>` : ''}
        <label class="label-toggle"><input type="checkbox" id="include-label"> 包含文字标签</label>
        <div class="modal-actions">
          <button type="button" id="m-copy" class="btn btn-primary">复制到 Excalidraw</button>
          <button type="button" id="m-copy-open" class="btn btn-outline">复制并去 Excalidraw 粘贴</button>
          <button type="button" id="m-dl-lib" class="btn btn-outline">下载 .excalidrawlib</button>
          <button type="button" id="m-dl-scene" class="btn btn-outline">下载 .excalidraw</button>
          <button type="button" id="m-dl-svg" class="btn btn-outline">下载 SVG</button>
          <button type="button" id="m-dl-png" class="btn btn-outline">下载 PNG</button>
          <button type="button" id="m-select" class="btn btn-outline" aria-pressed="false">加入素材包</button>
        </div>
        <div class="attribution">
          <p>${esc(item.sourceNote)}${sourceLink}</p>
          ${collection && collection.licenseNote ? `<p>${esc(collection.licenseNote)}</p>` : ''}
          <p class="fineprint">预览图为几何预览，Excalidraw 中会根据手绘参数渲染原生线条。</p>
          <p class="item-id-line">图标 ID：<code>${esc(item.id)}</code></p>
        </div>
      </div>
    </div>`;

  const labelCheckbox = $('include-label');
  labelCheckbox.checked = getIncludeLabel();
  labelCheckbox.addEventListener('change', () => setIncludeLabel(labelCheckbox.checked));

  detailModal.querySelector('.modal-close').addEventListener('click', closeModal);
  detailModal.querySelectorAll('.alias-chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      state.query = chip.dataset.alias;
      searchInput.value = state.query;
      searchClear.hidden = !state.query;
      closeModal();
      applyFilters();
    });
  });

  $('m-copy').addEventListener('click', (e) => withBusy(e.currentTarget, async () => {
    const elements = await resolveItemElements(item, { includeLabel: labelCheckbox.checked });
    await copyElements(elements);
  }));
  $('m-copy-open').addEventListener('click', (e) => {
    const btn = e.currentTarget;
    if (btn.disabled) return;
    const win = window.open('about:blank', '_blank');
    if (win) {
      try { win.opener = null; } catch { /* ignore */ }
    }
    withBusy(btn, async () => {
      try {
        const elements = await resolveItemElements(item, { includeLabel: labelCheckbox.checked });
        await copyElements(elements, { openWindow: win, openRequested: true });
      } catch (err) {
        if (win) { try { if (!win.closed) win.close(); } catch { /* ignore */ } }
        throw err;
      }
    });
  });
  $('m-dl-lib').addEventListener('click', (e) => withBusy(e.currentTarget, async () => {
    const elements = await resolveItemElements(item, { includeLabel: labelCheckbox.checked });
    const file = buildLibraryFile([{ name: item.title, elements }]);
    const filename = `opensketchkit-${safeId(item)}.excalidrawlib`;
    downloadJson(file, filename);
    toast(`已开始下载 ${filename}`);
  }));
  $('m-dl-scene').addEventListener('click', (e) => withBusy(e.currentTarget, async () => {
    const elements = await resolveItemElements(item, { includeLabel: labelCheckbox.checked });
    const filename = `opensketchkit-${safeId(item)}.excalidraw`;
    downloadJson(buildSceneFile(elements), filename);
    toast(`已开始下载 ${filename}`);
  }));
  $('m-dl-svg').addEventListener('click', (e) => withBusy(e.currentTarget, async () => {
    const elements = await resolveItemElements(item, { includeLabel: labelCheckbox.checked });
    const filename = `opensketchkit-${safeId(item)}.svg`;
    downloadBlob(new Blob([elementsToSvg(elements)], { type: 'image/svg+xml' }), filename);
    toast(`已开始下载 ${filename}`);
  }));
  $('m-dl-png').addEventListener('click', (e) => withBusy(e.currentTarget, async () => {
    const elements = await resolveItemElements(item, { includeLabel: labelCheckbox.checked });
    await downloadPng(item, elements);
  }));
  $('m-select').addEventListener('click', () => toggleSelection(item.id));
  syncModalSelectButton();

  modalBackdrop.hidden = false;
  document.body.classList.add('modal-open');
  detailModal.querySelector('.modal-close').focus();
  syncUrl();
}

function closeModal() {
  if (modalBackdrop.hidden) return;
  modalBackdrop.hidden = true;
  state.modalItem = null;
  if (fallbackBackdrop.hidden) document.body.classList.remove('modal-open');
  if (lastFocused && document.contains(lastFocused)) lastFocused.focus();
  lastFocused = null;
  syncUrl();
}

async function downloadPng(item, elements) {
  const svg = elementsToSvg(elements);
  const blobUrl = URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml' }));
  try {
    const img = new Image();
    await new Promise((resolve, reject) => {
      img.onload = resolve;
      img.onerror = () => reject(new Error('SVG 渲染失败，无法生成 PNG'));
      img.src = blobUrl;
    });
    const w = img.naturalWidth || 512;
    const h = img.naturalHeight || 512;
    const scale = Math.min(1, 512 / Math.max(w, h));
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(w * scale));
    canvas.height = Math.max(1, Math.round(h * scale));
    const ctx = canvas.getContext('2d');
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve, reject) => {
      canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('PNG 生成失败'))), 'image/png');
    });
    const filename = `opensketchkit-${safeId(item)}.png`;
    downloadBlob(blob, filename);
    toast(`已开始下载 ${filename}`);
  } finally {
    URL.revokeObjectURL(blobUrl);
  }
}

function trapTab(e, container) {
  if (e.key !== 'Tab') return;
  const focusables = [...container.querySelectorAll('button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])')]
    .filter((el) => !el.disabled && el.offsetParent !== null);
  if (focusables.length === 0) return;
  const first = focusables[0];
  const last = focusables[focusables.length - 1];
  if (!container.contains(document.activeElement)) {
    e.preventDefault();
    first.focus();
    return;
  }
  if (e.shiftKey && document.activeElement === first) {
    e.preventDefault();
    last.focus();
  } else if (!e.shiftKey && document.activeElement === last) {
    e.preventDefault();
    first.focus();
  }
}

/* ---------- global events ---------- */

function isTypingTarget(el) {
  return el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT' || el.isContentEditable);
}

function bindGlobalEvents() {
  themeToggle.addEventListener('click', toggleTheme);

  document.querySelectorAll('[data-copy-cmd]').forEach((btn) => {
    btn.addEventListener('click', () => withBusy(btn, async () => {
      const code = $(btn.dataset.copyCmd);
      const ok = await copyText(code.textContent);
      if (ok) toast('命令已复制');
    }));
  });

  searchInput.addEventListener('input', () => {
    state.query = searchInput.value;
    searchClear.hidden = !state.query;
    applyFilters();
  });
  searchClear.addEventListener('click', () => {
    state.query = '';
    searchInput.value = '';
    searchClear.hidden = true;
    applyFilters();
    searchInput.focus();
  });
  for (const [key, sel] of Object.entries(selects)) {
    sel.addEventListener('change', () => {
      state[key] = sel.value;
      applyFilters();
    });
  }
  $('reset-filters').addEventListener('click', resetFilters);
  $('empty-reset').addEventListener('click', resetFilters);
  loadMoreBtn.addEventListener('click', loadMore);

  const io = new IntersectionObserver((entries) => {
    if (entries.some((en) => en.isIntersecting)) loadMore();
  }, { rootMargin: '400px' });
  io.observe(sentinel);

  modalBackdrop.addEventListener('click', (e) => {
    if (e.target === modalBackdrop) closeModal();
  });
  fallbackBackdrop.addEventListener('click', (e) => {
    if (e.target === fallbackBackdrop) closeCopyFallback();
  });
  $('copy-fallback-close').addEventListener('click', closeCopyFallback);

  document.addEventListener('keydown', (e) => {
    if (!fallbackBackdrop.hidden) {
      if (e.key === 'Escape') { e.preventDefault(); closeCopyFallback(); }
      else trapTab(e, fallbackBackdrop);
      return;
    }
    if (!modalBackdrop.hidden) {
      if (e.key === 'Escape') { e.preventDefault(); closeModal(); }
      else trapTab(e, detailModal);
      return;
    }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      searchInput.focus();
      searchInput.select();
      return;
    }
    if (e.key === '/' && !isTypingTarget(e.target)) {
      e.preventDefault();
      searchInput.focus();
      searchInput.select();
    }
  });

  bindSelectionActions();
}

/* ---------- boot ---------- */

function showBootError(err) {
  bootError.hidden = false;
  bootError.textContent = `图标目录加载失败：${friendlyError(err)}`;
  resultCount.textContent = '目录加载失败';
}

async function init() {
  updateThemeButton();
  bindGlobalEvents();
  try {
    const catalog = await loadCatalog();
    state.items = catalog.items || [];
    state.itemById = new Map(state.items.map((it) => [it.id, it]));
    state.meta = {
      collections: catalog.collections || [],
      styles: catalog.styles || [],
      categories: catalog.categories || [],
    };
    for (const c of state.meta.collections) {
      state.labelById.collection.set(c.id, c.label);
      state.collectionById.set(c.id, c);
    }
    for (const s of state.meta.styles) state.labelById.style.set(s.id, s.label);
    for (const c of state.meta.categories) state.labelById.category.set(c.id, c.label);
    populateFilters(catalog);
    renderChips();
    const iconParam = readUrlState();
    applyFilters();
    renderSelectionBar();
    if (iconParam && state.itemById.has(iconParam)) openModal(state.itemById.get(iconParam));
  } catch (err) {
    showBootError(err);
  }
}

init();