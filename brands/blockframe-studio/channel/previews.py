"""Review sheets for the Blockframe Studio channel art, at the sizes people see it.

    uv run brands/blockframe-studio/channel/previews.py
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
PREV = HERE / "previews"
PREV.mkdir(exist_ok=True)
FONT = "/usr/share/fonts/opentype/inter/InterDisplay-SemiBold.otf"


def font(size):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default()


def label(d, xy, text, fill="#555", size=26):
    d.text(xy, text, fill=fill, font=font(size))


def circle(img, size):
    small = img.resize((size * 4, size * 4), Image.LANCZOS)
    m = Image.new("L", small.size, 0)
    ImageDraw.Draw(m).ellipse((0, 0, small.width - 1, small.height - 1), fill=255)
    out = Image.new("RGBA", small.size, (0, 0, 0, 0))
    out.paste(small, (0, 0), m)
    return out.resize((size, size), Image.LANCZOS)


def avatar_sheet():
    av = Image.open(HERE / "avatar-800.png").convert("RGBA")
    sheet = Image.new("RGB", (1500, 760), "#ffffff")
    d = ImageDraw.Draw(sheet)
    d.rectangle((0, 380, 1500, 760), fill="#0f0f0f")
    for row, (y0, ink) in enumerate([(0, "#555"), (380, "#aaa")]):
        label(d, (30, y0 + 20), ["Light mode", "Dark mode"][row], ink)
        x = 40
        for s in (300, 176, 98, 48, 36, 24):
            c = circle(av, s)
            sheet.paste(c, (x, y0 + 70 + (300 - s) // 2), c)
            label(d, (x, y0 + 330), f"{s}px", ink, 22)
            x += s + 70
        # beside a comment, as YouTube shows it
        c = circle(av, 40)
        sheet.paste(c, (1110, y0 + 150), c)
        d.text((1162, y0 + 150), "@BlockframeStudio", fill=["#0f0f0f", "#f1f1f1"][row], font=font(22))
        d.text((1162, y0 + 178), "Thanks for watching!", fill=["#0f0f0f", "#f1f1f1"][row], font=font(20))
    sheet.save(PREV / "avatar-sizes.png")


def banner_sheet():
    b = Image.open(HERE / "banner-2560x1440.png").convert("RGB")
    # full image with the areas marked
    full = b.copy()
    d = ImageDraw.Draw(full)
    d.rectangle((0, 508, 2559, 931), outline="#ff3355", width=8)
    d.rectangle((507, 508, 2053, 931), outline="#00e08a", width=8)
    d.text((24, 450), "desktop (red)", fill="#ff3355", font=font(44))
    d.text((530, 945), "phone + every screen (green)", fill="#00e08a", font=font(44))
    full = full.resize((1280, 720), Image.LANCZOS)
    desktop = b.crop((0, 508, 2560, 931)).resize((1280, 212), Image.LANCZOS)
    phone = b.crop((507, 508, 2053, 931))
    phone_big = phone.resize((1280, int(1280 * 423 / 1546)), Image.LANCZOS)
    phone_real = phone.resize((390, 107), Image.LANCZOS)

    W = 1340
    H = 60 + 720 + 70 + 212 + 70 + phone_big.height + 70 + 300
    sheet = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(sheet)
    y = 20
    label(d, (30, y), "Full upload (TV shows all of it)"); y += 40
    sheet.paste(full, (30, y)); y += 720 + 30
    label(d, (30, y), "Desktop crop"); y += 40
    sheet.paste(desktop, (30, y)); y += 212 + 30
    label(d, (30, y), "Phone crop, enlarged"); y += 40
    sheet.paste(phone_big, (30, y)); y += phone_big.height + 30
    label(d, (30, y), "Phone crop at real size, on a 390 px wide phone"); y += 40
    # a phone mock: banner, then avatar and name under it
    d.rounded_rectangle((30, y, 30 + 390, y + 240), 18, fill="#0f0f0f")
    sheet.paste(phone_real, (30, y + 10))
    av = circle(Image.open(HERE / "avatar-800.png").convert("RGBA"), 72)
    sheet.paste(av, (46, y + 130), av)
    d.text((132, y + 138), "Blockframe Studio", fill="#f1f1f1", font=font(24))
    d.text((132, y + 172), "@BlockframeStudio", fill="#aaaaaa", font=font(18))
    sheet.save(PREV / "banner-crops.png")


def watermark_sheet():
    wm = Image.open(HERE / "watermark-300.png").convert("RGBA")
    frames = [("pale footage", "#e9e4da"), ("dark footage", "#141414"), ("mid grey", "#7d8187"), ("blue sky", "#5d8fd6")]
    sheet = Image.new("RGB", (4 * 660 + 40, 2 * 400 + 120), "#ffffff")
    d = ImageDraw.Draw(sheet)
    for i, (name, colour) in enumerate(frames):
        for j, alpha in enumerate((0.6, 1.0)):
            frame = Image.new("RGBA", (1280, 720), colour)
            s = 60
            w = wm.resize((s, s), Image.LANCZOS)
            a = w.split()[3].point(lambda v: int(v * alpha))
            w.putalpha(a)
            frame.alpha_composite(w, (1280 - s - 24, 720 - s - 24))
            corner = frame.crop((1280 - 320, 720 - 180, 1280, 720)).resize((640, 360), Image.NEAREST)
            x, y = 20 + i * 660, 60 + j * 420
            sheet.paste(corner.convert("RGB"), (x, y))
            label(d, (x, y - 40 if j == 0 else y + 362), f"{name}, {'dimmed (60%)' if alpha < 1 else 'on hover (100%)'}", size=22)
    sheet.save(PREV / "watermark-corners.png")


if __name__ == "__main__":
    avatar_sheet()
    banner_sheet()
    watermark_sheet()
    print("wrote", ", ".join(p.name for p in sorted(PREV.glob("*.png"))))
