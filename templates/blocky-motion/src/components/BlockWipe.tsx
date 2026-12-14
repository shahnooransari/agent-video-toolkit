import React from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';

/**
 * The act change: the next field fills in square by square, corner to corner, over `frames` before `at`. Hard
 * edges, no fade; from `at` the next act's own ground takes over.
 */
export const BlockWipe: React.FC<{ at: number; frames: number; color: string; cell: number }> = ({ at, frames, color, cell }) => {
  const frame = useCurrentFrame();
  const { width: W, height: H } = useVideoConfig();
  const start = at - frames;
  if (frame < start || frame >= at) return null;
  const local = (frame - start + 1) / frames;
  const cols = Math.ceil(W / cell);
  const rows = Math.ceil(H / cell);
  const span = Math.max(1, cols + rows - 2);
  const squares: React.ReactNode[] = [];
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const order = (c + (rows - 1 - r)) / span;
      const s = Math.max(0, Math.min(1, (local - order * 0.65) / 0.35));
      if (s <= 0) continue;
      squares.push(
        <div key={`${r}-${c}`} style={{
          position: 'absolute', left: c * cell, top: r * cell, width: cell + 1, height: cell + 1,
          background: color, transform: `scale(${s})`,
        }} />,
      );
    }
  }
  return <div style={{ position: 'absolute', inset: 0 }}>{squares}</div>;
};
