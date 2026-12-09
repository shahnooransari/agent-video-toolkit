# Blockframe Studio: YouTube channel kit

Everything you need to set up the channel, in the order you'll need it. Replace the two placeholders before you
paste anything: **[DAY]** (the day new videos go up) and **[BUSINESS EMAIL]** (an email just for the channel,
not your personal one).

## 1. Name and handle

| | |
|---|---|
| Channel name | **Blockframe Studio** |
| Handle | **@BlockframeStudio** |
| If that handle is taken | @BlockframeAnimation, @Blockframe3D, @BlockframeTV |

The name leaves out the word "Roblox" on purpose. Roblox's name and logo rules don't let creators use its logo
at all, and warn against names that suggest Roblox made or endorses your channel. Describing a video as
"Roblox animation" in its title, description and tags is how people find it, so use the word there, never in
the name, the picture or the banner.

## 2. Pictures to upload

All three are in this folder.

| File | Where it goes in YouTube Studio | Size |
|---|---|---|
| `avatar-800.png` | Customization, Profile, Picture | 800 x 800 (YouTube crops it to a circle) |
| `banner-2560x1440.png` | Customization, Profile, Banner image | 2560 x 1440, 106 KB (limit 6 MB) |
| `watermark-300.png` | Customization, Profile, Video watermark | 300 x 300, transparent. Display time: "Entire video" |

When YouTube asks you to adjust the banner crop, leave it as it is: the name and logo already sit in the area
every screen shows. The previews in `previews/` show the banner cropped for desktop, phone and TV, the picture
at every size YouTube uses, and the watermark over light and dark footage.

## 3. Channel description (bio)

Paste into Customization, Profile, Description. The first line is what people see in search, so it says what
the channel is.

```
Blockframe Studio makes blocky 3D animated stories: funny skits, big adventures and short films starring Roblox-style characters, plus other animated videos made in the studio.

New videos every [DAY]. Subscribe and tap the bell so you never miss the next story.

Got an idea for a story or a character? Tell us in the comments.

Blockframe Studio is a fan channel and is not affiliated with or endorsed by Roblox Corporation.

Business enquiries: [BUSINESS EMAIL]
```

**Short bio** for Instagram, TikTok or X (under 150 characters):

```
Blocky 3D animated stories, skits and short films. New videos every [DAY] on YouTube.
```

If you set the channel as Made for Kids (see section 6), comments are switched off, so change the comments line
to: `Got an idea for a story? Send it to [BUSINESS EMAIL].`

## 4. Basic info

In YouTube Studio, Customization, Profile (and Settings, Channel for the last two):

- **Links:** add your other social accounts as they're created. A link to your newest playlist works too.
- **Contact info:** the business email. It is shown to visitors, so keep it separate from your personal one.
- **Country of residence:** set it truthfully; it decides which earning features you can get.
- **Channel keywords** (Settings, Channel, Basic info). Paste exactly, quotes included:

```
"Blockframe Studio" "roblox animation" "roblox story" "3d animation" "blocky animation" "animated short" "animated story" "funny animation" "short film" "animation" "cartoon"
```

## 5. Unlock the features you'll need (do this on day one)

1. **Verify your phone number:** YouTube Studio, Settings, Channel, Feature eligibility, Intermediate features.
   This unlocks custom thumbnails, videos longer than 15 minutes and live streaming. Without it your videos use
   a random frame as the thumbnail.
2. **Turn on 2-Step Verification** for the Google account that owns the channel. A common way channels get
   stolen is a fake "sponsorship" email that asks you to download a file or sign in. Never sign in from a link
   in an email.

## 6. Audience: Made for Kids (decide this honestly)

YouTube asks every channel, and every video, whether it is made for kids. The law (COPPA) puts this on you, not
on YouTube, and a wrong answer can bring fines.

- A video is made for kids when children are its main audience, or when it is aimed at them: its subject,
  characters, games, songs and style are signs YouTube and regulators look at. Animation with Roblox-style
  characters is often aimed at children, but not always; a story with grown-up humour for teens and adults is not.
- On a video set as made for kids, YouTube turns off personalised ads, comments, the notification bell, end
  screens and cards, and the channel watermark.
- If most of your stories are for children, set the whole channel as made for kids. If it's a mix, set it per
  video. YouTube's guide: Set your channel or video's audience (support.google.com/youtube/answer/9527654).

## 7. Upload defaults

Settings, Upload defaults. These fill every new upload so you only change what's different.

- **Title:** leave empty, then write each one with the formula below
- **Description:**

```
[One sentence: what happens in this video.]

Subscribe for a new blocky 3D story every [DAY]: https://www.youtube.com/@BlockframeStudio?sub_confirmation=1

More stories: [PLAYLIST LINK]

Blockframe Studio is a fan channel and is not affiliated with or endorsed by Roblox Corporation.

#robloxanimation #3danimation #animation
```

- **Tags:** `roblox animation, roblox story, 3d animation, blocky animation, animated short, Blockframe Studio`
- **Category:** Film & Animation
- **Video language and title/description language:** English
- **Licence:** Standard YouTube Licence
- **Visibility:** Private (switch each video to Public or Scheduled once you've checked it)

**Title formula:** what happens, plus the hook, under 60 characters. Examples:
`The Noob Who Saved the Whole Server | Roblox Animation`,
`I Built a Rocket Out of Blocks (It Did Not Go Well)`.

**Thumbnails:** 1280 x 720. One character, a big readable face, three or four words at most, and the block
yellow `#FFC21A` somewhere so your videos look like a set. The toolkit's `/thumbnail` command makes them.

## 8. Channel home page

Customization, Layout:

- **Channel trailer** for people who haven't subscribed: a 30 second cut of your best moments (script below)
- **Featured video** for returning subscribers: your newest or most watched video
- **Sections**, top to bottom: Shorts, Popular videos, then one per playlist

**Playlists** to create before the first upload:

| Playlist | What goes in it |
|---|---|
| Blockframe Stories | The main animated episodes |
| Funny Shorts | Vertical Shorts under a minute |
| Behind the Animation | How a video was made, timelapses, bloopers |
| More from the Studio | Your other videos |

## 9. Channel trailer script (about 30 seconds)

```
[A yellow block drops into an empty blue frame and lands with a thud]
VOICE: Welcome to Blockframe Studio.
[Quick cuts: a chase, a big jump, a character falling over]
VOICE: We make blocky 3D animated stories. Funny skits, big adventures and short films, one frame at a time.
[The best laugh from your videos]
VOICE: New videos every [DAY].
[The block from the logo turns; its play button lights up]
VOICE: Subscribe, and come help build the next story.
```

## 10. Launch plan

1. Make three videos before you announce the channel, so a new visitor has more than one thing to watch.
2. Publish one long video and cut two or three Shorts from it; Shorts bring new viewers to the long one.
3. Keep to the day you put in the bio. A steady day matters more than a fast pace.
4. Reply to early comments (if the video allows them). After ten videos, YouTube Studio's Analytics shows what
   to make more of; the toolkit's `youtube-stats` skill reads it for you.
5. Music: use only music you made or have a licence for. The YouTube Audio Library is free, and the toolkit
   can generate original music (`tools/music_gen.py`). Copyrighted songs get videos blocked or demonetised.

## 11. Earning money later (YouTube Partner Program)

What YouTube asked for as of December 2026 (check the Earn tab in YouTube Studio for your own country):

- **Ads and YouTube Premium money:** 1,000 subscribers and either 4,000 public watch hours in the last 12 months
  or 10 million public Shorts views in the last 90 days.
- **Earlier tier** (fan funding and shopping, in some countries): 500 subscribers, 3 public uploads in the last
  90 days, and either 3,000 public watch hours in the last 12 months or 3 million public Shorts views in the
  last 90 days.
- You also need no active Community Guidelines strikes and a linked AdSense account. Reaching the numbers lets
  you apply; YouTube then reviews the channel.

## Brand colours and type

| | |
|---|---|
| Cobalt `#2F57F5` | The main ground (banner, avatar) |
| Block yellow `#FFC21A` | The one accent: the logo block, a highlighted word |
| Orange `#F28A12` | Only the block's shaded side |
| Bone `#F6F0E4` | Light ground and text on dark |
| Ink `#17182B` | Dark ground, text on light |
| Font | Inter Display: Black for titles, SemiBold for everything else |

The brand profile is `brands/blockframe-studio/` in this toolkit, so `/video`, `/thumbnail` and the templates
can use these colours and the logo. To change the art (a different tagline, colours, layout), edit `build.cjs`
and run `node brands/blockframe-studio/channel/build.cjs`, then
`uv run brands/blockframe-studio/channel/previews.py` for new previews.
