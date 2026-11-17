const { chromium } = require('playwright-core');
const { existsSync } = require('node:fs');
const { join } = require('node:path');

async function openPreview(url, { width = 1280, height = 900 } = {}) {
  const target = new URL(url);
  if (target.protocol !== 'http:' || target.hostname !== '127.0.0.1' ||
      !target.port || target.username || target.password) {
    throw new Error('Serve the preview on http://127.0.0.1:<port> inside the runner.');
  }

  const systemChromium = '/usr/bin/chromium';
  const bundled = !existsSync(systemChromium);
  const bundleDir = join(__dirname, 'tmp');
  const env = { HOME: '/tmp', PATH: '/usr/bin:/bin', LANG: 'C.UTF-8' };
  if (bundled) {
    env.LD_LIBRARY_PATH = join(bundleDir, 'al2023', 'lib');
    env.FONTCONFIG_PATH = join(bundleDir, 'fonts');
  }
  const browser = await chromium.launch({
    executablePath: bundled ? join(bundleDir, 'chromium') : systemChromium,
    timeout: 15000,
    env,
  });
  try {
    const context = await browser.newContext({
      viewport: { width, height }, serviceWorkers: 'block', acceptDownloads: false,
    });
    await context.route('**/*', route => new URL(route.request().url()).origin === target.origin
      ? route.continue() : route.abort());
    await context.routeWebSocket('**/*', socket => socket.close());
    const page = await context.newPage();
    const response = await page.goto(target.href, { waitUntil: 'load', timeout: 15000 });
    if (!response?.ok()) throw new Error(`Preview returned HTTP ${response?.status() ?? 'unknown'}`);
    return { browser, page };
  } catch (error) {
    await browser.close();
    throw error;
  }
}

module.exports = { openPreview };
