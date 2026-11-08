// Load the editable sheet in the live Excalidraw editor, following the repository's existing smoke test.
const fs = require('node:fs');
const path = require('node:path');
const runtime = path.join(require('node:os').homedir(), '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules');
const { chromium } = require(path.join(runtime, 'playwright'));
const root = path.resolve(__dirname, '..');

(async () => {
  const browser = await chromium.launch({ headless: true, channel: 'chrome' });
  try {
    const page = await browser.newPage({ viewport: { width: 1400, height: 1100 }, deviceScaleFactor: 1 });
    const scene = JSON.parse(fs.readFileSync(path.join(root, 'output/icon-sheet.excalidraw'), 'utf8'));
    await page.addInitScript((data) => {
      localStorage.setItem('excalidraw', JSON.stringify(data.elements));
      localStorage.setItem('excalidraw-state', JSON.stringify({ viewBackgroundColor: '#ffffff', theme: 'light' }));
    }, scene);
    await page.goto('https://excalidraw.com', { waitUntil: 'networkidle', timeout: 60000 });
    await page.locator('canvas').first().waitFor();
    await page.keyboard.press('Shift+1');
    await page.waitForTimeout(1500);
    await page.screenshot({ path: path.join(root, 'assets/native-sheet.png') });
    const restored = await page.evaluate(() => JSON.parse(localStorage.getItem('excalidraw')));
    if (restored.length !== scene.elements.length) throw new Error('Element count changed during load');
    await page.keyboard.press('ControlOrMeta+A');
    await page.waitForTimeout(400);
    const text = await page.locator('body').innerText();
    if (!text.includes('Selected shape actions')) throw new Error('Native selection controls unavailable');
    const report = {
      editor: 'https://excalidraw.com',
      method: 'localStorage scene load following tencent-cloud/pencil-icons/scripts/render.cjs',
      expectedElements: scene.elements.length,
      restoredElements: restored.length,
      nativeSelection: true,
      libraryPickerImport: false,
      screenshot: 'assets/native-sheet.png'
    };
    fs.writeFileSync(path.join(root, 'data/browser-validation.json'), JSON.stringify(report, null, 2) + '\n');
    console.log(JSON.stringify(report));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
