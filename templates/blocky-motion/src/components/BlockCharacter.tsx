import React from 'react';
import { Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { Block } from './Block';
import { castColors, OUTLINE } from '../theme';
import type { Style } from '../styles';

/**
 * An original cube-built character, drawn in SVG from blocks: legs, a torso, arms, a big head, hair or a cap.
 * Everything it does starts on a frame the scene passes in (a narration cue), so the acting follows the voice.
 */
type Props = {
  /** A key of brand.json `cast` (pip, bolt). */
  name: string;
  /** Feet centre in the frame, px. */
  x: number;
  y: number;
  /** Height from the feet to the top of the head, px. */
  height: number;
  /** 1 turns it a little to the right, -1 to the left. */
  facing?: 1 | -1;
  /** Frame the first block drops; leave out for a character already built. */
  assembleAt?: number;
  /** Frame it jumps in from below the frame. */
  enterAt?: number;
  smileAt?: number;
  jumpAt?: number[];
  waveAt?: number;
  blinkAt?: number[];
  style: Style;
};

const U = 17; // the character is 17 units tall
// Front faces in units, feet centre at (0, 0), y down.
const PART = {
  legL: { x: -2.7, y: -3.2, w: 2.45, h: 2.3 },
  legR: { x: 0.25, y: -3.2, w: 2.45, h: 2.3 },
  shoeL: { x: -2.75, y: -0.95, w: 2.55, h: 0.95 },
  shoeR: { x: 0.2, y: -0.95, w: 2.55, h: 0.95 },
  torso: { x: -3.1, y: -7.9, w: 6.2, h: 4.75 },
  sleeveL: { x: -4.95, y: -7.9, w: 1.85, h: 3.1 },
  handL: { x: -4.95, y: -4.8, w: 1.85, h: 1.15 },
  sleeveR: { x: 3.1, y: -7.9, w: 1.85, h: 3.1 },
  handR: { x: 3.1, y: -4.8, w: 1.85, h: 1.15 },
  head: { x: -3.6, y: -15.0, w: 7.2, h: 6.9 },
};
const SHOULDER_L = { x: -4.0, y: -7.5 };
const SHOULDER_R = { x: 4.0, y: -7.5 };

export const BlockCharacter: React.FC<Props> = ({
  name, x, y, height, facing = 1, assembleAt, enterAt, smileAt, jumpAt = [], waveAt, blinkAt = [], style,
}) => {
  const frame = useCurrentFrame();
  const { fps, height: H } = useVideoConfig();
  const c = castColors(name);
  const s = height / U; // px per unit

  // Assembly: each block drops from above on its own spring, legs first.
  const drop = (delay: number) => {
    if (assembleAt === undefined) return { dy: 0, show: true };
    const f = frame - (assembleAt + delay);
    if (f < 0) return { dy: 0, show: false };
    const p = spring({ frame: f, fps, config: style.spring });
    return { dy: -(1 - p) * 24, show: true };
  };
  const order = { leg: 0, shoe: 0, torso: 4, arms: 7, head: 10, top: 13 };
  const built = assembleAt === undefined ? -Infinity : assembleAt + order.top + 10;

  // Entering from below: up past its spot and down onto it.
  let enterDy = 0;
  let visible = true;
  if (enterAt !== undefined) {
    const t = (frame - enterAt) / 20;
    if (t < 0) visible = false;
    else if (t < 0.55) enterDy = interpolate(t, [0, 0.55], [(H - y) / s + U, -3], { easing: Easing.out(Easing.quad) });
    else if (t < 1) enterDy = interpolate(t, [0.55, 1], [-3, 0], { easing: Easing.in(Easing.quad) });
  }

  // Jumps: a crouch, an arc with the arms up, a squash on landing.
  let jumpDy = 0;
  let armsUp = 0;
  let squash = 1;
  for (const j of jumpAt) {
    const t = (frame - j) / 16;
    if (t >= -0.2 && t < 0) squash = Math.min(squash, 0.93);
    if (t >= 0 && t <= 1) {
      jumpDy = -Math.sin(Math.PI * t) * 5.5;
      armsUp = Math.max(armsUp, Math.sin(Math.PI * Math.min(1, t * 1.4)));
    }
    if (t > 1 && t < 1.35) squash = Math.min(squash, 1 - 0.08 * Math.sin(Math.PI * ((t - 1) / 0.35)));
  }
  if (enterAt !== undefined) {
    const t = (frame - enterAt) / 20;
    if (t >= 0 && t < 0.8) armsUp = Math.max(armsUp, 1);
    if (t >= 1 && t < 1.35) squash = Math.min(squash, 1 - 0.09 * Math.sin(Math.PI * ((t - 1) / 0.35)));
  }

  // Idle bob once built, a wave, blinks, and a smile that opens on its cue.
  const settled = assembleAt === undefined || frame > built;
  const bob = settled ? Math.sin((frame + (facing > 0 ? 0 : 7)) / 7) * 0.16 * style.bob : 0;
  let wave = 0;
  if (waveAt !== undefined && frame >= waveAt && frame < waveAt + 30) {
    const t = (frame - waveAt) / 30;
    wave = Math.sin(Math.PI * t) * (1 + 0.25 * Math.sin((frame - waveAt) * 0.7));
  }
  const blink = blinkAt.some((b) => frame >= b && frame < b + 3) ? 0.15 : 1;
  const smile = smileAt === undefined ? 1 : interpolate(frame, [smileAt, smileAt + 6], [0, 1], {
    extrapolateLeft: 'clamp', extrapolateRight: 'clamp',
  });

  if (!visible) return null;
  const legs = drop(order.leg);
  const torso = drop(order.torso);
  const arms = drop(order.arms);
  const head = drop(order.head);
  const top = drop(order.top);
  const armAngleL = -160 * armsUp;
  const armAngleR = -160 * armsUp - 110 * wave;
  const dLimb = 0.55;
  const dBody = 0.7;
  const dHead = 0.95;
  const ink = 0.34;

  const mouthY = -9.7;
  const mouthCtrl = mouthY + 1.4 * smile;

  return (
    <svg
      viewBox={`-7 -${U + 1.5} 14 ${U + 2.5}`}
      width={14 * s}
      height={(U + 2.5) * s}
      style={{ position: 'absolute', left: x - 7 * s, top: y - (U + 1.5) * s, overflow: 'visible' }}
    >
      <g transform={`translate(0 ${enterDy + jumpDy + bob}) scale(${facing} ${squash})`}>
        {arms.show && (
          <g transform={`translate(0 ${arms.dy}) rotate(${armAngleL} ${SHOULDER_L.x} ${SHOULDER_L.y})`}>
            <Block {...PART.sleeveL} d={dLimb} color={c.shirt} stroke={ink} />
            <Block {...PART.handL} d={dLimb} color={c.skin} stroke={ink} />
          </g>
        )}
        {legs.show && (
          <g transform={`translate(0 ${legs.dy})`}>
            <Block {...PART.legL} d={dLimb} color={c.pants} stroke={ink} />
            <Block {...PART.legR} d={dLimb} color={c.pants} stroke={ink} />
            <Block {...PART.shoeL} d={dLimb} color={c.shoes} stroke={ink} />
            <Block {...PART.shoeR} d={dLimb} color={c.shoes} stroke={ink} />
          </g>
        )}
        {torso.show && (
          <g transform={`translate(0 ${torso.dy})`}>
            <Block {...PART.torso} d={dBody} color={c.shirt} stroke={ink} />
          </g>
        )}
        {arms.show && (
          <g transform={`translate(0 ${arms.dy}) rotate(${armAngleR} ${SHOULDER_R.x} ${SHOULDER_R.y})`}>
            <Block {...PART.sleeveR} d={dLimb} color={c.shirt} stroke={ink} />
            <Block {...PART.handR} d={dLimb} color={c.skin} stroke={ink} />
          </g>
        )}
        {head.show && (
          <g transform={`translate(0 ${head.dy})`}>
            <Block {...PART.head} d={dHead} color={c.skin} stroke={ink} />
            <g fill={OUTLINE}>
              <rect x={-2.1} y={-12.7 + 0.9 * (1 - blink)} width={0.95} height={1.8 * blink} rx={0.22} />
              <rect x={1.0} y={-12.7 + 0.9 * (1 - blink)} width={0.95} height={1.8 * blink} rx={0.22} />
            </g>
            <path
              d={`M -1.3 ${mouthY} Q 0 ${mouthCtrl} 1.3 ${mouthY}`}
              fill={smile > 0.5 ? OUTLINE : 'none'}
              stroke={OUTLINE}
              strokeWidth={0.42}
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </g>
        )}
        {top.show && (
          <g transform={`translate(0 ${top.dy})`}>
            {c.hat ? (
              <>
                <Block x={-3.8} y={-16.2} w={7.6} h={2.6} d={dHead} color={c.hat} stroke={ink} />
                <Block x={-0.6} y={-13.95} w={6.0} h={0.8} d={dLimb} color={c.hat} stroke={ink} />
              </>
            ) : (
              <>
                <Block x={-3.8} y={-16.0} w={7.6} h={2.3} d={dHead} color={c.hair ?? OUTLINE} stroke={ink} />
                <Block x={-3.8} y={-13.75} w={1.3} h={2.4} d={dLimb} color={c.hair ?? OUTLINE} stroke={ink} />
                <Block x={-2.5} y={-13.75} w={2.6} h={0.75} d={dLimb} color={c.hair ?? OUTLINE} stroke={ink} />
              </>
            )}
          </g>
        )}
      </g>
    </svg>
  );
};
