/** Styles: which field each act gets, how springy things land, and how acts change. */
import type { FieldName } from './theme';

export type StyleId = 'pop' | 'calm' | 'night';
export type Style = {
  /** One field per act: welcome, story, call to action. Neighbours differ in lightness. */
  fields: [FieldName, FieldName, FieldName];
  /** Remotion spring for landings: low damping bounces. */
  spring: { damping: number; stiffness: number; mass: number };
  /** 'blocks': the next field fills in square by square (hard edges); 'cut': a plain hard cut. */
  change: 'blocks' | 'cut';
  /** Idle bob of the cast and float of the mark, 0 to 1. */
  bob: number;
};

export const STYLES: Record<StyleId, Style> = {
  pop: { fields: ['yellow', 'blue', 'ink'], spring: { damping: 11, stiffness: 170, mass: 0.9 }, change: 'blocks', bob: 1 },
  calm: { fields: ['paper', 'blue', 'ink'], spring: { damping: 20, stiffness: 120, mass: 1 }, change: 'cut', bob: 0.4 },
  night: { fields: ['ink', 'blue', 'yellow'], spring: { damping: 13, stiffness: 160, mass: 0.9 }, change: 'blocks', bob: 0.8 },
};

export const STYLE_IDS = Object.keys(STYLES) as StyleId[];
