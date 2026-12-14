import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { FAMILY } from '../theme';
import type { Style } from '../styles';

/**
 * Lines of type whose words drop into place like blocks, each on its own frame (a narration cue). Lines are
 * broken by hand in the config, never left to wrap.
 */
export const DropText: React.FC<{
  lines: string[];
  /** One frame per word, all lines in order; a short list repeats its last frame. */
  at: number[];
  size: number;
  weight: number;
  color: string;
  style: Style;
  tracking?: string;
  leading?: number;
}> = ({ lines, at, size, weight, color, style, tracking = '-0.03em', leading = 0.98 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  let i = 0;
  return (
    <div style={{ fontFamily: FAMILY, fontWeight: weight, fontSize: size, lineHeight: leading, letterSpacing: tracking, color }}>
      {lines.map((line, li) => (
        <div key={li} style={{ whiteSpace: 'nowrap' }}>
          {line.split(' ').map((word, wi) => {
            const start = at[Math.min(i, at.length - 1)] ?? 0;
            i += 1;
            const f = frame - start;
            const p = f < 0 ? 0 : spring({ frame: f, fps, config: style.spring });
            const opacity = interpolate(f, [0, 2], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
            return (
              <span key={wi} style={{
                display: 'inline-block', marginRight: wi < line.split(' ').length - 1 ? '0.26em' : 0,
                transform: `translateY(${-(1 - p) * size * 0.55}px)`, opacity,
              }}>
                {word}
              </span>
            );
          })}
        </div>
      ))}
    </div>
  );
};
