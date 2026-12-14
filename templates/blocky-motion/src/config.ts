/**
 * The video in one place: length, style, the narration and music files, the words on screen and the
 * narration words each moment lands on. A new promo changes this file, public/audio and public/music,
 * not the scenes.
 */
import type { StyleId } from './styles';

/** A narration word and which time it is said (1 = first): ['frame', 2] is the second "frame". */
export type Cue = [word: string, nth: number];

export const CONFIG = {
  /** Total length. The narration has to end at least a second before it (checked at bundle time). */
  lengthSeconds: 10,
  /** 'pop' (yellow, blue, ink), 'calm' (paper, blue, ink) or 'night' (ink, blue, yellow); --props overrides it. */
  style: 'pop' as StyleId,
  voice: {
    /** The narration MP3 in public/, or null to render silent on the same timing. */
    file: null as string | null,
    /** Frame the narration starts on. Its word timings are public/audio/narration.words.json. */
    startFrame: 12,
  },
  music: {
    /**
     * A music bed in public/music/, or null. Not in public/audio/: `qc.py --fix` brings every file there to
     * the narration level, and a bed raised or cut by 3 dB upsets the mix below.
     */
    file: null as string | null,
    /**
     * Volume alone, and under the narration. Set for narration at -16 LUFS (`qc.py --fix`) and a bed near
     * -12.5 LUFS (what tools/music_gen.py gives): the bed sits about 12 dB under the voice.
     */
    volume: 0.5,
    underVoice: 0.16,
  },
  /** A short sound on each landing block, or null for none. */
  sfx: 'audio/sfx/block.wav' as string | null,
  sfxVolume: 0.28,
  text: {
    welcome: 'Welcome to',
    title: ['Block Frame', 'Studio'],
    story: ['Every block', 'tells a story'],
    beats: ['Build it.', 'Frame it.', 'Play it.'],
    cta: ['Hit subscribe', 'and jump in!'],
    button: 'SUBSCRIBE',
    pressed: 'SUBSCRIBED',
    sign: ['Block Frame', 'Studio'],
  },
  /** The cast in the story and the call to action: keys of brand.json `cast`. */
  cast: ['pip', 'bolt'] as [string, string],
  cues: {
    welcome: ['welcome', 1] as Cue,
    /** One word each for the title's words, in order. */
    title: [['block', 1], ['frame', 1], ['studio', 1]] as Cue[],
    /** The second act starts here; the story line's words land on their own words. */
    story: ['where', 1] as Cue,
    storyWords: [['every', 1], ['block', 2], ['tells', 1], ['a', 1], ['story', 1]] as Cue[],
    /** The cast drops in, block by block, and smiles. */
    assemble: ['block', 2] as Cue,
    smile: ['story', 1] as Cue,
    /** One cue per beat: build (a stack), frame (the corners close), play (the cast jumps). */
    beats: [['build', 1], ['frame', 2], ['play', 1]] as Cue[],
    /** The third act, the button press and the cast jumping in. */
    cta: ['hit', 1] as Cue,
    ctaWords: [['hit', 1], ['subscribe', 1], ['and', 1], ['jump', 1], ['in', 1]] as Cue[],
    press: ['subscribe', 1] as Cue,
    jump: ['jump', 1] as Cue,
  },
};
