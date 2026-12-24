# Each slide composited over the photo of the first scene it covers (as it will look in the video): sheets of 8.
import os, json, subprocess
from PIL import Image
here = os.path.dirname(os.path.abspath(__file__))
cfg = json.load(open(os.path.join(here, 'ampeli.config.json'), encoding='utf-8'))
scr = json.load(open(os.path.join(here, 'ampeli-long.json'), encoding='utf-8'))['scenes']
ids = dict(l.split()[:2] for l in open(os.path.join(here, 'cand_raw.txt'), encoding='utf-8') if l.strip())
os.makedirs(os.path.join(here, 'big'), exist_ok=True)
tiles = []
for name, a, b in cfg['holds']:
    ph = scr[a]['photoName']
    f = os.path.join(here, 'big', ph + '.jpg')
    if not os.path.exists(f) or os.path.getsize(f) < 5000:
        subprocess.run(['curl', '-s', '-m', '60', '-o', f, 'https://images.unsplash.com/photo-%s?w=1400&q=80&fit=max' % ids[ph]], check=True)
    bg = Image.open(f).convert('RGB')
    r = max(1920 / bg.width, 1080 / bg.height)
    bg = bg.resize((int(bg.width * r) + 1, int(bg.height * r) + 1))
    x0, y0 = (bg.width - 1920) // 2, (bg.height - 1080) // 2
    bg = bg.crop((x0, y0, x0 + 1920, y0 + 1080)).convert('RGBA')
    sl = Image.open(os.path.join(here, 'slides_out', name + '.png')).convert('RGBA')
    bg.alpha_composite(sl)
    tiles.append(bg.convert('RGB').resize((800, 450)))
for part in range((len(tiles) + 7) // 8):
    sheet = Image.new('RGB', (800 * 2, 450 * 4))
    for i, t in enumerate(tiles[part * 8:(part + 1) * 8]):
        sheet.paste(t, ((i % 2) * 800, (i // 2) * 450))
    sheet.save(os.path.join(here, 'slides_preview_%d.jpg' % (part + 1)), quality=85)
print('ok', len(tiles))
