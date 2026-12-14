/** The sizes one video renders at, with a type scale for each (five steps, decided once) and its layout. */
export type FormatId = '16x9' | '9x16' | '1x1' | '4x5';
export type TypeScale = { display: number; figure: number; title: number; label: number; note: number };
export type Format = { id: FormatId; width: number; height: number; label: string; type: TypeScale };

export const FORMATS: Record<FormatId, Format> = {
  '16x9': { id: '16x9', width: 1920, height: 1080, label: 'YouTube 16:9', type: { display: 150, figure: 112, title: 64, label: 34, note: 28 } },
  '9x16': { id: '9x16', width: 1080, height: 1920, label: 'Shorts, Reels and TikTok 9:16', type: { display: 140, figure: 112, title: 64, label: 34, note: 28 } },
  '1x1': { id: '1x1', width: 1080, height: 1080, label: 'Square 1:1', type: { display: 116, figure: 92, title: 56, label: 32, note: 28 } },
  '4x5': { id: '4x5', width: 1080, height: 1350, label: 'Portrait feed 4:5', type: { display: 120, figure: 96, title: 58, label: 32, note: 28 } },
};

export const FORMAT_IDS = Object.keys(FORMATS) as FormatId[];

export type Box = { x: number; y: number; w: number; h: number };
export type Layout = { W: number; H: number; landscape: boolean; edge: number; text: Box; stage: Box; cast: number };

/** How much of a landscape frame's width the words take in each act (welcome, story, call to action). */
const LANDSCAPE_TEXT = [0.56, 0.44, 0.4];

/**
 * Where the words and the picture go. Landscape: words on the left (one edge for every title), picture on the
 * right. Portrait and square: words on top, picture below. `cast` is the height of a character on the stage.
 */
export const layoutFor = (f: Format, act: 0 | 1 | 2 = 1): Layout => {
  const { width: W, height: H } = f;
  const edge = Math.round(W * 0.08);
  let text: Box;
  let stage: Box;
  if (W > H) {
    text = { x: edge, y: H * 0.12, w: W * LANDSCAPE_TEXT[act], h: H * 0.76 };
    const sx = edge + text.w + W * 0.04;
    stage = { x: sx, y: H * 0.1, w: W - edge - sx, h: H * 0.8 };
  } else {
    // Portrait and square: [text top, text bottom, stage top, stage bottom] as fractions of the height. 9:16
    // keeps the bottom fifth clear, where Shorts, Reels and TikTok put their own buttons and captions.
    const [t0, t1, s0, s1] = f.id === '9x16' ? [0.08, 0.33, 0.36, 0.8] : f.id === '4x5' ? [0.07, 0.36, 0.39, 0.94] : [0.07, 0.35, 0.38, 0.94];
    text = { x: edge, y: H * t0, w: W - 2 * edge, h: H * (t1 - t0) };
    stage = { x: edge, y: H * s0, w: W - 2 * edge, h: H * (s1 - s0) };
  }
  const cast = Math.min(stage.h * 0.78, stage.w / 1.7);
  return { W, H, landscape: W > H, edge, text, stage, cast };
};
