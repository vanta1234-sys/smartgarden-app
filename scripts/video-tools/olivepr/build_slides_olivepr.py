# Builds slides_olivepr.py from the apple deck's machinery (same design language) with the olive pruning content,
# and runs it: nineteen 1920x1080 transparent PNGs in slides_out/eliakl-NN.png.
import re, os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, '..', 'apple', 'slides_apple.py'), encoding='utf-8').read()
head = src[:src.index('def s1(d):')]
HEADS = {
    1: ['Σύντομη απάντηση'],
    2: ['Πότε κλαδεύεται'],
    3: ['Πότε κλαδεύεται'],
    4: ['Εργαλεία και υγιεινή'],
    5: ['Εργαλεία και υγιεινή'],
    6: ['Πώς καρπίζει η ελιά'],
    7: ['Νεαρό δέντρο'],
    8: ['Ώριμο δέντρο, βήμα προς βήμα'],
    9: ['Αραίωμα και όχι κούρεμα'],
    10: ['Πώς κόβεις ένα χοντρό κλαδί'],
    11: ['Τι κόβεις και τι όχι'],
    12: ['Πόσο κόβεις'],
    13: ['Παρενιαυτοφορία και κλάδεμα'],
    14: ['Παλιό παραμελημένο δέντρο'],
    15: ['Μετά το κλάδεμα'],
    16: ['Βακτηρίωση και απολύμανση'],
    17: ['Το ημερολόγιο του ελαιώνα'],
    18: ['Συχνά λάθη'],
    19: ['Τι κρατάς από όλα', 'smartgarden.gr'],
}
heads = 'HEADS = ' + repr(HEADS)
head, n = re.subn(r"^HEADS = \{.*\}$", lambda m: heads, head, flags=re.M)
assert n == 1
assert 'milia-%02d.png' in head
head = head.replace("'milia-%02d.png'", "'eliakl-%02d.png'")
assert 'def caps' in head
body = open(os.path.join(here, 'slides_olivepr_body.py'), encoding='utf-8').read()
out = os.path.join(here, 'slides_olivepr.py')
open(out, 'w', encoding='utf-8').write(head + body)
print('slides_olivepr.py written')
if '--run' in sys.argv:
    subprocess.run([sys.executable, out], check=True)
