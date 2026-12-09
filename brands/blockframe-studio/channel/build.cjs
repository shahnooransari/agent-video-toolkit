// Blockframe Studio channel art: avatar, banner, watermark, brand marks and review previews.
// Run from the toolkit root:  node brands/blockframe-studio/channel/build.cjs
// Needs Playwright's Chromium (preinstalled in cloud sessions) and the Inter Display font.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const OUT = __dirname;
const ASSETS = path.join(__dirname, '..', 'assets');
const PREV = path.join(OUT, 'previews');
fs.mkdirSync(PREV, { recursive: true });

const COL = {
  cobalt: '#2F57F5', cobaltDeep: '#1E3AAE', yellow: '#FFC21A', orange: '#F28A12',
  bone: '#F6F0E4', boneShade: '#D8CDB8', ink: '#17182B', inkTop: '#3A3D63', inkSide: '#0E0F1D', white: '#FFFFFF',
};
const DEPTH = 0.36; // how far the top and side recede, as a share of the front face

// An oblique block: square front face at (x, y) with side a; top and right side recede up and right.
function block(x, y, a, depth = DEPTH) {
  const d = depth * a;
  return {
    front: [[x, y], [x + a, y], [x + a, y + a], [x, y + a]],
    top: [[x, y], [x + d, y - d], [x + a + d, y - d], [x + a, y]],
    side: [[x + a, y], [x + a + d, y - d], [x + a + d, y + a - d], [x + a, y + a]],
    play: (() => {
      const th = 0.5 * a, tw = th * 0.88, cx = x + a / 2 + tw * 0.12, cy = y + a / 2;
      return [[cx - tw / 2, cy - th / 2], [cx - tw / 2, cy + th / 2], [cx + tw / 2, cy]];
    })(),
  };
}
const pts = (a) => a.map((p) => p.map((n) => n.toFixed(1)).join(',')).join(' ');
const poly = (id, p, fill, extra = '') => `<polygon id="${id}" points="${pts(p)}" fill="${fill}"${extra}/>`;

// The mark centred in a 512 box: block of front side 236, whole shape (front + depth) centred.
function markShapes(cx = 256, cy = 258, a = 236) {
  const W = a * (1 + DEPTH);
  return block(cx - W / 2, cy - W / 2 + DEPTH * a, a);
}
const SCHEMES = {
  onDark: { top: COL.bone, side: COL.orange, front: COL.yellow, play: COL.ink },
  onLight: { top: COL.ink, side: COL.cobaltDeep, front: COL.cobalt, play: COL.yellow },
  white: { top: COL.white, side: COL.white, front: COL.white, play: COL.white },
};
function markSvg(scheme, { disc = null, size = null, viewBox = '0 0 512 512' } = {}) {
  const k = markShapes();
  const s = SCHEMES[scheme];
  const round = ` stroke="${s.play}" stroke-width="14" stroke-linejoin="round"`;
  let body;
  if (scheme === 'white') {
    // One colour: faces told apart by opacity, the play cut out of the front face.
    const [p0, p1, p2] = k.play;
    const f = k.front;
    body = `<polygon id="top" points="${pts(k.top)}" fill="#FFFFFF" fill-opacity="0.92"/>
  <polygon id="side" points="${pts(k.side)}" fill="#FFFFFF" fill-opacity="0.6"/>
  <path id="front" fill="#FFFFFF" fill-rule="evenodd" d="M${f.map((p) => p.join(',')).join(' L')} Z M${[p0, p1, p2].map((p) => p.map((n) => n.toFixed(1)).join(',')).join(' L')} Z"/>`;
  } else {
    body = [poly('top', k.top, s.top), poly('side', k.side, s.side), poly('front', k.front, s.front),
      poly('play', k.play, s.play, round)].join('\n  ');
  }
  const dims = size ? ` width="${size}" height="${size}"` : '';
  const ground = disc ? `<circle cx="256" cy="256" r="256" fill="${disc}"/>\n  ` : '';
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${viewBox}"${dims}>\n  ${ground}${body}\n</svg>\n`;
}
// Avatar: full-bleed square (YouTube crops the circle itself).
function avatarSvg(size) {
  return markSvg('onDark', { size }).replace('<svg', '<svg style="background:' + COL.cobalt + '"')
    .replace('>\n', `>\n  <rect width="512" height="512" fill="${COL.cobalt}"/>\n`);
}

// Banner decoration: little block stacks either side of the phone-safe centre, plus a few strays for TV.
const DECOR = {
  yellow: { top: COL.bone, side: COL.orange, front: COL.yellow },
  bone: { top: COL.white, side: COL.boneShade, front: COL.bone },
  ink: { top: COL.inkTop, side: COL.inkSide, front: COL.ink },
};
function stack(x0, yBottom, a, rows) {
  // rows: bottom first, each a string of cells: Y yellow, B bone, K ink, . empty
  const out = [];
  rows.forEach((row, r) => {
    [...row].forEach((c, i) => {
      if (c === '.') return;
      out.push({ x: x0 + i * a, y: yBottom - (r + 1) * a, a, kind: { Y: 'yellow', B: 'bone', K: 'ink' }[c] });
    });
  });
  return out;
}
const BLOCKS = [
  ...stack(118, 900, 92, ['KYB', 'YB.', 'B..']),
  { x: 418, y: 612, a: 52, kind: 'yellow' },
  ...stack(2130, 900, 92, ['YKB', '.BY', '..K']),
  { x: 2068, y: 600, a: 48, kind: 'bone' },
  // TV-only strays above and below the desktop band
  { x: 330, y: 250, a: 70, kind: 'bone' }, { x: 860, y: 150, a: 48, kind: 'yellow' },
  { x: 1650, y: 230, a: 60, kind: 'ink' }, { x: 2180, y: 290, a: 84, kind: 'yellow' },
  { x: 520, y: 1150, a: 84, kind: 'yellow' }, { x: 1180, y: 1250, a: 52, kind: 'bone' },
  { x: 1860, y: 1120, a: 70, kind: 'bone' }, { x: 2330, y: 1230, a: 48, kind: 'ink' },
];
function decorSvg() {
  return BLOCKS.map((b) => {
    const k = block(b.x, b.y, b.a), s = DECOR[b.kind];
    return poly('t', k.top, s.top) + poly('s', k.side, s.side) + poly('f', k.front, s.front);
  }).join('');
}

const TITLE = ['Blockframe', 'Studio'];
const TAGLINE = 'Blocky 3D animated stories';
// Shape bounds of the mark inside its 512 box (front + depth), plus room for the play's rounded stroke.
const MARK_A = 236, MARK_W = MARK_A * (1 + DEPTH), MARK_X = 256 - MARK_W / 2, MARK_Y = 258 - MARK_W / 2;
const MARK_CROP = `${MARK_X.toFixed(1)} ${MARK_Y.toFixed(1)} ${MARK_W.toFixed(1)} ${MARK_W.toFixed(1)}`;
const BAND = { x: 507, y: 508, w: 1546, h: 423 }; // phone-safe area; desktop shows the full width of the same rows
function bannerHtml() {
  return `<!doctype html><html><head><style>
  html,body{margin:0;width:2560px;height:1440px;background:${COL.cobalt};overflow:hidden}
  #decor{position:absolute;inset:0}
  #mark,#words{position:absolute}
  .t{font-family:'Inter Display';font-weight:900;font-size:128px;line-height:0.9;letter-spacing:-3.5px;color:${COL.bone};white-space:nowrap}
  .t span{color:${COL.yellow}}
  .tag{font-family:'Inter Display';font-weight:600;font-size:46px;line-height:1;color:${COL.bone};opacity:.9;margin-top:30px;letter-spacing:-0.4px;white-space:nowrap}
  </style></head><body>
  <svg id="decor" viewBox="0 0 2560 1440" width="2560" height="1440">${decorSvg()}</svg>
  <div id="mark">${markSvg('onDark', { viewBox: MARK_CROP })}</div>
  <div id="words"><div class="t">${TITLE[0]}<br><span>${TITLE[1]}</span></div><div class="tag">${TAGLINE}</div></div>
  <script>
  window.layout = () => {
    const band = ${JSON.stringify(BAND)}, gap = 56;
    const words = document.getElementById('words'), title = words.querySelector('.t'), mark = document.getElementById('mark');
    const cs = getComputedStyle(title), size = parseFloat(cs.fontSize), lh = parseFloat(cs.lineHeight);
    const ctx = document.createElement('canvas').getContext('2d');
    ctx.font = '900 ' + size + 'px "Inter Display"';
    const m = ctx.measureText('B');
    const half = (lh - (m.fontBoundingBoxAscent + m.fontBoundingBoxDescent)) / 2;
    const base1 = half + m.fontBoundingBoxAscent;            // first baseline from the top of the title box
    const inkTop = base1 - m.actualBoundingBoxAscent;        // cap top of line 1
    const inkBottom = base1 + lh;                            // baseline of line 2 (no descenders in "Studio")
    const markH = inkBottom - inkTop;
    const svg = mark.querySelector('svg'); svg.setAttribute('width', markH); svg.setAttribute('height', markH);
    const wordsBox = words.getBoundingClientRect();
    const total = markH + gap + wordsBox.width;
    const inkH = wordsBox.height - inkTop;                   // from cap top to the bottom of the tagline
    const left = band.x + (band.w - total) / 2, top = band.y + (band.h - inkH) / 2 - inkTop;
    mark.style.left = left + 'px'; mark.style.top = (top + inkTop) + 'px';
    words.style.left = (left + markH + gap) + 'px'; words.style.top = top + 'px';
    const tag = words.querySelector('.tag').getBoundingClientRect();
    return { left: Math.round(left - band.x), right: Math.round(band.x + band.w - (left + total)),
             top: Math.round(top + inkTop - band.y), bottom: Math.round(band.y + band.h - tag.bottom), markH: Math.round(markH) };
  };
  </script>
  </body></html>`;
}

(async () => {
  const browser = await chromium.launch();
  const shot = async (html, w, h, file, transparent = false) => {
    const p = await browser.newPage({ viewport: { width: w, height: h } });
    await p.setContent(html);
    await p.evaluate(() => document.fonts.ready);
    await p.screenshot({ path: file, omitBackground: transparent, clip: { x: 0, y: 0, width: w, height: h } });
    await p.close();
  };
  const page0 = (svg, w, h, bg = 'transparent') =>
    `<html><body style="margin:0;background:${bg}">${svg.replace('<svg ', `<svg style="display:block;width:${w}px;height:${h}px" `)}</body></html>`;

  // Brand marks (vector) for video templates
  fs.writeFileSync(path.join(ASSETS, 'mark.svg'), markSvg('onLight'));
  fs.writeFileSync(path.join(ASSETS, 'mark-on-dark.svg'), markSvg('onDark'));
  fs.writeFileSync(path.join(ASSETS, 'mark-white.svg'), markSvg('white'));
  fs.writeFileSync(path.join(ASSETS, 'avatar.svg'), avatarSvg());

  // Channel uploads
  await shot(page0(avatarSvg(), 800, 800), 800, 800, path.join(OUT, 'avatar-800.png'));
  await shot(page0(markSvg('onDark', { disc: COL.cobalt }), 300, 300), 300, 300, path.join(OUT, 'watermark-300.png'), true);
  const banner = bannerHtml();
  const bp = await browser.newPage({ viewport: { width: 2560, height: 1440 } });
  await bp.setContent(banner); await bp.evaluate(() => document.fonts.ready);
  const clear = await bp.evaluate(() => window.layout());
  await bp.screenshot({ path: path.join(OUT, 'banner-2560x1440.png') });
  await bp.close();
  console.log('banner lockup clear space inside the phone-safe area (px):', JSON.stringify(clear));

  await browser.close();
})();
