# Builds slides_tomato.py from the apple deck's machinery (same design language) with the tomato content,
# and runs it: seventeen 1920x1080 transparent PNGs in slides_out/ntomata-NN.png.
# HEADS (the lower-third headings the base video prints while a slide is up) are read from the real script: every distinct onScreenText of the covered scenes.
import re, os, json, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
cfg = json.load(open(os.path.join(here, 'tomato.config.json'), encoding='utf-8'))
scenes = json.load(open(os.path.join(here, 'tomato-long.json'), encoding='utf-8'))['scenes']
src = open(os.path.join(here, '..', 'apple', 'slides_apple.py'), encoding='utf-8').read()
head = src[:src.index('def s1(d):')]
HEADS = {}
for n, (name, a, b) in enumerate(cfg['holds'], 1):
    hs = []
    for sc in scenes[a:b + 1]:
        if sc['onScreenText'] not in hs:
            hs.append(sc['onScreenText'])
    HEADS[n] = hs
heads = 'HEADS = ' + repr(HEADS)
head, n = re.subn(r"^HEADS = \{.*\}$", lambda m: heads, head, flags=re.M)
assert n == 1
assert 'milia-%02d.png' in head
head = head.replace("'milia-%02d.png'", "'ntomata-%02d.png'")
assert 'def caps' in head
body = open(os.path.join(here, 'slides_tomato_body.py'), encoding='utf-8').read()
out = os.path.join(here, 'slides_tomato.py')
open(out, 'w', encoding='utf-8').write(head + body)
print('slides_tomato.py written')
if '--run' in sys.argv:
    subprocess.run([sys.executable, out], check=True)
