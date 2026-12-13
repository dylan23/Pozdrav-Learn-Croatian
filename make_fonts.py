import os
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

os.makedirs("fonts", exist_ok=True)
for src, weights, family in (("Cinzel-VF.ttf", (700, 900), "Cinzel"),
                             ("EBGaramond-VF.ttf", (400, 700), "EB Garamond")):
    for wt in weights:
        font = TTFont(os.path.join("fonts_src", src))
        inst = instantiateVariableFont(font, {"wght": wt}, updateFontNames=False)
        style = "Regular" if wt == 400 else "Bold"
        fam = family if wt in (400, 700) else f"{family} Black"
        if wt == 900:
            style = "Regular"
        name = inst["name"]
        for rec in list(name.names):
            if rec.nameID in (1, 16):
                name.setName(fam, rec.nameID, rec.platformID, rec.platEncID, rec.langID)
            elif rec.nameID in (2, 17):
                name.setName(style, rec.nameID, rec.platformID, rec.platEncID, rec.langID)
            elif rec.nameID == 4:
                name.setName(f"{fam} {style}", rec.nameID, rec.platformID, rec.platEncID, rec.langID)
            elif rec.nameID == 6:
                name.setName(f"{fam}-{style}".replace(" ", ""), rec.nameID, rec.platformID, rec.platEncID, rec.langID)
        os2 = inst["OS/2"]
        os2.usWeightClass = 700 if style == "Bold" else 400
        os2.fsSelection = (os2.fsSelection & ~0b1100001) | (0b100000 if style == "Bold" else 0b1000000)
        inst["head"].macStyle = 1 if style == "Bold" else 0
        out = f"{fam.replace(' ', '')}-{style}.ttf"
        inst.save(os.path.join("fonts", out))
        print("wrote", out)
