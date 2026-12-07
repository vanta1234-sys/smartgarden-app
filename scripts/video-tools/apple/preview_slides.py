# Each slide composited over the photo of the first scene it covers (as it will look in the video): two sheets of 8.
import os, subprocess
from PIL import Image
here = os.path.dirname(os.path.abspath(__file__))
ids = dict(l.split() for l in open(os.path.join(here, 'cand_raw.txt'), encoding='utf-8') if l.strip())
pairs = [('k007', 1), ('k077', 2), ('k023', 3), ('k060', 4), ('k103', 5), ('k018', 6), ('k027', 7), ('k154', 8),
         ('k084', 9), ('k087', 10), ('k137', 11), ('k129', 12), ('k041', 13), ('k121', 14), ('k085', 15), ('k050', 16)]
os.makedirs(os.path.join(here, 'big'), exist_ok=True)
tiles = []
for name, n in pairs:
    f = os.path.join(here, 'big', name + '.jpg')
    if not os.path.exists(f) or os.path.getsize(f) < 5000:
        subprocess.run(['curl', '-s', '-m', '60', '-o', f, 'https://images.unsplash.com/photo-%s?w=1400&q=80&fit=max' % ids[name]], check=True)
    bg = Image.open(f).convert('RGB')
    r = max(1920 / bg.width, 1080 / bg.height)
    bg = bg.resize((int(bg.width * r) + 1, int(bg.height * r) + 1))
    x0, y0 = (bg.width - 1920) // 2, (bg.height - 1080) // 2
    bg = bg.crop((x0, y0, x0 + 1920, y0 + 1080)).convert('RGBA')
    sl = Image.open(os.path.join(here, 'slides_out', 'milia-%02d.png' % n)).convert('RGBA')
    bg.alpha_composite(sl)
    tiles.append(bg.convert('RGB').resize((800, 450)))
for part in range(2):
    sheet = Image.new('RGB', (800 * 2, 450 * 4))
    for i, t in enumerate(tiles[part * 8:(part + 1) * 8]):
        sheet.paste(t, ((i % 2) * 800, (i // 2) * 450))
    sheet.save(os.path.join(here, 'slides_preview_%d.jpg' % (part + 1)), quality=85)
print('ok')
