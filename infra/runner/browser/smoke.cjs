const assert = require('node:assert/strict');
const { once } = require('node:events');
const { createServer } = require('node:http');
const { openPreview } = require('./preview.cjs');

async function smoke() {
  const server = createServer((_request, response) => {
    response.setHeader('Content-Type', 'text/html');
    response.end('<!doctype html><a href="#workshop">Workshop</a><main id="workshop">Projects</main>');
  }).listen(0, '127.0.0.1');
  let browser;
  try {
    await once(server, 'listening');
    const preview = await openPreview(`http://127.0.0.1:${server.address().port}/`, { width: 375, height: 812 });
    browser = preview.browser;
    const { page } = preview;
    await page.keyboard.press('Tab');
    assert.equal(await page.locator(':focus').textContent(), 'Workshop');
    await page.keyboard.press('Enter');
    await page.waitForURL('**/#workshop');
    assert.equal(await page.evaluate(() => innerWidth), 375);
    assert.ok((await page.screenshot()).length > 0);
    console.log('Runner browser checks passed.');
  } finally {
    if (browser) await browser.close();
    server.close();
  }
}

smoke().catch(error => { console.error(error); process.exitCode = 1; });
