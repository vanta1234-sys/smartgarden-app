# One labelled tile per scene (scene number + photo name) from olivepr-long.json -> scene_sheet_N.jpg (3 x 4 per sheet, large tiles)
import json, os
from PIL import Image, ImageDraw, ImageFont
here = os.path.dirname(os.path.abspath(__file__))
sc = json.load(open(os.path.join(here, 'olivepr-long.json'), encoding='utf-8'))['scenes']
font = ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 26)
CW, CH, COLS, ROWS = 420, 290, 4, 4
per = COLS * ROWS
for s in range(0, len(sc), per):
    sheet = Image.new('RGB', (COLS * CW, ROWS * CH), (20, 20, 20))
    for k, sc1 in enumerate(sc[s:s + per]):
        n = sc1['photoName']
        im = Image.open(os.path.join(here, 'th', n + '.jpg')).convert('RGB')
        im = im.resize((CW - 4, CH - 4))
        x, y = (k % COLS) * CW, (k // COLS) * CH
        sheet.paste(im, (x + 2, y + 2))
        d = ImageDraw.Draw(sheet)
        d.rectangle([x + 2, y + 2, x + 150, y + 34], fill=(0, 0, 0))
        d.text((x + 8, y + 4), '%d %s' % (s + k, n), font=font, fill=(255, 235, 59))
    sheet.save(os.path.join(here, 'scene_sheet_%d.jpg' % (s // per + 1)), quality=84)
print(len(sc), 'scenes')
