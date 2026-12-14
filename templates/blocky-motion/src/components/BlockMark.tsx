import React from 'react';
import { Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { BRAND } from '../brand';
import { OUTLINE, type Field } from '../theme';
import type { Style } from '../styles';

// The brand mark's geometry (brands/block-frame-studio/assets/mark.svg): four viewfinder corners and an
// isometric cube with an ink outline, in a 512 box at 80%.
const S = 0.8;
const C = 256;
const m = (x: number, y: number): [number, number] => [C + (x - C) * S, C + (y - C) * S];
const pts = (p: [number, number][]) => p.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' ');
const CORNERS: [number, number][][] = [
  [[36, 36], [176, 36], [176, 76], [76, 76], [76, 176], [36, 176]],
  [[476, 36], [476, 176], [436, 176], [436, 76], [336, 76], [336, 36]],
  [[36, 476], [36, 336], [76, 336], [76, 436], [176, 436], [176, 476]],
  [[476, 476], [336, 476], [336, 436], [436, 436], [436, 336], [476, 336]],
].map((c) => c.map(([x, y]) => m(x, y)));
const OUT: [number, number][] = [[-1, -1], [1, -1], [-1, 1], [1, 1]];
const CX = 256;
const CY = 262;
const R = 118;
const K = 0.8660254;
const P: Record<string, [number, number]> = {
  t: [CX, CY - R], ur: [CX + K * R, CY - R / 2], lr: [CX + K * R, CY + R / 2], b: [CX, CY + R],
  ll: [CX - K * R, CY + R / 2], ul: [CX - K * R, CY - R / 2], c: [CX, CY],
};
const face = (names: string[], k = 0.075): [number, number][] => {
  const p = names.map((n) => P[n]);
  const mx = p.reduce((a, q) => a + q[0], 0) / p.length;
  const my = p.reduce((a, q) => a + q[1], 0) / p.length;
  return p.map(([x, y]) => m(x + (mx - x) * k, y + (my - y) * k));
};
const BACKING = [-90, -30, 30, 90, 150, 210].map((a) => {
  const r = (a * Math.PI) / 180;
  return m(CX + (R + 12) * Math.cos(r), CY + (R + 12) * Math.sin(r));
});
/** The bottom of the cube's outline, which it squashes from. */
const BASE = m(CX, CY + R + 12)[1];
const colors = BRAND.colors as Record<string, string>;

/**
 * The mark is whole from the first frame, which is the cover on Shorts and Reels, and answers the voice: the
 * cube floats, then hops on one word and lands on the next as the corners pull out and snap shut.
 */
export const BlockMark: React.FC<{
  x: number; y: number; size: number; field: Field; style: Style;
  /** The frames the cube leaves the ground and lands on. */
  hop: [number, number];
  /** The frame the corners snap shut on. */
  snapAt: number;
}> = ({ x, y, size, field, style, hop, snapAt }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const [up, down] = hop;
  const t = (frame - up) / Math.max(1, down - up);
  const lift = t > 0 && t < 1 ? 4 * t * (1 - t) * 72 : 0;
  const bob = Math.sin((frame / fps) * Math.PI * 1.6) * 5 * style.bob;
  // On landing the cube squashes from its base and springs back.
  const squash = frame >= down ? (1 - spring({ frame: frame - down, fps, config: style.spring })) * 0.1 : 0;
  const pull = frame < snapAt
    ? interpolate(frame, [snapAt - 6, snapAt], [0, 1], {
      extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.out(Easing.quad),
    })
    : 1 - spring({ frame: frame - snapAt, fps, config: style.spring });
  const dark = field.ground.toLowerCase() === OUTLINE.toLowerCase();
  return (
    <svg viewBox="0 0 512 512" width={size} height={size} style={{ position: 'absolute', left: x, top: y, overflow: 'visible' }}>
      {CORNERS.map((c, i) => (
        <polygon key={i} points={pts(c)} fill={field.ink}
          transform={`translate(${OUT[i][0] * pull * 36} ${OUT[i][1] * pull * 36})`} />
      ))}
      <g transform={`translate(0 ${-(lift + bob)}) translate(${C} ${BASE}) scale(${1 + squash * 0.6} ${1 - squash}) translate(${-C} ${-BASE})`}>
        {!dark && <polygon points={pts(BACKING)} fill={OUTLINE} />}
        <polygon points={pts(face(['t', 'ur', 'c', 'ul']))} fill={colors.primary ?? '#FFC21A'} />
        <polygon points={pts(face(['ul', 'c', 'b', 'll']))} fill={colors.blue ?? '#2563EB'} />
        <polygon points={pts(face(['c', 'ur', 'lr', 'b']))} fill={colors.accent ?? '#E8483B'} />
      </g>
    </svg>
  );
};
