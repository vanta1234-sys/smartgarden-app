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
HEADS = {1: ['Σύντομη απάντηση'], 2: ['Τι κάνει το κλάδεμα'], 3: ['Πότε κλαδεύεις'], 4: ['Διάλεξε ξηρή μέρα', 'Παγετός και φθινόπωρο'], 5: ['Εργαλεία', 'Καθαρές λεπίδες'], 6: ['Πώς διαβάζεις ένα κλήμα'], 7: ['Ποια βέργα κρατάς'], 8: ['Δύο τρόποι κλαδέματος', 'Ποιον τρόπο διαλέγεις'], 9: ['Κοντό κλάδεμα, βήμα προς βήμα', 'Κόψιμο στα δύο μάτια', 'Αραίωμα'], 10: ['Μακρύ κλάδεμα'], 11: ['Πόσα μάτια αφήνεις', 'Ο κανόνας του βάρους'], 12: ['Η σωστή τομή', 'Μικρές, καθαρές πληγές'], 13: ['Νεαρό κλήμα'], 14: ['Κληματαριά στην πέργκολα'], 15: ['Μετά το κλάδεμα', 'Δέσιμο και χαλκός'], 16: ['Μοσχεύματα'], 17: ['Τα συχνά λάθη'], 18: ['Το ημερολόγιο του αμπελιού'], 19: ['Τι κρατάς από όλα', 'smartgarden.gr']}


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
    p = os.path.join(OUT, 'ampeli-%02d.png' % n)
    img.save(p, 'PNG', optimize=True)
    SLIDES.append(p)


def s1(d):
    title(d, 'ΣΥΝΤΟΜΗ ΑΠΑΝΤΗΣΗ', 'Μία φορά τον χρόνο, όσο το φυτό κοιμάται')
    figures(d, [('Δεκ–Μάρ', 'ΠΟΤΕ ΚΛΑΔΕΥΕΙΣ'), ('2', 'ΜΑΤΙΑ ΣΤΟ ΚΕΝΤΡΙΔΙ'), ('8–12', 'ΜΑΤΙΑ ΣΤΗ ΒΕΡΓΑ')],
            'Πριν φουσκώσουν τα μάτια · σταφύλια από βλαστούς σε περσινό ξύλο')


def s2(d):
    title(d, 'ΤΙ ΚΑΝΕΙ ΤΟ ΚΛΑΔΕΜΑ')
    bullets(d, [
        ('Καρπός —', 'κάθε μάτι δίνει βλαστό με 1–3 τσαμπιά'),
        ('Σχήμα —', 'τα σταφύλια μένουν κοντά στον κορμό'),
        ('Αέρας και φως —', 'στεγνώνει γρήγορα, λιγότεροι μύκητες'),
    ], size=46)


def s3(d):
    title(d, 'ΠΟΤΕ ΚΛΑΔΕΥΕΙΣ', 'Από την πτώση των φύλλων ως το φούσκωμα των ματιών')
    table(d, ['Περιοχή', 'Περίοδος'], [
        ['Νησιά και παράλια', 'Δεκέμβριος – αρχές Φεβρουαρίου'],
        ['Πεδινά της ηπειρωτικής Ελλάδας', 'Ιανουάριος – μέσα Φεβρουαρίου'],
        ['Ορεινές και ψυχρές περιοχές', 'Φεβρουάριος – αρχές Μαρτίου'],
    ], [800, 900], size=44, top=470)


def s4(d):
    title(d, 'ΔΙΑΛΕΞΕ ΤΗ ΜΕΡΑ')
    bullets(d, [
        ('Ξηρός καιρός —', 'χωρίς βροχή στην πρόβλεψη για 2 μέρες'),
        ('Όχι με παγετό —', 'το ξύλο σπάει αντί να κόβεται'),
        ('Όχι το φθινόπωρο —', 'με φύλλα, το φυτό μαζεύει αποθέματα'),
    ], size=44)


def s5(d):
    title(d, 'ΕΡΓΑΛΕΙΑ', 'Λίγα, ακονισμένα, καθαρά')
    table(d, ['Εργαλείο', 'Για τι'], [
        ['Ψαλίδι με δύο λεπίδες', 'Ξύλο ως 2 εκατοστά'],
        ['Μακρύ κλαδευτήρι', 'Πιο χοντρά κλαδιά'],
        ['Μικρό πριόνι', 'Παλιοί βραχίονες'],
        ['Οινόπνευμα και πανί', 'Καθαρισμός των λεπίδων'],
    ], [640, 900], size=42, top=470)


def s6(d):
    title(d, 'ΤΑ ΜΕΡΗ ΤΟΥ ΚΛΗΜΑΤΟΣ')
    table(d, ['Μέρος', 'Τι είναι'], [
        ['Κορμός', 'Το χοντρό ξύλο από το χώμα ως εκεί που ανοίγει'],
        ['Βραχίονες', 'Τα μόνιμα χοντρά κλαδιά στο σύρμα ή στην πέργκολα'],
        ['Κεντρίδια', 'Κοντά κομμάτια από το περσινό κλάδεμα'],
        ['Βέργες', 'Καστανά κλαδιά του περασμένου καλοκαιριού'],
        ['Μάτια', 'Σε κάθε κόμπο · δίνουν τους βλαστούς'],
    ], [340, 1340], size=38, top=370)


def s7(d):
    title(d, 'ΠΟΙΑ ΒΕΡΓΑ ΚΡΑΤΑΣ')
    bullets(d, [
        ('Χρώμα —', 'καστανή και σκληρή σε όλο το μήκος'),
        ('Πάχος —', 'όσο ένα μολύβι, 6–10 χιλιοστά'),
        ('Μάτια —', 'φουσκωτά και γερά'),
        ('Θέση —', 'κοντά στο κέντρο του φυτού'),
        ('Όχι —', 'πράσινες, πολύ λεπτές ή λαίμαργους'),
    ], size=44)


def s8(d):
    title(d, 'ΚΟΝΤΟ Ή ΜΑΚΡΥ ΚΛΑΔΕΜΑ')
    table(d, ['', 'Κοντό', 'Μακρύ'], [
        ['Τι αφήνεις', 'Κεντρίδια με 2 μάτια', '1–2 βέργες με 8–12 μάτια και κεντρίδι'],
        ['Για ποιες', 'Τις περισσότερες του σπιτιού', 'Π.χ. σουλτανίνα'],
        ['Δυσκολία', 'Απλό', 'Θέλει περισσότερη προσοχή και χώρο'],
    ], [300, 580, 820], size=36, top=420)


def s9(d):
    title(d, 'ΚΟΝΤΟ ΚΛΑΔΕΜΑ, ΒΗΜΑ ΒΗΜΑ')
    bullets(d, [
        ('1 —', 'δες το σύνολο: κορμός και βραχίονες'),
        ('2 —', 'κόψε ό,τι είναι νεκρό'),
        ('3 —', 'αφαίρεσε παραφυάδες και λαίμαργους'),
        ('4 —', 'διάλεξε τις περσινές βέργες'),
        ('5 —', 'κόψε την καθεμία στα 2 μάτια'),
        ('6 —', 'αραίωσε: 15–20 εκατοστά απόσταση'),
    ], size=44)


def s10(d):
    title(d, 'ΜΑΚΡΥ ΚΛΑΔΕΜΑ')
    bullets(d, [
        ('Βέργα καρποφορίας —', '8–12 μάτια, οριζόντια ή σε τόξο'),
        ('Κεντρίδι ανανέωσης —', '2 μάτια'),
        ('Τα υπόλοιπα —', 'φεύγουν, μαζί με την περσινή βέργα'),
        ('Του χρόνου —', 'νέα βέργα από το κεντρίδι'),
    ], size=44)


def s11(d):
    title(d, 'ΠΟΣΑ ΜΑΤΙΑ ΑΦΗΝΕΙΣ')
    table(d, ['Κλήμα', 'Μάτια συνολικά'], [
        ['1ος και 2ος χειμώνας', '2'],
        ['3ος χειμώνας', '6 – 12'],
        ['4ος χειμώνας', '12 – 20'],
        ['Ώριμο, δυνατό', '25 – 40'],
        ['Αδύναμο ή γερασμένο', 'Λιγότερα'],
    ], [720, 500], size=42, top=370)


def s12(d):
    title(d, 'Η ΣΩΣΤΗ ΤΟΜΗ')
    bullets(d, [
        ('Ύψος —', '2 εκατοστά πάνω από το τελευταίο μάτι'),
        ('Κλίση —', 'αντίθετα από το μάτι'),
        ('Λεπίδα —', 'η κοφτερή από την πλευρά του φυτού'),
        ('Πληγές —', 'μικρές, σε νέο ξύλο'),
        ('Όχι —', 'μακριά κούτσουρα που σαπίζουν'),
    ], size=44)


def s13(d):
    title(d, 'ΝΕΑΡΟ ΚΛΗΜΑ')
    table(d, ['Πότε', 'Τι κάνεις'], [
        ['Φύτευση', 'Κόψιμο στα 2 μάτια'],
        ['1ο καλοκαίρι', 'Ένας βλαστός, δεμένος σε πάσσαλο'],
        ['2ος χειμώνας', 'Αν είναι σαν μολύβι, κόψιμο στο ύψος του κλήματος'],
        ['2ο καλοκαίρι', 'Δύο βλαστοί, οι μελλοντικοί βραχίονες'],
        ['3ος χειμώνας', 'Βραχίονες ως 1,5 μέτρο και πρώτα κεντρίδια'],
    ], [420, 1260], size=38, top=370)


def s14(d):
    title(d, 'ΚΛΗΜΑΤΑΡΙΑ ΣΤΗΝ ΠΕΡΓΚΟΛΑ')
    bullets(d, [
        ('Κεντρίδια —', 'στα πλάγια του βραχίονα, προς τα έξω'),
        ('Αραίωμα —', 'πιο πολύ από όσο νομίζεις'),
        ('Κανόνας —', 'αν δεν περνούσε φως, κόψε περισσότερο'),
        ('Παλιό κουβάρι —', 'διόρθωση σε 2–3 χρόνια'),
    ], size=44)


def s15(d):
    title(d, 'ΜΕΤΑ ΤΟ ΚΛΑΔΕΜΑ')
    bullets(d, [
        ('1 —', 'καθάρισμα: κλαδέματα, φύλλα, ξερά τσαμπιά'),
        ('2 —', 'δέσιμο με μαλακό σπάγκο, όχι σφιχτά'),
        ('3 —', 'χαλκός όπου χρειάζεται, πριν ανοίξουν τα μάτια'),
        ('Άρρωστο φυτό —', 'τα υπολείμματα φεύγουν από τον κήπο'),
    ], size=42)


def s16(d):
    title(d, 'ΜΟΣΧΕΥΜΑΤΑ', 'Δωρεάν φυτά από τα κλαδέματα')
    bullets(d, [
        ('Κομμάτι —', '30–40 εκατοστά, με 3–4 μάτια'),
        ('Κάτω —', 'ίσιο κόψιμο κάτω από μάτι'),
        ('Πάνω —', 'λοξό, 2 εκατοστά πάνω από μάτι'),
        ('Φύλαξη —', 'υγρή άμμος, 2–5 °C, ως τον Μάρτιο'),
        ('Φύτεμα —', 'ένα μάτι πάνω από το χώμα'),
    ], size=44)


def s17(d):
    title(d, 'ΤΑ ΣΥΧΝΑ ΛΑΘΗ')
    bullets(d, [
        'Πολύ ελαφρύ κλάδεμα',
        'Στριμωγμένα κεντρίδια',
        'Καρπός όλο και πιο μακριά από τον κορμό',
        'Τομή ξυστά πάνω από το μάτι',
        'Κλάδεμα με βροχή ή υγρασία',
        'Σκουριασμένα ή βρόμικα εργαλεία',
        'Υπολείμματα που μένουν στον κήπο',
        'Πολύ άζωτο: φύλλα αντί για σταφύλια',
    ], size=42)


def s18(d):
    title(d, 'ΤΟ ΗΜΕΡΟΛΟΓΙΟ ΤΟΥ ΑΜΠΕΛΙΟΥ')
    table(d, ['Περίοδος', 'Τι κάνεις'], [
        ['Νοέμβριος', 'Πέφτουν τα φύλλα · καθάρισμα'],
        ['Δεκέμβριος', 'Αρχή κλαδέματος στις ήπιες περιοχές'],
        ['Ιανουάριος – Φεβρουάριος', 'Κλάδεμα, δέσιμο, μοσχεύματα'],
        ['Αρχές Μαρτίου', 'Τέλος κλαδέματος στις ψυχρές'],
        ['Απρίλιος', 'Νέοι βλαστοί · αφαιρείς τους περιττούς'],
        ['Μάιος – Ιούνιος', 'Δέσιμο, αραίωμα τσαμπιών'],
        ['Ιούλιος – Αύγουστος', 'Πότισμα στην ξηρασία, έλεγχος ωιδίου'],
        ['Σεπτέμβριος – Οκτώβριος', 'Τρύγος'],
    ], [640, 1040], size=34, top=330)


def s19(d):
    title(d, 'ΤΙ ΚΡΑΤΑΣ ΑΠΟ ΟΛΑ', 'Κόβεις πιο πολύ από όσο φοβάσαι')
    bullets(d, [
        ('1 —', 'χειμώνα, ξηρή μέρα, πριν φουσκώσουν τα μάτια'),
        ('2 —', 'περσινές καστανές βέργες, πάχους μολυβιού'),
        ('3 —', 'κεντρίδια με 2 μάτια'),
    ])


for i, fn in enumerate([s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11, s12, s13, s14, s15, s16, s17, s18, s19], 1):
    slide(i, fn)

print('wrote %d slides to %s' % (len(SLIDES), OUT))
