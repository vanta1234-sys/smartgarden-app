# Every scene's photo as the renderer crops it (16:9), labelled "scene kNNN heading", to check match and variety.
import json, os
from PIL import Image, ImageDraw, ImageFont
here = os.path.dirname(os.path.abspath(__file__))
sc = json.load(open(os.path.join(here, 'ampeli-long.json'), encoding='utf-8'))['scenes']
W, H, C, R = 384, 216, 4, 5
font = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 17)
for s in range(0, len(sc), C * R):
    sheet = Image.new('RGB', (W * C, H * R), (30, 30, 30))
    for i, x in enumerate(sc[s:s + C * R]):
        im = Image.open(os.path.join(here, 'thumbs', x['photoName'] + '.jpg')).convert('RGB')
        r = max(W / im.width, H / im.height)
        im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1))
        im = im.crop(((im.width - W) // 2, (im.height - H) // 2, (im.width - W) // 2 + W, (im.height - H) // 2 + H))
        d = ImageDraw.Draw(im)
        t = '%d %s %s' % (s + i, x['photoName'], x['onScreenText'])
        d.rectangle((0, H - 24, W, H), fill=(0, 0, 0)); d.text((4, H - 22), t[:44], fill=(255, 255, 0), font=font)
        sheet.paste(im, ((i % C) * W, (i // C) * H))
    out = os.path.join(here, 'scenes_%d.jpg' % (s // (C * R) + 1))
    sheet.save(out, quality=84); print(out)
