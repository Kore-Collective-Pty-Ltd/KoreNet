const { chromium } = require('./ncd-browser/node_modules/playwright-core');
const assert = require('node:assert/strict');
const path = require('node:path');

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  try {
    const page = await browser.newPage();
    await page.route('**/*', route => route.request().url().startsWith('http://127.0.0.1:53345/')
      ? route.continue() : route.abort());
    await page.goto('http://127.0.0.1:53345/');
    const results = [];
    for (const size of [{ width: 1440, height: 960 }, { width: 390, height: 844 }]) {
      await page.setViewportSize(size);
      await page.locator('.brand-crest').waitFor({ state: 'visible' });
      const metrics = await page.evaluate(() => {
        const crest = document.querySelector('.brand-crest');
        const heading = document.querySelector('.brand h1').getBoundingClientRect();
        const product = document.querySelector('.brand-product').getBoundingClientRect();
        const header = document.querySelector('.topbar').getBoundingClientRect();
        return { width: innerWidth, documentWidth: document.documentElement.scrollWidth,
          crestLoaded: crest.complete && crest.naturalWidth > 0,
          headingFits: heading.left >= header.left && heading.right <= header.right,
          labelsDoNotOverlap: heading.bottom <= product.top,
          title: document.title };
      });
      assert(metrics.crestLoaded && metrics.headingFits && metrics.labelsDoNotOverlap);
      assert(metrics.documentWidth <= metrics.width);
      assert.equal(metrics.title, 'KoreNation | NCD Issuance Portal');
      await page.screenshot({ path: path.join(__dirname, `ncd-korenation-verified-${size.width}.png`), fullPage: true });
      results.push(metrics);
    }
    console.log(JSON.stringify(results));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });