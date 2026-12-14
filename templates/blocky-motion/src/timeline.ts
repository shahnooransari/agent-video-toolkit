/** Every moment of the video as a frame, looked up from the narration's words (CONFIG.cues). */
import { CONFIG } from './config';
import { at, VOICE_END } from './narration';

export const CUE = {
  welcome: at(CONFIG.cues.welcome),
  title: CONFIG.cues.title.map((c) => at(c)),
  /** Acts change two frames before their first word. */
  act2: at(CONFIG.cues.story) - 2,
  story: CONFIG.cues.storyWords.map((c) => at(c)),
  assemble: at(CONFIG.cues.assemble) - 4,
  smile: at(CONFIG.cues.smile),
  beats: CONFIG.cues.beats.map((c) => at(c)),
  act3: at(CONFIG.cues.cta) - 2,
  cta: CONFIG.cues.ctaWords.map((c) => at(c)),
  press: at(CONFIG.cues.press) + 2,
  jump: at(CONFIG.cues.jump),
  /** The channel name replaces the call to action once the narration is done. */
  sign: VOICE_END + 8,
};

/** Where a landing makes its click: title words (the cube lands with "Frame"), the cast, each stacked block, the
 * corners, the button. */
export const SFX_FRAMES = [
  ...CUE.title.map((f) => f + 4),
  CUE.assemble + 12,
  CUE.assemble + 18,
  ...[0, 1, 2].map((i) => CUE.beats[0] + i * 4 + 5),
  CUE.beats[1] + 4,
  CUE.beats[2] + 16,
  CUE.act3 + 7,
  CUE.press,
  CUE.jump + 20,
].sort((a, b) => a - b);
