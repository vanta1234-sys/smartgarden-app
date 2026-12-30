# 1280x720 thumbnail candidates for the potato long video: photo on the right, dark scrim left, big words.
from PIL import Image, ImageDraw, ImageFont
import os, subprocess
W, H = 1280, 720
FONT = r'C:\Users\me\Desktop\smartgarden.gr_fixed\public\fonts\NotoSans-Variable.ttf'
here = os.path.dirname(os.path.abspath(__file__))
ids = dict(l.split()[:2] for l in open(os.path.join(here, 'cand_raw.txt'), encoding='utf-8') if l.strip())
os.makedirs(os.path.join(here, 'thumbsrc'), exist_ok=True)

def font(size, weight='Bold'):
    f = ImageFont.truetype(FONT, size)
    try: f.set_variation_by_name(weight)
    except Exception: pass
    return f

def make(k, out, shift=0.65):
    src = os.path.join(here, 'thumbsrc', k + '.jpg')
    if not os.path.exists(src):
        subprocess.run(['curl', '-s', '-m', '60', '-o', src, 'https://images.unsplash.com/photo-%s?w=1800&q=85&fit=max' % ids[k]], check=True)
    im = Image.open(src).convert('RGB')
    r = max(W / im.width, H / im.height); im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1))
    l = int((im.width - W) * shift); t = (im.height - H) // 2
    im = im.crop((l, t, l + W, t + H)).convert('RGBA')
    scrim = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(scrim)
    for x in range(W):
        a = int(235 * max(0.0, 1 - x / (W * 0.80)) ** 0.85)
        d.line([(x, 0), (x, H)], fill=(6, 22, 12, a))
    im.alpha_composite(scrim)
    d = ImageDraw.Draw(im)
    white = (255, 255, 255, 255); yellow = (255, 224, 70, 255)
    y = 70
    for word, size, col in (('ΠΑΤΑΤΕΣ', 150, yellow), ('ΣΕ ΚΗΠΟ', 112, white), ('ΚΑΙ ΣΑΚΙ', 112, white)):
        f = font(size)
        w = d.textlength(word, font=f)
        assert 70 + w < W * 0.86, (word, w)
        for dx in (-3, 0, 3):
            for dy in (-3, 0, 3):
                if dx or dy: d.text((70 + dx, y + dy), word, font=f, fill=(0, 0, 0, 255))
        d.text((70, y), word, font=f, fill=col)
        y += int(size * 1.06)
    f2 = font(54, 'SemiBold'); txt = 'Πότε και πώς φυτεύεις'
    assert 70 + d.textlength(txt, font=f2) < W * 0.92
    for dx in (-2, 0, 2):
        for dy in (-2, 0, 2):
            if dx or dy: d.text((72 + dx, H - 98 + dy), txt, font=f2, fill=(0, 0, 0, 255))
    d.text((72, H - 98), txt, font=f2, fill=white)
    im.convert('RGB').save(os.path.join(here, out), quality=92)

picks = [('k010', 'thumb_patata_a.jpg', 0.5), ('k024', 'thumb_patata_b.jpg', 0.7), ('k011', 'thumb_patata_c.jpg', 0.8), ('k106', 'thumb_patata_d.jpg', 0.2)]
for p in picks:
    make(*p)
sheet = Image.new('RGB', (1280, 720))
for i, n in enumerate('abcd'):
    sheet.paste(Image.open(os.path.join(here, 'thumb_patata_%s.jpg' % n)).resize((640, 360)), ((i % 2) * 640, (i // 2) * 360))
sheet.save(os.path.join(here, 'thumbs_sheet.jpg'), quality=88)
print('ok')
