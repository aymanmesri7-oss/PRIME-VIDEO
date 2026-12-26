"""L'image « VOICI TES SUBS » d'un VA : ses vrais chiffres écrits sur le fond mes_subs.webp (1080 x 1296)."""
import io
from PIL import Image, ImageDraw, ImageFont
import messages

POLICES = messages.IMAGES.parent / "polices"
RANGS = messages.IMAGES / "rangs"
BLANC, ROUGE, SOMBRE, ROSE = "#ffffff", "#e0142f", "#2a070d", "#ff6272"
METAUX = {"prime": "#ff5a68", "diamant": "#6fb6ff", "platine": "#3fe6bd", "or": "#ffc83d", "argent": "#c6d2e6", "bronze": "#f0935a"}
BARRE = (98, 1015, 982, 1049)

def police(nom, taille):
    return ImageFont.truetype(str(POLICES / f"{nom}.otf"), taille)

def large(texte, p, ecart=0):
    return p.getlength(texte) + ecart * (len(texte) - 1)

def ecrire(d, x, y, morceaux, p, ecart=0, centre=False):
    """morceaux : [(texte, couleur)], y = milieu des capitales. ecart : espace en plus entre les lettres. -> x de fin"""
    tout = "".join(t for t, _ in morceaux)
    if centre:
        x -= large(tout, p, ecart) / 2
    base, i = y + p.size * .364, 0
    for texte, couleur in morceaux:
        for lettre in texte:
            d.text((x + p.getlength(tout[:i + 1]) - p.getlength(lettre) + ecart * i, base), lettre, font=p, fill=couleur, anchor="ls")
            i += 1
    return x + large(tout, p, ecart)

def serrer(texte, nom, taille, largeur, ecart=0):
    """La plus grande police qui tient dans la largeur."""
    while large(texte, p := police(nom, taille), ecart) > largeur:
        taille -= 2
    return p

def arrondi(im, boite, rayon, couleur):
    """Rectangle arrondi aux bords lisses (dessiné 4 fois plus grand)."""
    x, y, x2, y2 = (round(v) for v in boite)
    masque = Image.new("L", ((x2 - x) * 4, (y2 - y) * 4))
    ImageDraw.Draw(masque).rounded_rectangle((0, 0, masque.width - 1, masque.height - 1), rayon * 4, fill=255)
    masque = masque.resize((x2 - x, y2 - y), Image.Resampling.LANCZOS)
    im.paste(couleur if isinstance(couleur, Image.Image) else Image.new("RGB", masque.size, couleur), (x, y), masque)

def nombre(n):
    return f"{n:,}".replace(",", " ")

def etiquette(im, centre, y, texte, fond, couleur):
    p = police("Inter-ExtraBold", 26)
    l = large(texte, p)
    arrondi(im, (centre - l / 2 - 22, y, centre + l / 2 + 22, y + 49), 24, fond)
    ecrire(ImageDraw.Draw(im), centre, y + 24.5, [(texte, couleur)], p, centre=True)

def dessiner(nom, photo, rang, n, aujourdhui, paliers, dollars):
    """rang : ("rang_or_3" ou None) ; paliers : [(seuil, centimes)] du plus haut au plus bas ; dollars : centimes -> texte"""
    im = Image.open(messages.IMAGES / "mes_subs.webp").convert("RGB")
    d = ImageDraw.Draw(im)
    seuil, centimes = next(p for p in paliers if n >= p[0])
    suivant = next((p for p in reversed(paliers) if p[0] > n), None)
    # qui
    p_nom, p_rang = serrer(nom, "InterDisplay-Black", 54, 560, -1), police("Inter-ExtraBold", 27)
    metal, _, niveau = (rang or "").removeprefix("rang_").partition("_")
    nom_rang = f"{metal.upper()} {'I' * int(niveau or 0)}".strip() if rang else "PAS ENCORE DE RANG"
    texte_l = max(large(nom, p_nom, -1), large(nom_rang, p_rang) + (64 if rang else 0))
    x = round((1080 - 132 - 26 - texte_l) / 2)
    arrondi(im, (x, 387, x + 132, 519), 66, BLANC)
    if photo:
        rond = Image.open(io.BytesIO(photo)).convert("RGBA").resize((122, 122), Image.Resampling.LANCZOS)
        fond = Image.new("RGBA", rond.size, "#8f0a20")
        fond.alpha_composite(rond)
        arrondi(im, (x + 5, 392, x + 127, 514), 61, fond.convert("RGB"))
    else:
        arrondi(im, (x + 5, 392, x + 127, 514), 61, "#c5243c")
        ecrire(d, x + 66, 453, [(nom[0], BLANC)], police("InterDisplay-Black", 61), centre=True)
    x += 158
    ecrire(d, x, 421, [(nom, BLANC)], p_nom, -1)
    if rang:
        badge = Image.open(RANGS / f"{rang}.webp").convert("RGBA").resize((54, 54), Image.Resampling.LANCZOS)
        im.paste(badge, (x, 458), badge)
        ecrire(d, x + 64, 485, [(nom_rang, METAUX[metal])], p_rang)
    else:
        ecrire(d, x, 485, [(nom_rang, "#ffc4ca")], p_rang)
    # les deux grands chiffres
    subs, gain = nombre(n), dollars(n * centimes)
    ecrire(d, 292, 702, [(subs, BLANC)], serrer(subs, "InterDisplay-Black", 158, 390, -6), -6, centre=True)
    ecrire(d, 787, 702, [(gain, ROUGE)], serrer(gain, "InterDisplay-Black", 100, 400, -4), -4, centre=True)
    etiquette(im, 292, 787, f"+{nombre(aujourdhui)} aujourd'hui", *(("#0f3d22", "#6dff9c") if aujourdhui else ("#3a1219", "#ff8d99")))
    etiquette(im, 787, 787, f"{dollars(centimes)} par sub", ROUGE, BLANC)
    # le palier suivant
    p, gras, normal = police("InterDisplay-Black", 46), police("Inter-ExtraBold", 27), police("Inter-Bold", 27)
    if suivant:
        reste = suivant[0] - n
        ecrire(d, 540, 963, [("PLUS QUE ", BLANC), (f"{nombre(reste)} SUB{'S' * (reste > 1)}", ROSE), (" !", BLANC)], p, -1, centre=True)
        part = (n - seuil) / (suivant[0] - seuil)
        droite, bas = suivant, [(f"À {nombre(suivant[0])} subs, tu touches ", SOMBRE), (dollars(suivant[0] * suivant[1]), ROUGE)]
    else:
        ecrire(d, 540, 963, [("PALIER ", BLANC), ("MAXIMUM", ROSE), (" !", BLANC)], p, -1, centre=True)
        part, droite, bas = 1, None, [("Chaque sub en plus = ", SOMBRE), (dollars(centimes), ROUGE)]
    if part:
        x1, y1, x2, y2 = BARRE
        pleine = Image.open(messages.IMAGES / "mes_subs_barre.webp").convert("RGB")  # la barre pleine, avec 20 pixels de lueur autour
        l = round(max(26, (x2 - x1 - 12) * part))
        # le dégradé finit toujours en blanc au bout de la barre
        coeur = pleine.crop((26, 26, 26 + x2 - x1 - 12, 48)).resize((l, 22), Image.Resampling.LANCZOS)
        arrondi(im, (x1 + 6, y1 + 6, x1 + 6 + l, y2 - 6), 11, coeur)
    for cote, (s, c) in ((0, (seuil, centimes)), *([(1, droite)] if droite else [])):
        a, b = nombre(s), f" subs · {dollars(c)}"
        x = 98 if not cote else 982 - large(a, gras) - large(b, normal)
        ecrire(d, ecrire(d, x, 1082, [(a, BLANC)], gras), 1082, [(b, "#dcc6ca")], normal)
    # la promesse
    p = police("Inter-ExtraBold", 28)
    l = large("".join(t for t, _ in bas), p) + 54 + 64
    x = round(540 - l / 2)
    arrondi(im, (x, 1170, x + l, 1240), 35, BLANC)
    piece = Image.open(RANGS / "argent.webp").convert("RGBA").resize((40, 40), Image.Resampling.LANCZOS)
    im.paste(piece, (x + 32, 1185), piece)
    ecrire(d, x + 86, 1205, bas, p)
    sortie = io.BytesIO()
    im.save(sortie, "WEBP", quality=92)
    return sortie.getvalue()
