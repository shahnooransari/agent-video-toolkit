import React from 'react';
import { AbsoluteFill } from 'remotion';
import type { Field } from '../theme';

/**
 * A flat field with the blocky world's baseplate grid in hairlines: the subject's own structure as the ground,
 * offset so a grid line runs along the title edge.
 */
export const Baseplate: React.FC<{ field: Field; cell: number; edge: number; children?: React.ReactNode }> = ({
  field,
  cell,
  edge,
  children,
}) => {
  const id = `plate-${field.ground.replace('#', '')}-${Math.round(cell)}`;
  return (
    <AbsoluteFill style={{ backgroundColor: field.ground }}>
      <svg width="100%" height="100%" style={{ position: 'absolute', inset: 0 }}>
        <defs>
          <pattern id={id} width={cell} height={cell} patternUnits="userSpaceOnUse" x={edge % cell} y={0}>
            <path d={`M ${cell} 0 L 0 0 0 ${cell}`} fill="none" stroke={field.hair} strokeWidth={2} />
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill={`url(#${id})`} />
      </svg>
      {children}
    </AbsoluteFill>
  );
};
