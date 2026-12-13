from PIL import Image, ImageDraw

S = 1024
NAVY = (11, 42, 91, 255)
BLUE = (28, 78, 158, 255)
RED = (208, 32, 46, 255)
WHITE = (255, 255, 255, 255)

img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)

bg = Image.new("RGBA", (S, S))
for y in range(S):
    t = y / S
    col = tuple(int(NAVY[i] * (1 - t) + BLUE[i] * t) for i in range(3)) + (255,)
    ImageDraw.Draw(bg).line([(0, y), (S, y)], fill=col)
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=220, fill=255)
img.paste(bg, (0, 0), mask)

d.rounded_rectangle([120, 130, 904, 790], radius=180, fill=WHITE)
d.polygon([(250, 720), (430, 760), (190, 930)], fill=WHITE)

x0, y0, w = 332, 222, 360
cell = w / 5
h = 300
shield = Image.new("L", (S, S), 0)
sd = ImageDraw.Draw(shield)
sd.rectangle([x0, y0, x0 + w, y0 + h], fill=255)
sd.ellipse([x0, y0 + h - w / 2 - 40, x0 + w, y0 + h + w / 2 + 40], fill=255)
checks = Image.new("RGBA", (S, S), WHITE)
cd = ImageDraw.Draw(checks)
for r in range(8):
    for c in range(5):
        if (r + c) % 2 == 0:
            cd.rectangle([x0 + c * cell, y0 + r * cell, x0 + (c + 1) * cell, y0 + (r + 1) * cell], fill=RED)
img.paste(checks, (0, 0), shield)
outline = Image.new("L", (S, S), 0)
od = ImageDraw.Draw(outline)
od.rectangle([x0 - 16, y0 - 16, x0 + w + 16, y0 + h], fill=255)
od.ellipse([x0 - 16, y0 + h - w / 2 - 56, x0 + w + 16, y0 + h + w / 2 + 56], fill=255)
inner = shield
ring = Image.eval(outline, lambda v: v) .point(lambda v: v)
ring.paste(0, (0, 0), inner)
img.paste(Image.new("RGBA", (S, S), RED), (0, 0), ring)

img.save("logo.png")
img.resize((48, 48), Image.LANCZOS).save("logo_48.png")
img.save("logo.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("logo written")
