import React from 'react';
import { AbsoluteFill, Audio, interpolate, Sequence, staticFile, useCurrentFrame } from 'remotion';
import { Story, Subscribe, Welcome } from './acts/Acts';
import { BlockWipe } from './components/BlockWipe';
import { CONFIG } from './config';
import { FORMATS, layoutFor, type FormatId } from './formats';
import { LENGTH, VOICE_END, VOICE_START } from './narration';
import { STYLES, type StyleId } from './styles';
import { FIELDS, loadFonts } from './theme';
import { CUE, SFX_FRAMES } from './timeline';

loadFonts();

export type VideoProps = { format: FormatId; style: StyleId };

/** Music sits under the narration and comes back up for the close, fading out over the last half second. */
const musicVolume = (f: number) => {
  const { volume, underVoice } = CONFIG.music;
  const v = interpolate(f, [VOICE_START - 6, VOICE_START, VOICE_END, VOICE_END + 10], [volume, underVoice, underVoice, volume], {
    extrapolateLeft: 'clamp', extrapolateRight: 'clamp',
  });
  return v * interpolate(f, [LENGTH - 15, LENGTH], [1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
};

export const BlockFrameVideo: React.FC<VideoProps> = ({ format, style }) => {
  const frame = useCurrentFrame();
  const f = FORMATS[format] ?? FORMATS['16x9'];
  const S = STYLES[style] ?? STYLES.pop;
  const [one, two, three] = S.fields.map((n) => FIELDS[n]);
  const cell = Math.round(Math.min(f.width, f.height) / 9);
  return (
    <AbsoluteFill style={{ backgroundColor: one.ground }}>
      {frame < CUE.act2 && <Welcome f={f} L={layoutFor(f, 0)} field={one} style={S} cell={cell} />}
      {frame >= CUE.act2 && frame < CUE.act3 && <Story f={f} L={layoutFor(f, 1)} field={two} style={S} cell={cell} />}
      {frame >= CUE.act3 && <Subscribe f={f} L={layoutFor(f, 2)} field={three} style={S} cell={cell} />}
      {S.change === 'blocks' && <BlockWipe at={CUE.act2} frames={8} color={two.ground} cell={cell} />}
      {S.change === 'blocks' && <BlockWipe at={CUE.act3} frames={8} color={three.ground} cell={cell} />}
      {CONFIG.voice.file && (
        <Sequence from={VOICE_START} name="Narration">
          <Audio src={staticFile(CONFIG.voice.file)} />
        </Sequence>
      )}
      {CONFIG.music.file && <Audio src={staticFile(CONFIG.music.file)} volume={musicVolume} name="Music" />}
      {CONFIG.sfx &&
        SFX_FRAMES.map((at, i) => (
          <Sequence key={i} from={at} durationInFrames={8} name={`Block ${i + 1}`}>
            <Audio src={staticFile(CONFIG.sfx as string)} volume={CONFIG.sfxVolume} />
          </Sequence>
        ))}
    </AbsoluteFill>
  );
};
