# Design: blocky-motion (pilot: the Block Frame Studio promo)

Source: ours (video-design act fields with the brand). Brand: `brands/block-frame-studio` (signal yellow
#FFC21A, blue #2563EB, red #E8483B, ink #14161C). The idea comes from the subject: a channel whose world is
built from blocks and filmed. Everything on screen is made of blocks and lands like one (a drop, a squash, a
click), the ground is a baseplate, and the mark is a cube in a viewfinder's corners, so "block" and "frame" are
both things you see.

## Acts

| Act | Says | Field (pop) |
| --- | --- | --- |
| Welcome | "Welcome to Block Frame Studio!" | yellow |
| Story | "Where every block tells a story. Build it, frame it, play it." | blue |
| Subscribe | "Hit subscribe and jump in!" | ink |

Fields change only at an act, through a block wipe (pop, night) or a hard cut (calm). The styles order the same
fields differently:

| Style | Welcome | Story | Subscribe | Act change | Springs |
| --- | --- | --- | --- | --- | --- |
| pop | yellow | blue | ink | blocks | bouncy (damping 11) |
| calm | paper | blue | ink | cut | settled (damping 20) |
| night | ink | blue | yellow | blocks | bouncy (damping 13) |

## Fields

| Field | Ground | Ink | Accent | Hairline |
| --- | --- | --- | --- | --- |
| yellow | #FFC21A | #14161C | #14161C | ink 12% |
| blue | #2563EB | #FFFFFF | #FFC21A | white 12% |
| ink | #14161C | #FFFFFF | #E8483B | white 8% |
| paper | #FFF8E7 | #14161C | #E8483B | ink 10% |

Light, mid, dark: neighbours always differ in lightness. The accent is the frame corners in Story. The button is
red with a white label and turns off-white (#F5F1E8) with an ink label when pressed, so "subscribed" reads as done,
not disabled. Every block has an ink outline, so a yellow cap still reads on the yellow field.

## Type

Family: Rubik (bundled, `public/fonts/rubik`, OFL), weights 900 / 600. Three steps in use, five defined:

| Format | display | figure | title | label | note |
| --- | --- | --- | --- | --- | --- |
| 16x9 | 150 | 112 | 64 | 34 | 28 |
| 9x16 | 140 | 112 | 64 | 34 | 28 |
| 1x1 | 116 | 92 | 56 | 32 | 28 |
| 4x5 | 120 | 96 | 58 | 32 | 28 |

Display tracking -0.03em, leading 0.98. "Welcome to" is title at 600; the name is display at 900; the story,
the beats, the call to action and the sign are figure at 900; the button label is title at 900. Lines are
broken by hand in `src/config.ts` and never wrap.

## Ground

The baseplate: hairlines on a square grid, one cell a ninth of the short side (120 px at 1080), aligned to the
title edge, on every act. The cast, the stack and the button stand on it.

## Layout

Title edge: 8% of the width, every act. Landscape: text left (56%, 44%, 40% of the width per act, vertically
centred), the stage right. Portrait and square: text at the top, the stage under it; on 9:16 the stage ends at
80% of the height so the bottom fifth stays clear for the Shorts and Reels buttons.

## Motion

Every change lands on the word that names it (a narration cue, `src/config.ts`). Things drop and land; nothing
fades out (acts change by wipe or cut).

| What | Entrance |
| --- | --- |
| A word | drops 0.55 of its size into place on its own word, on the style's spring, opacity over 2 frames |
| The mark | whole from the first frame (the cover on Shorts and Reels); the cube floats, hops on "Block" and lands with "Frame", squashing from its base, as the corners pull out and snap shut |
| The cast | each part drops on its own spring (legs, torso, arms, head, then hair or cap, 3 or 4 frames apart), then idles, blinks, smiles on "story", jumps on "play" |
| A stacked block | drops, 4 frames apart |
| The frame corners | snap from 135% onto the cast on "frame" |
| The button | drops, then sinks and changes on "subscribe" |
| An act change | the next field fills in square by square on the diagonal over 8 frames (pop, night) |

A click (`public/audio/sfx/block.wav`) marks each landing: title words, the cast, each stacked block, the
corners, the button.

## Rules turned off

- Display at 150 rather than 200 or more: "Block Frame" has to fit one line in the landscape text column
  beside the mark.
- The act change is the template's own block wipe rather than `wipe()`: hard edged, as the rule asks, but
  made of the subject's blocks.
