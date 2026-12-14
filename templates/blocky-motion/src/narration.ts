/**
 * The narration's word timings as cues. public/audio/narration.words.json is a list of {text, start, end} in
 * seconds: `voiceover.py --words` writes it with the take, and the ElevenLabs connector returns the same list
 * with each speech generation. Audio tags such as "[excited]" are dropped. Any other source works if it writes
 * the same shape.
 */
import words from '../public/audio/narration.words.json';
import { voice, type CaptionWord } from '../../../lib/components/cues';
import { CONFIG, type Cue } from './config';

export const FPS = 30;
type Word = { text: string; start: number; end: number; type?: string };

export const CAPTIONS: CaptionWord[] = (words as Word[])
  .filter((w) => (w.type ?? 'word') === 'word' && !/^\[.*\]$/.test(w.text.trim()))
  .map((w) => ({ text: w.text, startMs: Math.round(w.start * 1000), endMs: Math.round(w.end * 1000) }));

const VOICE = voice([{ file: 'narration', at: CONFIG.voice.startFrame, captions: CAPTIONS }], FPS);

/** The frame a narration word starts on (or ends on, with edge 'end'). Throws if the narration lacks it. */
export const at = ([word, nth]: Cue, edge: 'start' | 'end' = 'start'): number => VOICE.cue(word, { nth, edge });

export const LENGTH = CONFIG.lengthSeconds * FPS;
export const VOICE_START = CONFIG.voice.startFrame;
export const VOICE_END = VOICE_START + Math.round(((CAPTIONS[CAPTIONS.length - 1]?.endMs ?? 0) * FPS) / 1000);

if (VOICE_END > LENGTH - FPS) {
  throw new Error(
    `The narration ends on frame ${VOICE_END}, too close to the end (${LENGTH}). ` +
      `Raise CONFIG.lengthSeconds or shorten the script.`,
  );
}
