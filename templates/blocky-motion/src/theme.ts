/**
 * design.md as code: the fields, the type family and weights, the cast's colours. Values come from the brand
 * (brand.json `fields` and `cast`), with defaults so another brand without them still renders.
 */
import { continueRender, delayRender, staticFile } from 'remotion';
import { BRAND } from './brand';

export type FieldName = 'yellow' | 'blue' | 'ink' | 'paper';
export type Field = { ground: string; ink: string; accent: string; hair: string };

const DEFAULT_FIELDS: Record<FieldName, Field> = {
  yellow: { ground: '#FFC21A', ink: '#14161C', accent: '#14161C', hair: 'rgba(20, 22, 28, 0.12)' },
  blue: { ground: '#2563EB', ink: '#FFFFFF', accent: '#FFC21A', hair: 'rgba(255, 255, 255, 0.12)' },
  ink: { ground: '#14161C', ink: '#FFFFFF', accent: '#E8483B', hair: 'rgba(255, 255, 255, 0.08)' },
  paper: { ground: '#FFF8E7', ink: '#14161C', accent: '#E8483B', hair: 'rgba(20, 22, 28, 0.10)' },
};
const ownFields = (BRAND as unknown as { fields?: Partial<Record<FieldName, Partial<Field>>> }).fields ?? {};
export const FIELDS = Object.fromEntries(
  (Object.keys(DEFAULT_FIELDS) as FieldName[]).map((k) => [k, { ...DEFAULT_FIELDS[k], ...(ownFields[k] ?? {}) }]),
) as Record<FieldName, Field>;

/** Ink that outlines blocks on every field (on the ink field it disappears, which is fine). */
export const OUTLINE = '#14161C';

export type CastColors = { skin: string; shirt: string; pants: string; shoes: string; hair?: string; hat?: string };
const DEFAULT_CAST: Record<string, CastColors> = {
  pip: { skin: '#F4C9A0', hair: '#3B2A20', shirt: '#E8483B', pants: '#2B2F3A', shoes: '#14161C' },
  bolt: { skin: '#8A5A3B', hat: '#FFC21A', shirt: '#2FB36B', pants: '#23262F', shoes: '#14161C' },
};
const ownCast = (BRAND as unknown as { cast?: Record<string, CastColors | string> }).cast ?? {};
export const castColors = (name: string): CastColors => {
  const own = ownCast[name];
  return typeof own === 'object' ? own : DEFAULT_CAST[name] ?? DEFAULT_CAST.pip;
};

/** Brand colours the build stack and the button use. */
const colors = BRAND.colors as Record<string, string>;
export const BLOCK_COLORS = [colors.primary ?? '#FFC21A', colors.accent ?? '#E8483B', colors.green ?? '#2FB36B'];
export const BUTTON = { face: colors.accent ?? '#E8483B', label: '#FFFFFF', pressed: '#F5F1E8', pressedLabel: '#14161C' };

export const FAMILY = `Rubik, ${BRAND.fonts.primary}`;
const weights = (BRAND.fonts as { weights?: { heading?: number; body?: number } }).weights ?? {};
export const HEAVY = weights.heading ?? 900;
export const MEDIUM = weights.body ?? 600;

let requested = false;
/** Load the bundled Rubik once, holding the render until it is ready, so every machine renders the same. */
export const loadFonts = () => {
  if (requested || typeof document === 'undefined' || typeof FontFace === 'undefined') return;
  requested = true;
  const handle = delayRender('Loading Rubik');
  const faces: [number, string][] = [
    [600, staticFile('fonts/rubik/Rubik-SemiBold.woff2')],
    [900, staticFile('fonts/rubik/Rubik-Black.woff2')],
  ];
  Promise.all(faces.map(([w, url]) => new FontFace('Rubik', `url(${url})`, { weight: String(w) }).load().then((f) => document.fonts.add(f))))
    .catch((err) => console.warn('Rubik did not load, using the fallback', err))
    .finally(() => continueRender(handle));
};

/** A lighter or darker step of a colour, for the top and side faces of a block (flat fills, no gradients). */
export const shade = (hex: string, amount: number): string => {
  const n = parseInt(hex.replace('#', ''), 16);
  const ch = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((c) =>
    Math.round(amount >= 0 ? c + (255 - c) * amount : c * (1 + amount)),
  );
  return `#${ch.map((c) => c.toString(16).padStart(2, '0')).join('')}`;
};
