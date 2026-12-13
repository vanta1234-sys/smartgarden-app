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
HEADS = {1: ['Σύντομη απάντηση'], 2: ['Πότε κλαδεύεται'], 3: ['Πότε κλαδεύεται'], 4: ['Εργαλεία και υγιεινή'], 5: ['Εργαλεία και υγιεινή'], 6: ['Πώς καρπίζει η ελιά'], 7: ['Νεαρό δέντρο'], 8: ['Ώριμο δέντρο, βήμα προς βήμα'], 9: ['Αραίωμα και όχι κούρεμα'], 10: ['Πώς κόβεις ένα χοντρό κλαδί'], 11: ['Τι κόβεις και τι όχι'], 12: ['Πόσο κόβεις'], 13: ['Παρενιαυτοφορία και κλάδεμα'], 14: ['Παλιό παραμελημένο δέντρο'], 15: ['Μετά το κλάδεμα'], 16: ['Βακτηρίωση και απολύμανση'], 17: ['Το ημερολόγιο του ελαιώνα'], 18: ['Συχνά λάθη'], 19: ['Τι κρατάς από όλα', 'smartgarden.gr']}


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
    p = os.path.join(OUT, 'eliakl-%02d.png' % n)
    img.save(p, 'PNG', optimize=True)
    SLIDES.append(p)


def s1(d):
    title(d, 'ΣΥΝΤΟΜΗ ΑΠΑΝΤΗΣΗ', 'Μετά τη συγκομιδή, πριν ξεκινήσει η νέα βλάστηση')
    figures(d, [('Δεκ–Μάρ', 'ΤΟ ΠΑΡΑΘΥΡΟ ΤΟΥ ΚΛΑΔΕΜΑΤΟΣ'), ('15–25 %', 'ΤΗΣ ΚΟΜΗΣ ΤΟ ΧΡΟΝΟ'), ('1/3', 'ΤΟ ΜΕΓΙΣΤΟ')],
            'Όχι με παγετό ή βροχή · απολύμανση εργαλείων · παραμελημένο δέντρο: 2–3 χρόνια')


def s2(d):
    title(d, 'ΠΟΤΕ ΚΛΑΔΕΥΕΤΑΙ', 'Ανάλογα με τον κίνδυνο παγετού')
    table(d, ['Περιοχή', 'Περίοδος'], [
        ['Νησιά και παράλια χωρίς παγετούς', 'Δεκέμβριος – τέλη Φεβρουαρίου'],
        ['Κεντρική και Νότια Ελλάδα', 'Τέλη Ιανουαρίου – τέλη Μαρτίου'],
        ['Βόρεια Ελλάδα και ορεινά', 'Τέλη Φεβρουαρίου – Μάρτιος'],
    ], [800, 900], size=44, top=450)
    d.text((100, 800), 'Φρέσκο κόψιμο και παγετός μαζί προκαλούν ζημιά.',
           font=font(34, 'Regular'), fill=DIM)


def s3(d):
    title(d, 'ΤΡΕΙΣ ΚΑΝΟΝΕΣ ΓΙΑ ΤΟ ΠΟΤΕ')
    bullets(d, [
        ('1 —', 'όχι κοντά στο μηδέν ή πριν από παγετό'),
        ('2 —', 'όχι με βροχή ή βρεγμένο δέντρο'),
        ('3 —', 'τελειώνεις πριν ξεκινήσει η νέα βλάστηση'),
        ('Ζημιά από παγετό —', 'περίμενε την άνοιξη, φαίνεται πού έφτασε'),
    ], size=44)


def s4(d):
    title(d, 'ΕΡΓΑΛΕΙΑ', 'Καθαρά και κοφτερά')
    table(d, ['Εργαλείο', 'Για κλαδιά'], [
        ['Ψαλίδι χειρός', 'Ως 2 εκατοστά'],
        ['Μακρύ κλαδευτήρι', '2 ως 4 εκατοστά'],
        ['Πριόνι κλαδέματος', 'Πάνω από 4 εκατοστά'],
        ['Σκάλα ή εξέδρα', 'Ψηλά κλαδιά, σταθερό έδαφος, δεύτερος άνθρωπος'],
    ], [520, 1100], size=42, top=470)


def s5(d):
    title(d, 'ΥΓΙΕΙΝΗ ΕΡΓΑΛΕΙΩΝ', 'Ο φθηνότερος τρόπος να μη μεταφερθεί ασθένεια')
    bullets(d, [
        ('Οινόπνευμα —', '70 % στις λεπίδες, πριν από κάθε δέντρο'),
        ('Αραιωμένη χλωρίνη —', 'μετά ξέπλυμα και λάδωμα'),
        ('Δέντρο με όγκους —', 'απολύμανση πριν περάσεις σε υγιές'),
    ], size=44)


def s6(d):
    title(d, 'ΠΟΥ ΚΑΡΠΙΖΕΙ Η ΕΛΙΑ')
    bullets(d, [
        ('Καρπός —', 'στους βλαστούς της προηγούμενης χρονιάς'),
        ('Ένας κλαδίσκος —', 'καρπίζει 1–2 φορές και μετά εξασθενεί'),
        ('Σκιά —', 'χωρίς φως δεν σχηματίζονται μπουμπούκια'),
        ('Παρενιαυτοφορία —', 'χρονιά με πολύ καρπό, χρονιά με λίγο'),
    ], size=44)


def s7(d):
    title(d, 'ΝΕΑΡΟ ΔΕΝΤΡΟ', 'Σκελετός, όχι καρπός · τα πρώτα 3–5 χρόνια')
    bullets(d, [
        ('1 —', 'όχι υπερβολικό κούρεμα · καθυστερεί τον καρπό'),
        ('2 —', 'ένας κεντρικός κορμός · χαμηλά κλαδιά σταδιακά έξω'),
        ('3 —', 'κυπελλοειδές: 3–4 βασικά κλαδιά, ανοιχτό κέντρο'),
        ('4 —', 'αραίωμα βλαστών 1–2 φορές τον χρόνο'),
        ('5 —', 'όχι οξείες γωνίες με τον κορμό · σπάνε'),
    ], size=44)


def s8(d):
    title(d, 'ΩΡΙΜΟ ΔΕΝΤΡΟ: 8 ΒΗΜΑΤΑ')
    bullets(d, [
        ('1 —', 'κοίτα το δέντρο από μακριά'),
        ('2 —', 'νεκρό, άρρωστο, σπασμένο ξύλο'),
        ('3 —', 'ριζοβλάστους, στη βάση'),
        ('4 —', 'λαίμαργους μέσα στην κόμη'),
        ('5 —', 'ό,τι διασταυρώνεται ή τρίβεται'),
        ('6 —', 'άνοιξε το κέντρο: κοψίματα στη βάση'),
        ('7 —', 'έλεγξε το ύψος · κατέβασέ το σταδιακά'),
        ('8 —', 'κοίτα ξανά: πάνω από το 1/3, σταμάτα'),
    ], size=42)


def s9(d):
    title(d, 'ΑΡΑΙΩΜΑ, ΟΧΙ ΚΟΥΡΕΜΑ')
    bullets(d, [
        ('Αραίωμα —', 'ολόκληρο κλαδί, στη βάση του'),
        ('Κούρεμα κορυφών —', 'πολλοί πυκνοί, αδύναμοι βλαστοί'),
        ('Αποτέλεσμα —', 'πυκνή κόμη, πολύ φύλλωμα, λίγος καρπός'),
    ], size=46)


def s10(d):
    title(d, 'ΧΟΝΤΡΟ ΚΛΑΔΙ: ΤΡΙΑ ΚΟΨΙΜΑΤΑ', 'Για κλαδί πάνω από 3–4 εκατοστά')
    bullets(d, [
        ('1 —', 'από κάτω, 20–30 εκατοστά από τον κορμό, ως το 1/3 του πάχους'),
        ('2 —', 'από πάνω, λίγο πιο πέρα · το κλαδί πέφτει'),
        ('3 —', 'τελικό κόψιμο έξω από τον γιακά του κλαδιού'),
        ('Χωρίς —', 'κολόβωμα · σημασία έχει το καθαρό κόψιμο'),
    ], size=42)


def s11(d):
    title(d, 'ΤΙ ΚΟΒΕΙΣ ΚΑΙ ΤΙ ΟΧΙ')
    table(d, ['Τι βλέπεις', 'Τι κάνεις'], [
        ['Νεκρό ή σπασμένο κλαδί', 'Κόψιμο ως το υγιές ξύλο'],
        ['Ριζοβλάστοι στη βάση', 'Κόψιμο όσο πιο χαμηλά γίνεται'],
        ['Κάθετοι λαίμαργοι', 'Κόψιμο, εκτός αν γεμίζουν κενό'],
        ['Κλαδιά που διασταυρώνονται', 'Κρατάς το ένα'],
        ['Πυκνά σημεία', 'Αραίωμα, όχι κούρεμα'],
        ['Βλαστοί με όγκους', '10–15 εκατοστά κάτω από τον όγκο'],
        ['Καρποφόροι κλαδίσκοι, νέοι βλαστοί', 'Τους αφήνεις: είναι η σοδειά'],
    ], [700, 960], size=36, top=340)


def s12(d):
    title(d, 'ΠΟΣΟ ΚΟΒΕΙΣ')
    figures(d, [('15–25 %', 'ΤΗΣ ΚΟΜΗΣ ΤΟ ΧΡΟΝΟ'), ('1/3', 'ΤΟ ΜΕΓΙΣΤΟ ΜΙΑ ΧΡΟΝΙΑ')],
            'Έντονο κλάδεμα: πολλή βλάστηση και λίγος καρπός για 1–2 χρονιές')


def s13(d):
    title(d, 'ΠΑΡΕΝΙΑΥΤΟΦΟΡΙΑ')
    bullets(d, [
        ('Χρονιά με πολύ καρπό —', 'λίγο πιο έντονο κλάδεμα'),
        ('Χρονιά με λίγο καρπό —', 'ελαφρύ κλάδεμα, κράτα το καρποφόρο ξύλο'),
        ('Και ακόμα —', 'πότισμα, λίπανση, αραίωμα καρπού'),
    ], size=44)


def s14(d):
    title(d, 'ΠΑΡΑΜΕΛΗΜΕΝΟ ΔΕΝΤΡΟ', 'Ανανέωση σε 3 χρόνια, όχι ένα σκληρό κούρεμα')
    table(d, ['Χρονιά', 'Τι κάνεις'], [
        ['1η', 'Νεκρό ξύλο, ριζοβλάστοι, πυκνά κλαδιά · 1–2 παράθυρα φωτός'],
        ['2η', 'Μείωση ύψους πάνω σε χαμηλότερα πλάγια κλαδιά · αραίωμα'],
        ['3η', 'Τελικό σχήμα · κρατάς τους νέους βλαστούς'],
    ], [220, 1450], size=40, top=470)


def s15(d):
    title(d, 'ΜΕΤΑ ΤΟ ΚΛΑΔΕΜΑ')
    table(d, ['Τι', 'Πότε', 'Πώς'], [
        ['Καθάρισμα', 'Αμέσως', 'Άρρωστα μακριά · υγιή στο κομπόστ'],
        ['Χαλκός', 'Πριν την άνθηση', 'Σύμφωνα με την ετικέτα'],
        ['Λίπανση', 'Τέλος χειμώνα', 'Άζωτο, ανάλογα με ανάλυση'],
        ['Πότισμα', 'Αρχή βλάστησης', 'Βαθύ, αν η άνοιξη είναι ξερή'],
    ], [340, 560, 800], size=42, top=450)


def s16(d):
    title(d, 'ΒΑΚΤΗΡΙΩΣΗ ΤΗΣ ΕΛΙΑΣ', 'Σκληροί στρογγυλοί όγκοι σε κλαδιά και βλαστούς')
    bullets(d, [
        ('Μπαίνει —', 'από πληγές · το κλάδεμα τη διαδίδει'),
        ('Σειρά —', 'τα δέντρα με όγκους τελευταία'),
        ('Εργαλεία —', 'απολύμανση μετά από κάθε δέντρο'),
        ('Κόψιμο —', '10–15 εκατοστά κάτω από τον όγκο'),
        ('Χαλκός —', 'μετά το κλάδεμα, σύμφωνα με την ετικέτα'),
    ], size=44)


def s17(d):
    title(d, 'ΤΟ ΗΜΕΡΟΛΟΓΙΟ ΤΟΥ ΕΛΑΙΩΝΑ')
    table(d, ['Περίοδος', 'Τι κάνεις'], [
        ['Οκτώβριος – Δεκέμβριος', 'Συγκομιδή · μετά καθάρισμα, χαλκός όπου χρειάζεται'],
        ['Δεκέμβριος – Μάρτιος', 'Κλάδεμα · η Βόρεια Ελλάδα προς το τέλος'],
        ['Τέλη Φεβρουαρίου – Μάρτιος', 'Λίπανση, χαλκός πριν τη νέα βλάστηση'],
        ['Απρίλιος', 'Νέα βλάστηση · έλεγχος για ασθένειες'],
        ['Μάιος – Ιούνιος', 'Άνθηση και καρπόδεση · χωρίς κλάδεμα'],
        ['Ιούλιος – Σεπτέμβριος', 'Πότισμα · παρακολούθηση του δάκου'],
    ], [620, 1080], size=38, top=350)


def s18(d):
    title(d, 'ΤΑ ΣΥΧΝΑ ΛΑΘΗ')
    bullets(d, [
        'Κούρεμα της κορυφής',
        'Πολύ κόψιμο μονομιάς, πάνω από το 1/3',
        'Κλάδεμα με βροχή ή παγετό',
        'Εργαλεία χωρίς απολύμανση',
        'Κολοβώματα, κοψίματα μακριά από τη βάση',
        'Κόψιμο του καρποφόρου ξύλου',
        'Ξεχασμένοι ριζοβλάστοι',
        'Ένα μεγάλο κλάδεμα κάθε 5 χρόνια',
    ], size=44)


def s19(d):
    title(d, 'ΤΙ ΚΡΑΤΑΣ ΑΠΟ ΟΛΑ', 'Η ελιά δεν θέλει πολύ κλάδεμα, θέλει σωστό')
    bullets(d, [
        ('1 —', 'ελαφρύ κλάδεμα κάθε χρόνο, μετά τη συγκομιδή'),
        ('2 —', 'αραίωμα από τη βάση · ποτέ πάνω από το 1/3'),
        ('3 —', 'απολύμανση εργαλείων · παραμελημένο δέντρο σε 3 χρόνια'),
    ])


for i, fn in enumerate([s1, s2, s3, s4, s5, s6, s7, s8, s9, s10, s11, s12, s13, s14, s15, s16, s17, s18, s19], 1):
    slide(i, fn)

print('wrote %d slides to %s' % (len(SLIDES), OUT))
