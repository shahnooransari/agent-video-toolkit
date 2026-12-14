import React from 'react';
import { useCurrentFrame } from 'remotion';
import { Baseplate } from '../components/Baseplate';
import { BlockCharacter } from '../components/BlockCharacter';
import { BlockMark } from '../components/BlockMark';
import { DropText } from '../components/DropText';
import { BuildStack, FrameCorners, SubscribeBlock } from '../components/Pieces';
import { CONFIG } from '../config';
import type { Format, Layout } from '../formats';
import type { Style } from '../styles';
import { HEAVY, MEDIUM, type Field } from '../theme';
import { CUE } from '../timeline';

export type ActProps = { f: Format; L: Layout; field: Field; style: Style; cell: number };

const TextBox: React.FC<{ L: Layout; children: React.ReactNode }> = ({ L, children }) => (
  <div style={{
    position: 'absolute', left: L.text.x, top: L.text.y, width: L.text.w, height: L.text.h,
    display: 'flex', flexDirection: 'column', justifyContent: L.landscape ? 'center' : 'flex-start',
  }}>
    {children}
  </div>
);

/** Act 1: the mark is on screen from the first frame and answers the channel name, which lands word by word. */
export const Welcome: React.FC<ActProps> = ({ f, L, field, style, cell }) => {
  const size = Math.min(L.stage.w, L.stage.h) * 0.92;
  return (
    <Baseplate field={field} cell={cell} edge={L.edge}>
      <BlockMark x={L.stage.x + (L.stage.w - size) / 2} y={L.stage.y + (L.stage.h - size) / 2} size={size}
        field={field} style={style} hop={[CUE.title[0], CUE.title[1] + 4]} snapAt={CUE.title[1]} />
      <TextBox L={L}>
        <DropText lines={[CONFIG.text.welcome]} at={[CUE.welcome]} size={f.type.title} weight={MEDIUM}
          color={field.ink} style={style} tracking="-0.01em" />
        <div style={{ height: f.type.title * 0.3 }} />
        <DropText lines={CONFIG.text.title} at={CUE.title} size={f.type.display} weight={HEAVY} color={field.ink}
          style={style} />
      </TextBox>
    </Baseplate>
  );
};

/** Act 2: the cast drops in block by block, then builds, frames and plays on the beats. */
export const Story: React.FC<ActProps> = ({ f, L, field, style, cell }) => {
  const frame = useCurrentFrame();
  const h = L.cast;
  const stack = h * 0.2;
  const gap = h * 0.12;
  const cx = L.stage.x + L.stage.w / 2;
  const feet = L.stage.y + L.stage.h * 0.92;
  const half = stack / 2 + gap + h * 0.31;
  const [build, frameIt, play] = CUE.beats;
  const beat = frame >= play ? 2 : frame >= frameIt ? 1 : frame >= build ? 0 : -1;
  const pad = h * 0.1;
  const boxW = half * 2 + h * 0.62 + pad * 2;
  const boxH = h * 1.08 + pad * 2;
  return (
    <Baseplate field={field} cell={cell} edge={L.edge}>
      <BuildStack x={cx} y={feet} size={stack} at={build} style={style} />
      <BlockCharacter name={CONFIG.cast[0]} x={cx - half} y={feet} height={h} facing={1} style={style}
        assembleAt={CUE.assemble} smileAt={CUE.smile} jumpAt={[play]} blinkAt={[CUE.smile + 22]} />
      <BlockCharacter name={CONFIG.cast[1]} x={cx + half} y={feet} height={h} facing={-1} style={style}
        assembleAt={CUE.assemble + 6} smileAt={CUE.smile + 2} jumpAt={[play + 3]} blinkAt={[CUE.smile + 30]} />
      <FrameCorners x={cx - boxW / 2} y={feet - boxH + pad} w={boxW} h={boxH} color={field.accent} at={frameIt}
        style={style} />
      <TextBox L={L}>
        {beat < 0 ? (
          <DropText lines={CONFIG.text.story} at={CUE.story} size={f.type.figure} weight={HEAVY} color={field.ink}
            style={style} />
        ) : (
          <DropText key={beat} lines={[CONFIG.text.beats[beat]]} at={[CUE.beats[beat]]} size={f.type.figure}
            weight={HEAVY} color={field.ink} style={style} />
        )}
      </TextBox>
    </Baseplate>
  );
};

/** Act 3: the button drops and is pressed on its word, the cast jumps in, and the channel name closes. */
export const Subscribe: React.FC<ActProps> = ({ f, L, field, style, cell }) => {
  const frame = useCurrentFrame();
  const bw = Math.min(L.stage.w * 0.9, f.type.title * 12);
  const bx = L.stage.x + (L.stage.w - bw) / 2;
  const by = L.stage.y + L.stage.h * (L.landscape ? 0.14 : 0.06);
  const feet = L.stage.y + L.stage.h * 0.97;
  // The cast stands below the button with room for the arc they jump in on (3 of their 17 units).
  const below = feet - (by + f.type.title * 2.4) - L.stage.h * 0.05;
  const h = Math.min(L.cast * 0.85, below / (1 + 3 / 17));
  const cx = L.stage.x + L.stage.w / 2;
  const half = Math.min(L.stage.w * 0.3, h * 0.55);
  const signed = frame >= CUE.sign;
  return (
    <Baseplate field={field} cell={cell} edge={L.edge}>
      <SubscribeBlock x={bx} y={by} w={bw} label={CONFIG.text.button} pressed={CONFIG.text.pressed}
        fontSize={f.type.title} at={CUE.act3 + 2} pressAt={CUE.press} style={style} />
      <BlockCharacter name={CONFIG.cast[0]} x={cx - half} y={feet} height={h} facing={1} style={style}
        enterAt={CUE.jump} blinkAt={[CUE.jump + 34]} />
      <BlockCharacter name={CONFIG.cast[1]} x={cx + half} y={feet} height={h} facing={-1} style={style}
        enterAt={CUE.jump + 4} waveAt={CUE.jump + 26} />
      <TextBox L={L}>
        {signed ? (
          <DropText key="sign" lines={CONFIG.text.sign} at={[CUE.sign, CUE.sign + 3, CUE.sign + 6]}
            size={f.type.figure} weight={HEAVY} color={field.ink} style={style} />
        ) : (
          <DropText key="cta" lines={CONFIG.text.cta} at={CUE.cta} size={f.type.figure} weight={HEAVY}
            color={field.ink} style={style} />
        )}
      </TextBox>
    </Baseplate>
  );
};
