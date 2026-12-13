const { chromium } = require('playwright');
(async () => {
  const [src, out, label] = process.argv.slice(2);
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.goto('file://' + src, { waitUntil: 'load' });
  await p.pdf({ path: out, format: 'A4', printBackground: true, preferCSSPageSize: true,
    displayHeaderFooter: true, headerTemplate: '<div></div>',
    footerTemplate: '<div style="width:100%;font-size:8px;color:#8a94a3;text-align:center;font-family:Noto Sans CJK TC">' + (label || 'Rhino 7 與 Rhino 8 方案比較') + ' ｜ <span class="pageNumber"></span> / <span class="totalPages"></span></div>' });
  await b.close();
})();
