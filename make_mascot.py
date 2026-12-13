import sys
from PIL import Image, ImageDraw, ImageFilter

src = sys.argv[1] if len(sys.argv) > 1 else "mascot_source.webp"
img = Image.open(src).convert("RGBA")
w, h = img.size

rgb = img.convert("RGB")
marker = (255, 0, 255)
for x, y in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, 0), (w // 2, h - 1), (0, h // 2), (w - 1, h // 2)]:
    if sum(rgb.getpixel((x, y))) > 700:
        ImageDraw.floodfill(rgb, (x, y), marker, thresh=40)
mask = Image.new("L", (w, h), 255)
px, mp = rgb.load(), mask.load()
for y in range(h):
    for x in range(w):
        if px[x, y] == marker:
            mp[x, y] = 0
mask = mask.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
from PIL import ImageChops
img.putalpha(ImageChops.darker(mask, img.getchannel("A")))
img = img.crop(img.getbbox())

W, H = img.size
my = int(H * 0.722)
d = int(H * 0.035)
closed = Image.new("RGBA", (W, H + d), (0, 0, 0, 0))
closed.paste(img, (0, 0))
talk = Image.new("RGBA", (W, H + d), (0, 0, 0, 0))
talk.paste(img.crop((0, 0, W, my)), (0, 0))
talk.paste(img.crop((0, my - 1, W, my)).resize((W, d)), (0, my))
talk.paste(img.crop((0, my, W, H)), (0, my + d))
md = ImageDraw.Draw(talk)
cx = int(W * 0.497)
mw = int(W * 0.085)
md.ellipse([cx - mw, my - d * 0.2, cx + mw, my + d * 1.15], fill=(62, 16, 22, 255))
md.chord([cx - mw * 0.55, my - d * 0.25, cx + mw * 0.55, my + d * 0.35], 0, 180, fill=(205, 196, 188, 255))

for suffix, frame in (("", closed), ("_talk", talk)):
    for name, height in (("mascot", 285),):
        r = frame.resize((round(frame.width * height / frame.height), height), Image.LANCZOS)
        r.save(f"{name}{suffix}.png")
        big = frame.resize((frame.width // 2, frame.height // 2), Image.LANCZOS)
        big.save(f"preview{suffix}.png")
print("mascot written", img.size)
