"""Convert Blender renders into web assets for the landing page.

  python blender/export.py RENDER_DIR APP_DIR

- Crops each object to its alpha bounds (the crib keeps its full square so the
  turntable frames line up), writes <name>.webp (<= 900px) and <name>-sm.webp (<= 450px).
- Writes the turntable frames to public/landing/crib-turn/NN.webp.
- Writes src/components/landing/objects.json (pixel sizes for width/height attributes).
- Builds the 1200x630 Open Graph image (public/og-lumen.jpg).
"""
import glob
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "fonts", "FamiljenGrotesk-SemiBold.ttf")


def crop(im, pad=6):
    bbox = im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    if not bbox:
        return im
    l, t, r, b = bbox
    return im.crop((max(0, l - pad), max(0, t - pad), min(im.width, r + pad), min(im.height, b + pad)))


def fit(im, max_side):
    if max(im.size) <= max_side:
        return im
    k = max_side / max(im.size)
    return im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)


def main(render_dir, app_dir):
    pub = os.path.join(app_dir, "public", "landing")
    os.makedirs(os.path.join(pub, "crib-turn"), exist_ok=True)
    manifest = {}
    for f in sorted(glob.glob(os.path.join(render_dir, "*.png"))):
        name = os.path.splitext(os.path.basename(f))[0]
        im = Image.open(f).convert("RGBA")
        if "-turn-" in name:
            idx = name.rsplit("-", 1)[1]
            fit(im, 640).save(os.path.join(pub, "crib-turn", f"{idx}.webp"), "WEBP", quality=80, method=6)
            continue
        if name != "crib":
            im = crop(im)
        big = fit(im, 900)
        sm = fit(im, 450)
        big.save(os.path.join(pub, f"{name}.webp"), "WEBP", quality=84, method=6)
        sm.save(os.path.join(pub, f"{name}-sm.webp"), "WEBP", quality=82, method=6)
        manifest[name] = {"w": big.width, "h": big.height, "sw": sm.width}
    out = os.path.join(app_dir, "src", "components", "landing", "objects.json")
    with open(out, "w") as fh:
        json.dump(manifest, fh, indent=1, sort_keys=True)
    og(render_dir, app_dir)
    print("exported", len(manifest), "objects")


def og(render_dir, app_dir):
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), "#E4CECE")
    win = Image.new("RGBA", (W - 24, H - 24), (0, 0, 0, 0))
    ImageDraw.Draw(win).rounded_rectangle((0, 0, W - 25, H - 25), radius=32, fill="#F9EEE7")
    img.paste(win, (12, 12), win)
    d = ImageDraw.Draw(img)
    # arc motif
    d.ellipse((640, -60, 1320, 620), outline="#D7A8A3", width=2)

    def put(name, cx, cy, w, rot=0):
        p = os.path.join(render_dir, f"{name}.png")
        if not os.path.exists(p):
            return
        o = Image.open(p).convert("RGBA")
        o = crop(o) if name != "crib" else o
        k = w / o.width
        o = o.resize((round(o.width * k), round(o.height * k)), Image.LANCZOS)
        if rot:
            o = o.rotate(rot, resample=Image.BICUBIC, expand=True)
        img.paste(o, (round(cx - o.width / 2), round(cy - o.height / 2)), o)

    put("crib", 900, 340, 520)
    put("spark", 690, 120, 90, 10)
    put("moon", 1110, 110, 100, -8)
    put("stacker", 1120, 500, 90)
    put("rattle", 690, 520, 80, 18)
    put("pearl-rose", 1010, 70, 34)
    put("heart", 860, 70, 70, -6)

    # logo
    brand = os.path.join(app_dir, "public", "brand")
    sym = Image.open(os.path.join(brand, "symbol-rose.png")).convert("RGBA")
    sym = sym.resize((52, round(sym.height * 52 / sym.width)), Image.LANCZOS)
    wm = Image.open(os.path.join(brand, "wordmark-plum.png")).convert("RGBA")
    wm = wm.resize((150, round(wm.height * 150 / wm.width)), Image.LANCZOS)
    img.paste(sym, (64, 60), sym)
    img.paste(wm, (64 + 60, 60 + (sym.height - wm.height) // 2), wm)

    font = ImageFont.truetype(FONT, 62)
    lines = ["Da gestação aos", "3 anos, você sabe", "o que importa a", "cada dia."]
    y = 170
    for ln in lines:
        d.text((64, y), ln, font=font, fill="#2B1D24")
        y += 68
    small = ImageFont.truetype(FONT, 24)
    d.text((64, y + 30), "Grátis, no navegador, com fontes oficiais.", font=small, fill="#6B5E64")
    img.save(os.path.join(app_dir, "public", "og-lumen.jpg"), "JPEG", quality=88, optimize=True, progressive=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
