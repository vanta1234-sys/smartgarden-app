# Builds slides_apple.py from the olive deck's machinery (same design language), with the apple/pear pruning content,
# and runs it: sixteen 1920x1080 transparent PNGs in slides_out/milia-NN.png.
import re, os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, '..', 'olive', 'slides_olive.py'), encoding='utf-8').read()
head = src[:src.index('def s1(d):')]
HEADS = {
    1: ['Σύντομη απάντηση'],
    2: ['Πότε κλαδεύονται'],
    3: ['Εργαλεία και υγιεινή'],
    4: ['Το σχήμα του δέντρου'],
    5: ['Νεαρό δέντρο'],
    6: ['Ώριμο δέντρο, βήμα προς βήμα'],
    7: ['Πώς κόβεις ένα χοντρό κλαδί'],
    8: ['Ποσά και όρια'],
    9: ['Αχλαδιά: τι αλλάζει'],
    10: ['Βακτηριακό κάψιμο'],
    11: ['Μετά το κλάδεμα'],
    12: ['Πώς ξεχωρίζεις τα μάτια'],
    13: ['Γιατί το δέντρο δεν καρπίζει'],
    14: ['Ημερολόγιο μηλιάς και αχλαδιάς'],
    15: ['Συχνά λάθη'],
    16: ['Τι κρατάς από όλα'],
}
heads = 'HEADS = ' + repr(HEADS) + '\n'
head = re.sub(r"HEADS = \{.*?\n\}\n", lambda m: heads, head, flags=re.S)
assert "'Σύντομη απάντηση'" in head and 'mazema-%02d.png' in head
head = head.replace("'mazema-%02d.png'", "'milia-%02d.png'")
# table headers: capitals carry no tonos
assert 'h.upper()' in head
head = head.replace('h.upper()', 'caps(h)')
CAPS = ('import os, sys, unicodedata\n\n\ndef caps(s):\n'
        '    return "".join(c for c in unicodedata.normalize("NFD", s.upper()) if unicodedata.category(c) != "Mn")\n')
head = head.replace('import os, sys\n', CAPS, 1)
assert 'def caps' in head
body = open(os.path.join(here, 'slides_apple_body.py'), encoding='utf-8').read()
out = os.path.join(here, 'slides_apple.py')
open(out, 'w', encoding='utf-8').write(head + body)
print('slides_apple.py written')
if '--run' in sys.argv:
    subprocess.run([sys.executable, out], check=True)
