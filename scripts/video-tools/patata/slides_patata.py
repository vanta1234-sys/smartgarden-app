# 12 transparent slides, 1920x1080, for the long garlic video. Same design language as the
# water and olive decks (left-hand wash, green edge rule, lime accent). Written to the scratchpad
# first, composited over the brightest photos of the video and looked at before they go anywhere.
from PIL import Image, ImageDraw, ImageFont
import numpy as np
import os, sys, unicodedata


def caps(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.upper()) if unicodedata.category(c) != "Mn")

W, H = 1920, 1080
FONT = r'C:\Users\me\Desktop\smartgarden.gr_fixed\public\fonts\NotoSans-Variable.ttf'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'slides_out')
os.makedirs(OUT, exist_ok=True)

WHITE = (255, 255, 255, 255)
DIM = (233, 243, 235, 255)
LIME = (164, 214, 86, 255)
GREEN = (47, 143, 62)


def font(size, weight='Bold'):
    f = ImageFont.truetype(FONT, size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


BODY_TOP, BODY_BOT = 380, 980


def title(d, text, sub=None):
    size = 84
    maxW = W - 92 - 120
    tf = font(size, 'Bold')
    while size > 52 and tf.getlength(text) > maxW:
        size -= 4
        tf = font(size, 'Bold')
    d.text((92, 96 + (84 - size)), text, font=tf, fill=WHITE)
    y = 96 + (84 - size) + size + 26
    if sub:
        d.text((94, y), sub, font=font(38, 'Regular'), fill=DIM)
        y += 62
    d.rectangle([92, y + 10, 92 + 210, y + 18], fill=LIME)
    return y + 70


def bullets(d, items, size=46):
    """items: str or (label, text). Shrinks until the widest line fits and the block fits the band."""
    MAXW = W - 136 - 150
    gap = int(size * 2.0)
    while True:
        f, fb = font(size, 'Regular'), font(size, 'SemiBold')
        widest = max(d.textlength(it[0], font=fb) + 14 + d.textlength(it[1], font=f)
                     if isinstance(it, tuple) else d.textlength(it, font=f) for it in items)
        if widest <= MAXW and len(items) * gap <= (BODY_BOT - BODY_TOP):
            break
        size -= 2
        gap = int(size * 2.0)
        if size < 26:
            raise SystemExit('bullets do not fit: %r' % (items,))
    f, fb = font(size, 'Regular'), font(size, 'SemiBold')
    y = BODY_TOP + ((BODY_BOT - BODY_TOP) - len(items) * gap) // 2
    for it in items:
        d.ellipse([96, y + size * 0.42, 96 + 14, y + size * 0.42 + 14], fill=LIME)
        if isinstance(it, tuple):
            d.text((136, y), it[0], font=fb, fill=WHITE)
            d.text((136 + d.textlength(it[0], font=fb) + 14, y), it[1], font=f, fill=DIM)
        else:
            d.text((136, y), it, font=f, fill=DIM)
        y += gap


def figures(d, items, note=None):
    x = 100
    fv = font(112, 'Bold')
    fc = font(34, 'SemiBold')
    y = BODY_TOP + 40
    for val, cap in items:
        d.text((x, y), val, font=fv, fill=LIME)
        w = max(d.textlength(val, font=fv), d.textlength(cap, font=fc))
        d.text((x + 6, y + 150), cap, font=fc, fill=DIM)
        x += w
        if x > W - 110:
            raise SystemExit('figures run off the frame: %r' % (items,))
        x += 100
    if note:
        nf = font(34, 'Regular')
        if d.textlength(note, font=nf) > W - 100 - 110:
            raise SystemExit('figure note too wide: %s' % note)
        d.text((100, y + 290), note, font=nf, fill=DIM)


def table(d, header, rows, colw, size=40, top=None):
    """header: list of str; rows: list of list of str; colw: pixel widths of the columns."""
    total = sum(colw)
    if 96 + total > W - 110:
        raise SystemExit('table too wide: %d' % total)
    while True:
        fb, f = font(size, 'SemiBold'), font(size, 'Regular')
        rowh = int(size * 1.75)
        need = rowh * (len(rows) + 1)
        bad = [(j, c) for r in rows for j, c in enumerate(r)
               if d.textlength(c, font=(fb if j == 0 else f)) > colw[j] - 24]
        if need <= BODY_BOT - BODY_TOP + 40 and not bad:
            break
        size -= 2
        if size < 26:
            raise SystemExit('table does not fit: %r' % (bad[:3],))
    fh = font(max(size - 6, 24), 'SemiBold')
    y = (BODY_TOP + ((BODY_BOT - BODY_TOP) - need) // 2) if top is None else top
    x = 96
    for j, h in enumerate(header):
        d.text((x + 12, y), caps(h), font=fh, fill=LIME)
        x += colw[j]
    y += rowh
    d.rectangle([96, y - 10, 96 + total, y - 6], fill=LIME)
    for i, r in enumerate(rows):
        if i % 2 == 0:
            d.rectangle([96, y - 6, 96 + total, y + rowh - 10], fill=(255, 255, 255, 22))
        x = 96
        for j, c in enumerate(r):
            d.text((x + 12, y), c, font=(fb if j == 0 else f), fill=(WHITE if j == 0 else DIM))
            x += colw[j]
        y += rowh
    return size


SLIDES = []


# The headings the base video prints in its lower third while each slide is up. They sat ghosted
# under the slide (and over its last row) until a near-opaque plate was put behind them.
HEADS = {1: ['Η σύντομη απάντηση'], 2: ['Νότια και πεδινά', 'Κεντρική και βόρεια Ελλάδα'], 3: ['Πατάτες σποράς', 'Από το σούπερ μάρκετ;'], 4: ['Μέγεθος και κόψιμο', 'Ποια ποικιλία'], 5: ['Προβλάστηση', 'Οι σωστοί βλαστοί', 'Μακριοί λευκοί βλαστοί'], 6: ['Ήλιος και χώμα', 'Προετοιμασία του χώματος', 'Άλλαξε θέση'], 7: ['Φύτευση στον κήπο', 'Βάλε τους κονδύλους', 'Ως να φυτρώσουν'], 8: ['Σε σακί ή γλάστρα', 'Γέμισμα του σακιού', 'Νερό στο δοχείο'], 9: ['Πότε και πόσο', 'Δύο με τρεις φορές'], 10: ['Πότισμα', 'Οι πατάτες που σκάνε', 'Λίπανση'], 11: ['Περονόσπορος', 'Πρόληψη'], 12: ['Δορυφόρος της πατάτας', 'Ψώρα και σιδηροσκουλήκια', 'Σάπιοι κόνδυλοι'], 13: ['Αν παγώσει το φύλλωμα', 'Προστασία από τον παγετό'], 14: ['Νέες πατάτες', 'Συγκομιδή για αποθήκευση'], 15: ['Στέγνωμα', 'Αποθήκευση'], 16: ['Πόσες να φυτέψεις', 'Για την οικογένεια'], 17: ['Συχνά λάθη'], 18: ['Το ημερολόγιο της πατάτας'], 19: ['Τι κρατάς από όλα']}


def plate(img, n):
    hf = font(54, 'Regular')
    need = 96 + 1.3 * max(hf.getlength(h) for h in HEADS[n]) + 140  # the base video's font is wider than this one
    top, feather_y, feather_x = 868, 40, 160
    right = int(need)
    a = np.zeros((H, W), dtype=np.float32)
    for y in range(top - feather_y, H):
        ay = 1.0 if y >= top else (y - (top - feather_y)) / feather_y
        a[y, :right] = ay
        for x in range(right, min(W, right + feather_x)):
            a[y, x] = ay * (1 - (x - right) / feather_x)
    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = 4, 14, 9
    rgba[..., 3] = (a * 253).astype(np.uint8)
    img.alpha_composite(Image.fromarray(rgba, 'RGBA'))


def slide(n, build):
    # The wash is sized to the content: a table that runs to x=1700 needs the dark panel behind
    # all of it, or its right-hand columns disappear into a bright photo (first attempt).
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    build(ImageDraw.Draw(layer))
    bb = layer.getbbox()
    right = min(W - 60, bb[2] + 90)
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fade = 220
    for x in range(0, right + fade):
        a = 214 if x <= right else int(214 * (1 - (x - right) / fade))
        d.line([(x, 0), (x, H)], fill=(6, 20, 12, max(a, 0)))
    d.rectangle([0, 0, 14, H], fill=GREEN + (255,))
    plate(img, n)
    d.rectangle([0, 0, 14, H], fill=GREEN + (255,))
    img.alpha_composite(layer)
    d = ImageDraw.Draw(img)
    d.text((W - 92 - 40, H - 74), '%02d' % n, font=font(30, 'SemiBold'), fill=(235, 245, 238, 200))
    d.text((92, H - 74), 'SMARTGARDEN.GR', font=font(26, 'SemiBold'), fill=(200, 224, 204, 190))
    p = os.path.join(OUT, 'patata-%02d.png' % n)
    img.save(p, 'PNG', optimize=True)
    SLIDES.append(p)


def s1(d):
    title(d, 'ΣΥΝΤΟΜΗ ΑΠΑΝΤΗΣΗ', 'Πατάτες σποράς, προβλάστηση, φύτευση, ανάχωμα')
    figures(d, [('Ιαν–Απρ', 'ΠΟΤΕ ΦΥΤΕΥΕΙΣ'), ('2–4', 'ΕΒΔΟΜΑΔΕΣ ΠΡΟΒΛΑΣΤΗΣΗ'), ('8–12', 'ΕΚΑΤΟΣΤΑ ΒΑΘΟΣ')],
            'Ανά 30–35 εκατοστά στη γραμμή')


def s2(d):
    title(d, 'ΠΟΤΕ ΦΥΤΕΥΕΙΣ', 'Ενδεικτικά · χώμα πάνω από 8–10 °C')
    table(d, ['Περιοχή', 'Φύτευση'], [
        ['Νησιά, Κρήτη, νότια παράλια', 'Ιανουάριος – αρχές Φεβρουαρίου'],
        ['Αττική, Πελοπόννησος, πεδινά', 'Φεβρουάριος – μέσα Μαρτίου'],
        ['Θεσσαλονίκη, Θεσσαλία, κεντρική', 'Μέσα Φεβρουαρίου – τέλη Μαρτίου'],
        ['Ήπειρος, Δυτική Μακεδονία, ορεινά', 'Μάρτιος – Απρίλιος'],
    ], [820, 880], size=40, top=440)


def s3(d):
    title(d, 'ΤΙ ΠΑΤΑΤΕΣ ΦΥΤΕΥΕΙΣ')
    bullets(d, [
        ('Πιστοποιημένες σποράς —', 'ελεγμένες για ασθένειες'),
        ('Του σούπερ μάρκετ —', 'ίσως δεν βλαστήσουν'),
        ('Κίνδυνος —', 'ασθένειες στο χώμα σου'),
        ('Για πείραμα —', 'διάλεξε βιολογικές'),
    ], size=46)


def s4(d):
    title(d, 'ΜΕΓΕΘΟΣ ΚΑΙ ΠΟΙΚΙΛΙΑ')
    bullets(d, [
        ('Ως ένα αυγό (40–60 γρ.) —', 'ολόκληρος'),
        ('Μεγαλύτεροι —', 'κομμάτια με 2–3 μάτια'),
        ('Μετά το κόψιμο —', '1–2 μέρες σε ξηρό μέρος'),
        ('Πρώιμες —', 'γρήγορα νέες πατάτες'),
        ('Όψιμες —', 'για αποθήκευση'),
    ], size=44)


def s5(d):
    title(d, 'ΠΡΟΒΛΑΣΤΗΣΗ', 'Ένα προβάδισμα 2–4 εβδομάδων')
    bullets(d, [
        ('Πώς —', 'δίσκος ή θήκη αυγών, μάτια προς τα πάνω'),
        ('Πού —', 'φως και δροσιά, 10–15 °C, όχι στον ήλιο'),
        ('Σωστοί βλαστοί —', 'κοντοί, γεροί, σκούροι (1–2 εκ.)'),
        ('Μακριοί, λευκοί —', 'φύτεψε βαθύτερα, χωρίς να σπάσουν'),
    ], size=44)


def s6(d):
    title(d, 'ΘΕΣΗ ΚΑΙ ΧΩΜΑ')
    bullets(d, [
        ('Ήλιος —', 'τουλάχιστον 6 ώρες'),
        ('Χώμα —', 'χαλαρό, βαθύ, στραγγιστό, pH 5–6,5'),
        ('Πριν —', 'σκάψιμο 25–30 εκ. και ώριμο κομπόστ'),
        ('Όχι —', 'φρέσκια κοπριά'),
        ('Όχι μετά από —', 'ντομάτα, πιπεριά, μελιτζάνα (3–4 χρόνια)'),
    ], size=44)


def s7(d):
    title(d, 'ΦΥΤΕΥΣΗ ΣΤΟΝ ΚΗΠΟ')
    table(d, ['Βήμα', 'Τι κάνεις'], [
        ['1. Αυλάκια', 'Βάθος 8–12 εκ. · 60–75 εκ. μεταξύ τους'],
        ['2. Κόνδυλοι', 'Βλαστοί προς τα πάνω, ανά 30–35 εκ.'],
        ['3. Σκέπασμα', 'Χωρίς δυνατό πάτημα'],
        ['4. Πότισμα', 'Ελαφρύ, μόνο αν το χώμα είναι στεγνό'],
        ['Βλάστηση', 'Σε 2–4 εβδομάδες'],
    ], [420, 1240], size=40, top=390)


def s8(d):
    title(d, 'ΣΕ ΣΑΚΙ Ή ΓΛΑΣΤΡΑ')
    bullets(d, [
        ('Δοχείο —', '30–40 λίτρα με τρύπες, για 2–3 κονδύλους'),
        ('Στον πάτο —', '10–15 εκ. χώμα, κόνδυλοι, άλλα 10 εκ.'),
        ('Καθώς ψηλώνει —', 'προσθέτεις χώμα'),
        ('Πότισμα —', 'όταν στεγνώσουν τα πρώτα 3–4 εκ.'),
        ('Σοδειά —', 'περίπου 0,5–1 κιλό ανά φυτό'),
    ], size=42)


def s9(d):
    title(d, 'ΑΝΑΧΩΜΑ', 'Οι πατάτες μένουν στο σκοτάδι')
    bullets(d, [
        ('Πότε —', 'όταν οι βλαστοί φτάσουν 15–20 εκ.'),
        ('Πόσο —', 'έξω μένουν 5–10 εκ. της κορυφής'),
        ('Πόσες φορές —', '2–3, κάθε 2–3 εβδομάδες'),
        ('Στο φως —', 'πρασινίζουν και γίνονται τοξικές'),
    ], size=46)


def s10(d):
    title(d, 'ΠΟΤΙΣΜΑ ΚΑΙ ΛΙΠΑΝΣΗ')
    bullets(d, [
        ('Σταθερή υγρασία —', 'κυρίως από την άνθηση και μετά'),
        ('Στον κήπο —', 'συνήθως 1–2 φορές την εβδομάδα'),
        ('Όχι —', 'ξεραΐλα και μετά πλημμύρα: σκάνε'),
        ('Λίπασμα —', 'κάλιο ναι, πολύ άζωτο όχι'),
    ], size=46)


def s11(d):
    title(d, 'ΠΕΡΟΝΟΣΠΟΡΟΣ', 'Ο μεγάλος κίνδυνος της υγρής άνοιξης')
    bullets(d, [
        ('Σημάδια —', 'καφέ υδαρείς κηλίδες, λευκό χνούδι κάτω'),
        ('Πρόληψη —', 'πιστοποιημένος σπόρος και αερισμός'),
        ('Πότισμα —', 'χωρίς να βρέχονται τα φύλλα'),
        ('Σε πίεση —', 'χαλκός σύμφωνα με την ετικέτα'),
    ], size=44)


def s12(d):
    title(d, 'ΕΧΘΡΟΙ ΚΑΙ ΠΡΟΒΛΗΜΑΤΑ')
    table(d, ['Πρόβλημα', 'Σημάδι', 'Τι κάνεις'], [
        ['Δορυφόρος', 'Ριγέ σκαθάρι, προνύμφες', 'Μάζεμα με το χέρι'],
        ['Ψώρα', 'Ουλές στη φλούδα', 'Όχι φρέσκια κοπριά, ασβέστης'],
        ['Σιδηροσκούληκα', 'Στενά τρυπάκια', 'Αλλαγή θέσης, σκάψιμο'],
        ['Σάπισμα', 'Μαλακοί, μυρίζουν', 'Στράγγιση, λιγότερο νερό'],
    ], [420, 540, 740], size=36, top=420)


def s13(d):
    title(d, 'ΑΝ ΠΑΓΩΣΕΙ ΤΟ ΦΥΛΛΩΜΑ')
    bullets(d, [
        ('Ο κόνδυλος —', 'συνήθως είναι ζωντανός'),
        ('Κάνε —', 'κόψε το καμένο, ρίξε χώμα από πάνω'),
        ('Πρόληψη —', 'αντιπαγετικό ύφασμα ή άχυρο'),
        ('Καθυστέρηση —', 'περίπου 1–2 εβδομάδες'),
    ], size=46)


def s14(d):
    title(d, 'ΣΥΓΚΟΜΙΔΗ')
    table(d, ['', 'Νέες πατάτες', 'Για αποθήκευση'], [
        ['Πότε', '70–90 μέρες, στην άνθηση', '100–120 μέρες'],
        ['Σημάδι', 'Άνθη', 'Ξερό φύλλωμα'],
        ['Μετά', 'Τρώγονται αμέσως', '1–2 εβδομάδες στο χώμα'],
    ], [300, 700, 700], size=40, top=430)


def s15(d):
    title(d, 'ΑΠΟΘΗΚΕΥΣΗ')
    bullets(d, [
        ('Στέγνωμα —', '1–2 μέρες στη σκιά, χωρίς πλύσιμο'),
        ('Χώρος —', 'σκοτάδι, δροσιά 4–10 °C, αέρας'),
        ('Μακριά από —', 'μήλα και κρεμμύδια'),
        ('Έλεγχος —', 'βγάζεις όσες σαπίζουν ή πρασινίζουν'),
        ('Τραυματισμένες —', 'τις τρως πρώτες'),
    ], size=44)


def s16(d):
    title(d, 'ΠΟΣΕΣ ΝΑ ΦΥΤΕΨΕΙΣ', 'Ενδεικτικά · ανάλογα με ποικιλία και χρονιά')
    figures(d, [('10 τ.μ.', 'ΠΑΡΤΕΡΙ'), ('40–50', 'ΦΥΤΑ'), ('20–40', 'ΚΙΛΑ')],
            'Για νέες πατάτες την άνοιξη αρκούν 10–15 φυτά')


def s17(d):
    title(d, 'ΤΑ ΣΥΧΝΑ ΛΑΘΗ')
    bullets(d, [
        'Χωρίς προβλάστηση',
        'Φύτευση σε κρύο, βρεγμένο χώμα',
        'Χωρίς ανάχωμα',
        'Πολύ άζωτο',
        'Πότισμα με μεγάλα κενά',
        'Ντομάτα ή πιπεριά την προηγούμενη χρονιά',
        'Φρέσκια κοπριά',
        'Να τρως πράσινες πατάτες: είναι τοξικές',
    ], size=40)


def s18(d):
    title(d, 'ΤΟ ΗΜΕΡΟΛΟΓΙΟ ΤΗΣ ΠΑΤΑΤΑΣ')
    table(d, ['Περίοδος', 'Τι κάνεις'], [
        ['Δεκέμβριος – Ιανουάριος', 'Πατάτες σποράς, προβλάστηση'],
        ['Ιανουάριος – Απρίλιος', 'Φύτευση, ανάλογα με την περιοχή'],
        ['Μάρτιος – Μάιος', 'Ανάχωμα, πότισμα, έλεγχος'],
        ['Απρίλιος – Ιούνιος', 'Νέες πατάτες'],
        ['Ιούνιος – Ιούλιος', 'Συγκομιδή και αποθήκευση'],
    ], [640, 1040], size=40, top=390)


def s19(d):
    title(d, 'ΤΙ ΚΡΑΤΑΣ ΑΠΟ ΟΛΑ', 'Η σειρά που φέρνει σοδειά')
    bullets(d, [
        ('1 —', 'πατάτες σποράς με προβλάστηση'),
        ('2 —', 'φύτευση όταν ζεσταθεί το χώμα'),
        ('3 —', 'ανάχωμα 2–3 φορές'),
        ('4 —', 'σταθερό πότισμα, προσοχή στον περονόσπορο'),
    ], size=46)


for i, fn in enumerate([s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11, s12, s13, s14, s15, s16, s17, s18, s19], 1):
    slide(i, fn)

print('wrote %d slides to %s' % (len(SLIDES), OUT))
