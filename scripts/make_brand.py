"""Builds the profile-picture version of the logo and a before/after preview."""
import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import numpy as np

src_path, out_dir = sys.argv[1], sys.argv[2]
src = Image.open(src_path).convert("RGB")

# 1) Icon only (no wordmark): the bug sits roughly in x 215..810, y 140..715
box = (205, 130, 819, 720)
icon = src.crop(box)
w, h = icon.size

# Soft radial alpha so the crop's busy circuit background fades into a clean fill
yy, xx = np.mgrid[0:h, 0:w]
cx, cy = w / 2, h / 2 + 10
d = np.sqrt(((xx - cx) / (w / 2)) ** 2 + ((yy - cy) / (h / 2)) ** 2)
alpha = np.clip((1.02 - d) / 0.12, 0, 1)
# Keep bright pixels (antenna tips, legs) fully opaque regardless of distance
lum = np.asarray(icon).max(axis=2) / 255.0
alpha = np.maximum(alpha, np.clip((lum - 0.30) * 3, 0, 1))
icon_rgba = icon.copy()
icon_rgba.putalpha(Image.fromarray((alpha * 255).astype("uint8")))

def canvas(size=1080):
    """Clean navy background with a gentle center glow (no circuits/binary)."""
    yy, xx = np.mgrid[0:size, 0:size]
    r = np.sqrt((xx - size / 2) ** 2 + (yy - size / 2) ** 2) / (size / 2)
    base = np.array([4, 8, 40], float)
    glow = np.array([10, 30, 95], float)
    t = np.clip(1 - r, 0, 1)[..., None] ** 1.6
    arr = base + (glow - base) * t
    return Image.fromarray(arr.astype("uint8"), "RGB")

pfp = canvas(1080)
target_w = int(1080 * 0.74)  # icon fills ~74% of the width -> stays inside the circle
scale = target_w / w
ic = icon_rgba.resize((target_w, int(h * scale)), Image.LANCZOS)
pfp.paste(ic, ((1080 - ic.width) // 2, (1080 - ic.height) // 2 + 8), ic)
pfp.save(f"{out_dir}/profile-picture.png")
pfp.save(f"{out_dir}/profile-picture.jpg", quality=95)

# Small mark for post footers (transparent)
mark = icon_rgba.resize((240, int(h * 240 / w)), Image.LANCZOS)
mark.save(f"{out_dir}/mark.png")

# 2) Before/after preview at real Instagram sizes
def circle(img, d):
    img = img.resize((d, d), Image.LANCZOS)
    m = Image.new("L", (d * 4, d * 4), 0)
    ImageDraw.Draw(m).ellipse((0, 0, d * 4 - 1, d * 4 - 1), fill=255)
    m = m.resize((d, d), Image.LANCZOS)
    out = Image.new("RGBA", (d, d))
    out.paste(img, (0, 0), m)
    return out

W, H = 1240, 530
prev = Image.new("RGB", (W, H), (250, 250, 250))
dr = ImageDraw.Draw(prev)
f_b = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Bold.otf", 30)
f_r = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Medium.otf", 19)
dr.text((50, 36), "Current logo", font=f_b, fill=(20, 20, 20))
dr.text((660, 36), "Profile-picture version", font=f_b, fill=(20, 20, 20))
for col, img in ((50, src), (660, pfp)):
    big = circle(img, 280); prev.paste(big, (col, 96), big)
    dr.text((col, 388), "Zoomed in", font=f_r, fill=(110, 110, 110))
    p = circle(img, 150); prev.paste(p, (col + 310, 96), p)
    dr.text((col + 310, 256), "Profile page", font=f_r, fill=(110, 110, 110))
    s = circle(img, 44); prev.paste(s, (col + 310, 300), s)
    s2 = circle(img, 32); prev.paste(s2, (col + 366, 306), s2)
    dr.text((col + 310, 352), "Feed & comments", font=f_r, fill=(110, 110, 110))
dr.text((50, 440), "The wordmark is unreadable at small sizes and makes the\nbug smaller. Your @handle already shows next to the picture.", font=f_r, fill=(160, 40, 40), spacing=8)
dr.text((660, 440), "Icon only, centered, no circuit/binary noise:\nthe bug stays recognizable even at 32 px.", font=f_r, fill=(30, 110, 60), spacing=8)
prev.save(f"{out_dir}/logo-before-after.png")
print("done")
