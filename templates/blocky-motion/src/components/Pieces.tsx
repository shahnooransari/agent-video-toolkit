import React from 'react';
import { spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { Block } from './Block';
import { BLOCK_COLORS, BUTTON, FAMILY, HEAVY, OUTLINE } from '../theme';
import type { Style } from '../styles';

/** Three blocks that stack, one after another, from `at`: the "build it" beat. */
export const BuildStack: React.FC<{ x: number; y: number; size: number; at: number; style: Style }> = ({ x, y, size, at, style }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const d = size * 0.22;
  return (
    <svg width={size + d + 8} height={size * 3 + d + 8} viewBox={`-4 ${-size * 3 - d - 4} ${size + d + 8} ${size * 3 + d + 8}`}
      style={{ position: 'absolute', left: x - size / 2, top: y - size * 3 - d - 4, overflow: 'visible' }}>
      {BLOCK_COLORS.map((color, i) => {
        const f = frame - (at + i * 4);
        if (f < 0) return null;
        const p = spring({ frame: f, fps, config: style.spring });
        const dy = -(1 - p) * size * 4;
        return (
          <g key={i} transform={`translate(0 ${dy})`}>
            <Block x={0} y={-size * (i + 1)} w={size} h={size} d={d} color={color} stroke={Math.max(2, size * 0.05)} />
          </g>
        );
      })}
    </svg>
  );
};

/** Viewfinder corners that snap around a box on `at`: the "frame it" beat. */
export const FrameCorners: React.FC<{ x: number; y: number; w: number; h: number; color: string; at: number; style: Style }> = ({
  x, y, w, h, color, at, style,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (frame < at) return null;
  const p = spring({ frame: frame - at, fps, config: { ...style.spring, damping: style.spring.damping + 3 } });
  const scale = 1.35 - 0.35 * p;
  const t = Math.max(10, Math.min(w, h) * 0.045);
  const a = Math.min(w, h) * 0.22;
  const corner = (sx: number, sy: number) =>
    `M ${sx * (w / 2)} ${sy * (h / 2)} h ${-sx * a} v ${-sy * t} h ${sx * (a - t)} v ${-sy * (a - t)} h ${-sx * t} Z`;
  return (
    <svg width={w} height={h} viewBox={`${-w / 2} ${-h / 2} ${w} ${h}`}
      style={{ position: 'absolute', left: x, top: y, overflow: 'visible', transform: `scale(${scale})` }}>
      {[[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([sx, sy], i) => (
        <path key={i} d={corner(sx, sy)} fill={color} />
      ))}
    </svg>
  );
};

/** A block button that drops in on `at` and is pressed on `pressAt`: its face sinks and the label changes. */
export const SubscribeBlock: React.FC<{
  x: number; y: number; w: number; label: string; pressed: string; fontSize: number; at: number; pressAt: number; style: Style;
}> = ({ x, y, w, label, pressed, fontSize, at, pressAt, style }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (frame < at) return null;
  const h = fontSize * 2.4;
  const d = h * 0.24;
  const p = spring({ frame: frame - at, fps, config: style.spring });
  const isPressed = frame >= pressAt;
  const press = isPressed ? Math.min(1, (frame - pressAt) / 3) : 0;
  const depth = d * (1 - 0.7 * press);
  const sink = (d - depth);
  const face = isPressed ? BUTTON.pressed : BUTTON.face;
  return (
    <svg width={w + d + 10} height={h + d + 10} viewBox={`-5 ${-d - 5} ${w + d + 10} ${h + d + 10}`}
      style={{ position: 'absolute', left: x, top: y - d - 5 - (1 - p) * 600, overflow: 'visible' }}>
      <g transform={`translate(0 ${sink})`}>
        <Block x={0} y={0} w={w} h={h} d={depth} color={face} stroke={Math.max(3, h * 0.035)} outline={OUTLINE} />
        <text x={w / 2} y={h / 2} dominantBaseline="central" textAnchor="middle"
          fill={isPressed ? BUTTON.pressedLabel : BUTTON.label}
          style={{ fontFamily: FAMILY, fontWeight: HEAVY, fontSize, letterSpacing: '0.03em' }}>
          {isPressed ? pressed : label}
        </text>
      </g>
    </svg>
  );
};
