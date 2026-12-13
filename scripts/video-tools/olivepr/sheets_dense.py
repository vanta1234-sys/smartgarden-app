# Dense labelled contact sheets (8 x 6 = 48 per sheet) of th/*.jpg named by cand_raw.txt: python sheets_dense.py -> dsheet_NN.jpg
import os
from PIL import Image, ImageDraw, ImageFont
here = os.path.dirname(os.path.abspath(__file__))
names = [l.split()[0] for l in open(os.path.join(here, 'cand_raw.txt'), encoding='utf-8') if l.strip()]
names = [n for n in names if os.path.exists(os.path.join(here, 'th', n + '.jpg')) and os.path.getsize(os.path.join(here, 'th', n + '.jpg')) > 2000]
font = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 22)
CW, CH, COLS, ROWS = 220, 150, 8, 6
per = COLS * ROWS
for s in range(0, len(names), per):
    sheet = Image.new('RGB', (COLS * CW, ROWS * CH), (20, 20, 20))
    for k, n in enumerate(names[s:s + per]):
        try:
            im = Image.open(os.path.join(here, 'th', n + '.jpg')).convert('RGB')
        except Exception:
            continue
        im.thumbnail((CW - 4, CH - 4))
        x, y = (k % COLS) * CW, (k // COLS) * CH
        sheet.paste(im, (x + 2, y + 2))
        d = ImageDraw.Draw(sheet)
        d.rectangle([x + 2, y + 2, x + 62, y + 26], fill=(0, 0, 0))
        d.text((x + 6, y + 3), n[1:], font=font, fill=(255, 235, 59))
    sheet.save(os.path.join(here, 'dsheet_%02d.jpg' % (s // per + 1)), quality=80)
print(len(names), 'images,', (len(names) + per - 1) // per, 'sheets')
