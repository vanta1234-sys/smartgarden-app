# Builds slides_patata.py from the apple deck's machinery with the potato content and runs it (19 PNGs, slides_out/patata-NN.png).
import re, os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, '..', 'apple', 'slides_apple.py'), encoding='utf-8').read()
head = src[:src.index('def s1(d):')]
HEADS = {1: ["Η σύντομη απάντηση"], 2: ["Νότια και πεδινά","Κεντρική και βόρεια Ελλάδα"], 3: ["Πατάτες σποράς","Από το σούπερ μάρκετ;"], 4: ["Μέγεθος και κόψιμο","Ποια ποικιλία"], 5: ["Προβλάστηση","Οι σωστοί βλαστοί","Μακριοί λευκοί βλαστοί"], 6: ["Ήλιος και χώμα","Προετοιμασία του χώματος","Άλλαξε θέση"], 7: ["Φύτευση στον κήπο","Βάλε τους κονδύλους","Ως να φυτρώσουν"], 8: ["Σε σακί ή γλάστρα","Γέμισμα του σακιού","Νερό στο δοχείο"], 9: ["Πότε και πόσο","Δύο με τρεις φορές"], 10: ["Πότισμα","Οι πατάτες που σκάνε","Λίπανση"], 11: ["Περονόσπορος","Πρόληψη"], 12: ["Δορυφόρος της πατάτας","Ψώρα και σιδηροσκουλήκια","Σάπιοι κόνδυλοι"], 13: ["Αν παγώσει το φύλλωμα","Προστασία από τον παγετό"], 14: ["Νέες πατάτες","Συγκομιδή για αποθήκευση"], 15: ["Στέγνωμα","Αποθήκευση"], 16: ["Πόσες να φυτέψεις","Για την οικογένεια"], 17: ["Συχνά λάθη"], 18: ["Το ημερολόγιο της πατάτας"], 19: ["Τι κρατάς από όλα"]}
heads = 'HEADS = ' + repr(HEADS)
head, n = re.subn(r"^HEADS = \{.*\}$", lambda m: heads, head, flags=re.M)
assert n == 1
assert 'milia-%02d.png' in head
head = head.replace("'milia-%02d.png'", "'patata-%02d.png'")
assert 'def caps' in head
body = open(os.path.join(here, 'slides_patata_body.py'), encoding='utf-8').read()
out = os.path.join(here, 'slides_patata.py')
open(out, 'w', encoding='utf-8').write(head + body)
print('slides_patata.py written')
if '--run' in sys.argv:
    subprocess.run([sys.executable, out], check=True)
