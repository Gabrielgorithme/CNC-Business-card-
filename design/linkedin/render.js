// Renders banner.html to banner.png (1584 x 396), banner@2x.png, and two previews with the
// LinkedIn profile photo drawn where it lands (desktop and phone), to check nothing important is hidden.
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const here = __dirname, url = 'file://' + path.join(here, 'banner.html');
  const b = await chromium.launch();
  for (const [scale, out] of [[1, 'banner.png'], [2, 'banner@2x.png']]) {
    const p = await b.newPage({ viewport: { width: 1584, height: 396 }, deviceScaleFactor: scale });
    await p.goto(url); await p.waitForTimeout(400);
    await p.screenshot({ path: path.join(here, out) });
    await p.close();
  }
  // Approximate profile-photo footprints, in banner pixels (LinkedIn layout, 2026):
  // desktop: 152 px avatar on a 1128 px wide banner, 24 px from the left, centred on the bottom edge
  // phone: about 104 px avatar on a 390 px wide banner, 16 px from the left
  const overlays = {
    desktop: { d: 152 * 1584 / 1128, x: 24 * 1584 / 1128, top: 396 - 0.55 * 152 * 1584 / 1128 },
    phone: { d: 104 * 1584 / 390, x: 16 * 1584 / 390, top: 396 - 0.45 * 104 * 1584 / 390 },
  };
  for (const [name, o] of Object.entries(overlays)) {
    const p = await b.newPage({ viewport: { width: 1584, height: 396 + 120 }, deviceScaleFactor: 1 });
    await p.setContent(`<body style="margin:0;background:#fff;position:relative;width:1584px;height:516px">
      <img src="data:image/png;base64,${require('fs').readFileSync(path.join(here, 'banner.png')).toString('base64')}" style="display:block">
      <div style="position:absolute;left:${o.x}px;top:${o.top}px;width:${o.d}px;height:${o.d}px;border-radius:50%;background:#8a9097;border:6px solid #fff;opacity:.92"></div>
      <div style="position:absolute;left:${o.x + o.d + 20}px;top:410px;font:600 22px Arial;color:#333">${name} profile photo position (approximate)</div></body>`);
    await p.waitForTimeout(300);
    await p.screenshot({ path: path.join(here, `preview-${name}.png`) });
    await p.close();
  }
  await b.close();
  console.log('rendered banner.png, banner@2x.png, preview-desktop.png, preview-phone.png');
})();
