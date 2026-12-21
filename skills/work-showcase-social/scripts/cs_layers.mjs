#!/usr/bin/env node
// Render a Carousel Studio slide as layers, so live footage can play inside its image cards.
//
//   node cs_layers.mjs --cs <carousel-studio skill dir> --brand-dir <brand dir> --slide <slide.html> --out <dir>
//
// In the slide HTML:
//   - mark each element that should play video with data-video="<id>" (an <img> poster inside it is fine)
//     and data-angle="<deg>" if it is rotated (the same angle as its CSS transform);
//   - give class "over" to anything that must sit ABOVE the video (folder, cursor, chips, labels on the card).
//
// Writes into --out:
//   full.png       the whole slide as designed (posters in the cards): the static version / PDF page
//   base.png       the slide without the video cards and without the "over" elements
//   over.png       transparent: only the "over" elements
//   geometry.json  [{id, cx, cy, w, h, angle, radius}] per data-video element (CSS px, unrotated size)
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const args = Object.fromEntries(process.argv.slice(2).reduce((acc, a, i, all) => {
  if (a.startsWith('--')) acc.push([a.slice(2), all[i + 1] && !all[i + 1].startsWith('--') ? all[i + 1] : true]);
  return acc;
}, []));
for (const k of ['cs', 'brand-dir', 'slide', 'out']) if (!args[k]) { console.error(`missing --${k}`); process.exit(2); }

const core = await import(pathToFileURL(path.join(path.resolve(args.cs), 'scripts', 'lib', 'render-core.mjs')).href);
const brandDir = path.resolve(args['brand-dir']);
const ctx = core.context(brandDir);
const { width: W, height: H } = ctx.tokens.canvas;
const slide = path.resolve(args.slide);
const out = path.resolve(args.out);
fs.mkdirSync(out, { recursive: true });

const tmp = path.join(path.dirname(slide), `.layers-${path.basename(slide)}`);
fs.writeFileSync(tmp, core.inject(fs.readFileSync(slide, 'utf8'), ctx));
const { browser, page } = await core.openBrowser(W, H);
try {
  await core.loadAndVerify(page, tmp, ctx.faces);
  const clip = { x: 0, y: 0, width: W, height: H };
  await page.screenshot({ path: path.join(out, 'full.png'), clip });

  const geometry = await page.evaluate(() => [...document.querySelectorAll('[data-video]')].map(el => {
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    return {
      id: el.dataset.video, cx: r.left + r.width / 2, cy: r.top + r.height / 2,
      w: el.offsetWidth, h: el.offsetHeight, angle: parseFloat(el.dataset.angle || '0'),
      radius: parseFloat(cs.borderTopLeftRadius) || 0,
      radii: [cs.borderTopLeftRadius, cs.borderTopRightRadius, cs.borderBottomRightRadius, cs.borderBottomLeftRadius]
        .map(v => parseFloat(v) || 0),
    };
  }));
  fs.writeFileSync(path.join(out, 'geometry.json'), JSON.stringify(geometry, null, 2));

  const base = await page.addStyleTag({ content: '[data-video]{visibility:hidden!important}.over,.over *{visibility:hidden!important}' });
  await page.screenshot({ path: path.join(out, 'base.png'), clip });
  await base.evaluate(n => n.remove());

  await page.addStyleTag({ content: `
    html,body,.slide{background:transparent!important}
    .slide *{visibility:hidden!important}
    .slide .over,.slide .over *{visibility:visible!important}
    .slide::before,.slide::after{display:none!important}` });
  await page.screenshot({ path: path.join(out, 'over.png'), clip, omitBackground: true });
  console.log(`layers: ${out} (${geometry.length} video card${geometry.length === 1 ? '' : 's'})`);
} finally {
  await browser.close();
  fs.rmSync(tmp, { force: true });
}
