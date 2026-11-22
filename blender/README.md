# Lumen 3D objects

Soft clay-toy objects for the landing page, modeled in code with Blender's Python module (`bpy`)
and rendered with Cycles. Brand colors only: plum #5B3A4A, rose #D7A8A3, sand #EBDCC9,
gold #D4AF7C, cream #FAF8F4. No bottles, pacifiers or teats (NBCAL).

Objects: crib with mobile, pregnancy test, stacking toy, LUMEN blocks, rattle, crescent moon,
cloud, heart, spark (Lu), pearls, bowl and spoon, calendar, clipboard, chat bubbles.

## Render

```bash
python3 -m venv .venv && .venv/bin/pip install bpy==5.3.0
.venv/bin/python blender/lumen3d.py renders --size 900 --samples 64
.venv/bin/python blender/lumen3d.py renders --turntable crib --frames 24 --size 720 --samples 40
python3 blender/export.py renders ../lumen_mvp_app   # needs Pillow
```

`export.py` crops and converts the renders to WebP (`public/landing/`), writes
`src/components/landing/objects.json` and builds the Open Graph image `public/og-lumen.jpg`
in the app repo. One object: `.venv/bin/python blender/lumen3d.py renders heart`.
