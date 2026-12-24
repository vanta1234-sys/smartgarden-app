# Builds slides_ampeli.py from the apple deck's machinery (same design language) with the grapevine content,
# and runs it: nineteen 1920x1080 transparent PNGs in slides_out/ampeli-NN.png.
import re, os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, '..', 'apple', 'slides_apple.py'), encoding='utf-8').read()
head = src[:src.index('def s1(d):')]
HEADS = {
    1: ['Σύντομη απάντηση'],
    2: ['Τι κάνει το κλάδεμα'],
    3: ['Πότε κλαδεύεις'],
    4: ['Διάλεξε ξηρή μέρα', 'Παγετός και φθινόπωρο'],
    5: ['Εργαλεία', 'Καθαρές λεπίδες'],
    6: ['Πώς διαβάζεις ένα κλήμα'],
    7: ['Ποια βέργα κρατάς'],
    8: ['Δύο τρόποι κλαδέματος', 'Ποιον τρόπο διαλέγεις'],
    9: ['Κοντό κλάδεμα, βήμα προς βήμα', 'Κόψιμο στα δύο μάτια', 'Αραίωμα'],
    10: ['Μακρύ κλάδεμα'],
    11: ['Πόσα μάτια αφήνεις', 'Ο κανόνας του βάρους'],
    12: ['Η σωστή τομή', 'Μικρές, καθαρές πληγές'],
    13: ['Νεαρό κλήμα'],
    14: ['Κληματαριά στην πέργκολα'],
    15: ['Μετά το κλάδεμα', 'Δέσιμο και χαλκός'],
    16: ['Μοσχεύματα'],
    17: ['Τα συχνά λάθη'],
    18: ['Το ημερολόγιο του αμπελιού'],
    19: ['Τι κρατάς από όλα', 'smartgarden.gr'],
}
heads = 'HEADS = ' + repr(HEADS)
head, n = re.subn(r"^HEADS = \{.*\}$", lambda m: heads, head, flags=re.M)
assert n == 1
assert 'milia-%02d.png' in head
head = head.replace("'milia-%02d.png'", "'ampeli-%02d.png'")
assert 'def caps' in head
body = open(os.path.join(here, 'slides_ampeli_body.py'), encoding='utf-8').read()
out = os.path.join(here, 'slides_ampeli.py')
open(out, 'w', encoding='utf-8').write(head + body)
print('slides_ampeli.py written')
if '--run' in sys.argv:
    subprocess.run([sys.executable, out], check=True)
