import React from 'react';
import { OUTLINE, shade } from '../theme';

export type BlockProps = {
  /** Front face, in the surrounding SVG's units (y down). */
  x: number;
  y: number;
  w: number;
  h: number;
  /** Depth of the top and side faces (drawn up and to the right). */
  d: number;
  color: string;
  outline?: string;
  stroke?: number;
};

/** A block in a three-quarter view: a front, a lighter top and a darker side, flat fills, ink edges. */
export const Block: React.FC<BlockProps> = ({ x, y, w, h, d, color, outline = OUTLINE, stroke }) => {
  const sw = stroke ?? Math.max(0.0001, d * 0.5);
  const top = `${x},${y} ${x + d},${y - d} ${x + w + d},${y - d} ${x + w},${y}`;
  const side = `${x + w},${y} ${x + w + d},${y - d} ${x + w + d},${y + h - d} ${x + w},${y + h}`;
  return (
    <g stroke={outline} strokeWidth={sw} strokeLinejoin="round">
      <polygon points={side} fill={shade(color, -0.28)} />
      <polygon points={top} fill={shade(color, 0.25)} />
      <rect x={x} y={y} width={w} height={h} fill={color} />
    </g>
  );
};
