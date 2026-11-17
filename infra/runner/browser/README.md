# Browser checks

Serve your preview on `127.0.0.1` inside the runner, for example `python3 -m http.server 8765 --bind 127.0.0.1 --directory dist`. Run a Node script to test it:

```js
const { openPreview } = require('/opt/agent-browser/preview.cjs');

async function verify() {
  const { browser, page } = await openPreview('http://127.0.0.1:8765/', { width: 375, height: 812 });
  try {
    await page.keyboard.press('Tab');
    console.log(await page.locator(':focus').textContent());
    await page.screenshot({ path: 'mobile.png', fullPage: true });
  } finally {
    await browser.close();
  }
}

verify().catch(error => { console.error(error); process.exitCode = 1; });
```

Use a fresh session at each viewport. Keep previews and screenshots in the task workspace. The helper allows requests to the preview's own origin.

On the runner with the unprivileged install, use `/workspace/.agent-browser/preview.cjs` in place of `/opt/agent-browser/preview.cjs`.
