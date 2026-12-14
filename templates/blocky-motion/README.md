# blocky-motion: a channel promo built from blocks

A 10 second intro or promo for a channel whose world is made of blocks: one narrated line in three acts, every
moment landing on the word that names it. Ships as the Block Frame Studio promo (`brands/block-frame-studio`),
in four formats and three styles. The look is in `design.md`.

| Act | The sample says | What happens |
| --- | --- | --- |
| Welcome | "Welcome to Block Frame Studio!" | The mark is on screen from the first frame, so a Short's cover is the logo. Its cube hops on "Block" and lands with "Frame" as the corners snap shut; the name lands word by word. |
| Story | "Where every block tells a story. Build it, frame it, play it." | The cast (Pip and Bolt) drops in block by block and smiles on "story". A stack builds, corners close round the cast, the cast jumps: one beat a word. |
| Subscribe | "Hit subscribe and jump in!" | A button drops and is pressed on "subscribe", the cast jumps in on "jump", and the channel name closes. |

| Composition | Size | Use |
| --- | --- | --- |
| `BlockFrame-16x9` | 1920x1080 | YouTube |
| `BlockFrame-9x16` | 1080x1920 | Shorts, Reels, TikTok (the bottom fifth stays clear for their buttons) |
| `BlockFrame-1x1` | 1080x1080 | feeds |
| `BlockFrame-4x5` | 1080x1350 | feeds |

Styles (`style` prop, or `CONFIG.style`): `pop` (yellow, blue, ink; block wipes; bouncy), `calm` (paper, blue,
ink; hard cuts; settled), `night` (ink, blue, yellow; block wipes).

## Making one

```bash
# 1. copy it two levels down (it imports ../../../lib and ../../../brands), without node_modules
mkdir -p projects/my-promo
tar -C templates/blocky-motion --exclude=node_modules --exclude=out -cf - . | tar -C projects/my-promo -xf -
(cd projects/my-promo && npm ci)

# 2. lint the script before it is voiced: one short line per act, the brand's house style
uv run tools/copy_lint.py --brand block-frame-studio --text "Welcome to Block Frame Studio! ..."
```

3. **Voice it with word timings.** One command through the ElevenLabs API (`ELEVENLABS_API_KEY`) writes the take
   and its timings, with the voice in `brands/block-frame-studio/voice.json` (Luke, `eleven_v4`). Start the script
   with an `[excited]` tag.
   ```bash
   uv run tools/voiceover.py --brand block-frame-studio --script projects/my-promo/narration.txt \
     --output projects/my-promo/public/audio/narration.mp3 \
     --words projects/my-promo/public/audio/narration.words.json
   ```
   Luke is a library voice, so the key has to be a paid account's. The ElevenLabs connector in the Claude app
   gives the same: `creative_generate_speech` returns each take with a `words` list; save the MP3 and the list
   under those two names. Any other voice works if its timings are written in the same shape: a list of
   `{"text", "start", "end"}` in seconds. Audio tags such as `[excited]` are dropped.
4. **Point the cues at the words** in `src/config.ts` (`cues`): each moment names a narration word and which time
   it is said, so `['frame', 2]` is the second "frame". A word the narration lacks stops the bundle with its
   name, so a new script can't drift out of sync unnoticed. Change the words on screen (`text`) to match.
5. **Music** (optional): a bed in `public/music/`, set in `music.file`.
   ```bash
   uv run tools/music_gen.py --prompt "upbeat playful chiptune intro, punchy drums, instrumental" \
     --duration 12 --bpm 128 --cloud modal --output projects/my-promo/public/music/bed.mp3
   ```
   It stays out of `public/audio/` because `qc.py --fix` levels every file there as narration. The volumes in
   `CONFIG.music` put a bed from `music_gen.py` (about -12.5 LUFS) some 12 dB under narration at -16 LUFS.
6. **Check, render, check.**
   ```bash
   uv run tools/qc.py --project projects/my-promo --fix          # narration to -16 LUFS (original in .qc-backup/)
   uv run tools/qc.py --project projects/my-promo --layout --composition BlockFrame-9x16   # text in the frame
   cd projects/my-promo
   npm run render -- --concurrency=4                              # out/block-frame-16x9.mp4
   npm run render:vertical -- --concurrency=4                     # out/block-frame-9x16.mp4
   cd ../..
   uv run tools/qc.py --project projects/my-promo --render projects/my-promo/out/block-frame-16x9.mp4 --fix
   uv run tools/contact_sheet.py projects/my-promo/out/block-frame-16x9.loudnorm.mp4 --at 0,1.6,4.6,6.3,8.4,9.6
   ```
   `--fix` writes `<name>.loudnorm.mp4` at -14 LUFS: that is the file to publish. `--layout` needs
   `cd playwright && npm ci` once. Another style: `npx remotion render src/index.ts BlockFrame-16x9 out/night.mp4
   --props='{"format":"16x9","style":"night"}'`.

The fonts are bundled, so a render needs no network; it renders in a Claude Code cloud session as it is
(`docs/cloud.md`). There, `npm run studio` serves on the container's localhost, which your browser can't reach:
look at stills (`npm run still`), contact sheets and `qc.py --layout` instead.

## Timing

30 fps, 10 s (`lengthSeconds`). The narration starts on frame 12 and has to end a second before the end, which
the bundle checks. About 22 words read at 160 wpm fill it; a longer line needs a longer `lengthSeconds`. Acts
change two frames before their first word, and the channel name replaces the call to action 8 frames after the
last word.

What `qc.py --render` says about the sample, and why it stays: on 9:16 it warns that "the first shot runs over 10
s". It counts hard cuts only, and a block wipe changes the field square by square over 8 frames. The acts do
change at 2.6 s and 6.9 s; style `calm` cuts hard and passes the check.

## Files

| File | What it holds |
| --- | --- |
| `src/config.ts` | length, style, the audio files, the words on screen, the cues: what a new promo edits, with `public/` |
| `src/narration.ts` | the word timings as cues (`at(['frame', 2])`), and the length check |
| `src/timeline.ts` | every moment as a frame, and where the clicks go |
| `src/formats.ts` | the four formats: type sizes, the text and stage boxes for each act |
| `src/styles.ts` | `pop`, `calm`, `night` |
| `src/theme.ts` | fields and cast colours from the brand (with defaults), the fonts |
| `src/acts/Acts.tsx` | the three acts |
| `src/components/` | `Baseplate` (the ground), `Block`, `BlockCharacter` (the cast), `BlockMark`, `Pieces` (stack, corners, button), `BlockWipe`, `DropText` |
| `public/fonts/rubik/` | Rubik 600 and 900 (OFL, `OFL.txt`) |
| `public/audio/sfx/block.wav` | the click, synthesised with FFmpeg |
| `public/audio/narration.words.json` | the sample's word timings |

## Another brand or cast

`src/brand.ts` imports `brands/block-frame-studio/brand.json`. Point it at another brand: its `fields` (yellow,
blue, ink, paper) and `cast` (one colour set a character) are read when present, and the template's own values
fill in when not. The cast are this channel's own characters, built from blocks in the brand's colours; keep a new
cast original, with no character, logo or place from an existing game.
