"""Les trois images que tout le monde voit : le classement, le total de la saison, l'objectif du jour."""
import io
from PIL import Image, ImageDraw, ImageFilter
import messages
from carte_subs import BLANC, METAUX, RANGS, ROUGE, SOMBRE, arrondi, ecrire, large, nombre, police, serrer

DOSSIER = messages.IMAGES / "tableaux"
RELIEF = [(1, "#850a1f"), (.8, "#b01830"), (.6, "#d9374d"), (.4, "#f58c98"), (.2, "#ffc4ca"), (0, BLANC)]
COULEURS = ["#ff5468", "#5a8dff", "#ffb648", "#38d6a6", "#b57bff", "#ff8cc0", "#7bd84f", "#62d0ff", "#ffd75a", "#c6d2e6"]
METAL_PODIUM = ["#ffc83d", "#dfe6f2", "#f07a35"]

def piece(nom, taille=None):
    im = Image.open(DOSSIER / f"{nom}.webp").convert("RGBA")
    return im.resize((taille, taille), Image.Resampling.LANCZOS) if taille else im

def poser(im, nom, cx, cy):
    p = piece(nom)
    im.paste(p, (round(cx - p.width / 2), round(cy - p.height / 2)), p)

def relief(im, cx, cy, texte, taille, largeur, ecart, epaisseur, angle):
    """Gros titre penché, avec son épaisseur et son ombre, comme sur les bannières."""
    p = serrer(texte, "InterDisplay-BlackItalic", taille, largeur, ecart)
    mot = Image.new("RGBA", im.size)
    d = ImageDraw.Draw(mot)
    for part, couleur in RELIEF:
        ecrire(d, cx, cy + epaisseur * part, [(texte, couleur)], p, ecart, centre=True)
    ombre = Image.new("RGBA", im.size, "#1a0006")
    ombre.putalpha(mot.getchannel("A").transform(im.size, Image.Transform.AFFINE, (1, 0, 0, 0, 1, -epaisseur)).filter(ImageFilter.GaussianBlur(epaisseur)))
    ombre.alpha_composite(mot)
    ombre = ombre.rotate(angle, Image.Resampling.BICUBIC, center=(cx, cy))
    im.paste(ombre, (0, 0), ombre)

def barre(im, nom, x, y, l):
    """La barre pleine, serrée dans la longueur l : le dégradé finit toujours en blanc."""
    pleine = Image.open(DOSSIER / f"{nom}.webp").convert("RGB")
    l = max(pleine.height, round(l))
    arrondi(im, (x, y, x + l, y + pleine.height), pleine.height // 2, pleine.crop((pleine.height // 2, 0, pleine.width - pleine.height // 2, pleine.height)).resize((l, pleine.height), Image.Resampling.LANCZOS))

def pilule(im, cx, y, h, icone, cote, morceaux, taille, bord):
    p = police("Inter-ExtraBold", taille)
    l = large("".join(t for t, _ in morceaux), p) + cote + 14 + 2 * bord
    x = round(cx - l / 2)
    arrondi(im, (x, y, x + l, y + h), h // 2, BLANC)
    i = piece(icone, cote)
    im.paste(i, (x + bord, round(y + (h - cote) / 2)), i)
    ecrire(ImageDraw.Draw(im), x + bord + cote + 14, y + h / 2, morceaux, p)

def sortir(im):
    f = io.BytesIO()
    im.save(f, "WEBP", quality=90)
    return f.getvalue()

def rond(im, x, y, cote, photo, lettre, couleur, bord, trait):
    arrondi(im, (x, y, x + cote, y + cote), cote // 2, bord)
    dedans = cote - 2 * trait
    if photo:
        img = Image.open(io.BytesIO(photo)).convert("RGBA").resize((dedans, dedans), Image.Resampling.LANCZOS)
        fond = Image.new("RGBA", img.size, "#8f0a20")
        fond.alpha_composite(img)
        arrondi(im, (x + trait, y + trait, x + trait + dedans, y + trait + dedans), dedans // 2, fond.convert("RGB"))
    else:
        arrondi(im, (x + trait, y + trait, x + trait + dedans, y + trait + dedans), dedans // 2, couleur)
        ecrire(ImageDraw.Draw(im), x + cote / 2, y + cote / 2, [(lettre, BLANC)], police("InterDisplay-Black", round(cote * .46)), centre=True)

def nom_rang(rang):
    metal, _, niveau = rang.removeprefix("rang_").partition("_")
    return f"{metal.upper()} {'I' * int(niveau or 0)}".strip(), METAUX[metal]

def classement(top):
    """top : [(nom, photo ou None, subs, rang ou None, places gagnées ou None)], 10 au plus, du premier au dernier."""
    im = Image.open(DOSSIER / "classement.webp").convert("RGB")
    d = ImageDraw.Draw(im)
    vide = ("À prendre", None, None, None, None)
    for i, (cx, y_photo, cote, y_nom, taille) in enumerate(((540, 436, 128, 596, 84), (206, 480, 104, 616, 64), (874, 480, 104, 616, 64))):
        nom, photo, subs, rang, _ = top[i] if i < len(top) else vide
        encre = SOMBRE if i == 0 else BLANC
        rond(im, cx - cote // 2, y_photo, cote, photo, "?" if subs is None else nom[0], "#5a2a34" if subs is None else COULEURS[i], METAL_PODIUM[i], 5)
        l = 300 if i == 0 else 268
        ecrire(d, cx, y_nom, [(nom, encre)], serrer(nom, "Inter-ExtraBold", 31, l), centre=True)
        t = "0" if subs is None else nombre(subs)
        ecrire(d, cx, 661 if i == 0 else 671, [(t, ROUGE if i == 0 else BLANC)], serrer(t, "InterDisplay-Black", taille, l, -2), -2, centre=True)
        if rang:
            texte, _ = nom_rang(rang)
            p = police("Inter-ExtraBold", 21)
            x = round(cx - (46 + 8 + large(texte, p)) / 2)
            b = Image.open(RANGS / f"{rang}.webp").convert("RGBA").resize((46, 46), Image.Resampling.LANCZOS)
            im.paste(b, (x, 737), b)
            ecrire(d, x + 54, 760, [(texte, encre)], p)
    for i in range(3, 10):
        nom, photo, subs, rang, bouge = top[i] if i < len(top) else vide
        y = 873 + 97 * (i - 3)
        libre = subs is None
        ecrire(d, 110, y, [(str(i + 1), "#a8737d" if libre else BLANC)], police("InterDisplay-BlackItalic", 38), centre=True)
        rond(im, 156, y - 29, 58, photo, "?" if libre else nom[0], "#5a2a34" if libre else COULEURS[i], "#8a5a62" if libre else BLANC, 3)
        ecrire(d, 236, y, [(nom, "#a8737d" if libre else BLANC)], serrer(nom, "Inter-ExtraBold", 31, 295))
        if libre:
            continue
        if rang:
            texte, couleur = nom_rang(rang)
            b = Image.open(RANGS / f"{rang}.webp").convert("RGBA").resize((58, 58), Image.Resampling.LANCZOS)
            im.paste(b, (546, y - 29), b)
            ecrire(d, 614, y, [(texte, couleur)], police("Inter-ExtraBold", 22))
        t = nombre(subs)
        p = serrer(t, "InterDisplay-Black", 44, 130)
        ecrire(d, 914 - large(t, p), y, [(t, BLANC)], p)
        # flèche dessinée : la police n'a pas forcément ce signe
        p, couleur = police("Inter-ExtraBold", 23), "#6dff9c" if (bouge or 0) > 0 else "#ff8d99"
        if bouge:
            t = str(abs(bouge))
            ecrire(d, 994 - large(t, p), y, [(t, couleur)], p)
            x, s = 994 - large(t, p) - 24, 1 if bouge > 0 else -1
            d.polygon([(x, y + 7 * s), (x + 16, y + 7 * s), (x + 8, y - 8 * s)], fill=couleur)
        else:
            t = "NEW" if bouge is None else "="
            ecrire(d, 994 - large(t, p), y, [(t, "#6dff9c" if bouge is None else "#a8737d")], p)
    libres = 10 - len(top)
    fin = [("Encore ", SOMBRE), (f"{libres} place{'s' * (libres > 1)}", ROUGE), (" à prendre dans le top 10", SOMBRE)] if libres > 0 else \
          [("Il faut ", SOMBRE), (f"{nombre(top[9][2] + 1)} subs", ROUGE), (" pour entrer dans le top 10", SOMBRE)]
    pilule(im, 540, 1522, 68, "icone_courbe", 38, fin, 28, 32)
    return sortir(im)

def saison(numero, jour, subs, but, depart=None):
    """jour : 1 à 14, ou 0 avant le départ (depart : la date en toutes lettres, subs : les jours qui restent, None si rien n'est prévu)."""
    im = Image.open(DOSSIER / f"saison_{jour}.webp").convert("RGB")
    d = ImageDraw.Draw(im)
    relief(im, 600, 403, f"SAISON {numero}", 74, 520, -1, 8, 3)
    relief(im, 593, 560, nombre(subs) if jour else "BIENTÔT" if subs is None else f"J-{subs}" if subs else "JOUR J", 216, 640, -9 if jour or subs else -2, 15, 3)
    part = min(1, subs / but) if jour else 0
    if part:
        barre(im, "saison_barre", 83, 1193, 1004 * part)
    if part > .86:  # le cadeau reste devant la barre quand elle arrive au bout
        i = piece("icone_cadeau", 206)
        im.paste(i, (968, 1088), i)
    if part < 1:
        poser(im, "gemme_saison", 83 + 1004 * part if part else 125, 1226)
    p = police("InterDisplay-Black", 58)
    if not jour and depart:
        texte = [("DÉPART LE ", BLANC), (depart, "#ff8d99")]
    elif part < 1:
        texte = [("OBJECTIF ", BLANC), (f"{nombre(but)} SUBS", "#ff8d99")]
    else:
        texte = [("OBJECTIF ", BLANC), ("ATTEINT !", "#ff8d99")]
    ecrire(d, 600, 1339, texte, p, -1, centre=True)
    return sortir(im)

def objectif(n, but, hier, demain):
    """n subs aujourd'hui sur but ; hier : ceux d'hier ; demain : l'objectif suivant si on s'arrête là."""
    im = Image.open(DOSSIER / "jour.webp").convert("RGB")
    d = ImageDraw.Draw(im)
    paliers = [but * k // 4 for k in (1, 2, 3, 4)]
    suivant = next((p for p in paliers if p > n), None)
    X = lambda v: 90 + 1070 * min(1, v / but)
    fini = n >= but
    relief(im, 644, 116, "OBJECTIF", 80, 700, -4, 10, 2)
    relief(im, 641, 234, "ATTEINT !" if fini else f"{nombre(but)} SUBS", 176, 1010, -7, 14, 2)
    sous = f"{nombre(n)} SUBS AUJOURD'HUI" if fini else f"PLUS QUE {nombre(but - n)} AUJOURD'HUI" if n else "À FAIRE AUJOURD'HUI"
    ecrire(d, 644, 361, [(sous, BLANC)], police("InterDisplay-Black", 38), 1, centre=True)
    if n:
        barre(im, "jour_barre", 79, 512, X(n) - 79 + 26 * (n >= but))
    for v in paliers:
        x = X(v)
        if v <= n and v < but:
            poser(im, "coche", x, 538)
        else:
            nom = ("trophee_grand" if v == suivant or n >= but else "trophee") if v == but else "etoile" if v == suivant else None
            if nom:
                poser(im, nom, x, 538)
            else:  # palier plus loin
                arrondi(im, (x - 16, 522, x + 16, 554), 16, "#ff8d99")
                arrondi(im, (x - 11, 527, x + 11, 549), 11, "#5a0716")
        ecrire(d, x, 628 if v == suivant else 606, [(nombre(v), BLANC if v == suivant else "#ffd3d8")], police("InterDisplay-Black", 40 if v == suivant else 32), centre=True)
    if n < but:
        x = X(n)
        poser(im, "gemme", x, 538)
        t, p = nombre(n), police("InterDisplay-Black", 46)
        l = max(110, large(t, p, -1) + 62)
        gauche = max(20, min(1268 - l, x - l / 2))
        arrondi(im, (gauche, 398, gauche + l, 464), 22, BLANC)
        d.polygon([(x - 13, 463), (x + 13, 463), (x, 477)], fill=BLANC)
        ecrire(d, gauche + l / 2, 431, [(t, ROUGE)], p, -1, centre=True)
    if fini:
        fin = [("Demain, on vise ", SOMBRE), (f"{nombre(demain)} subs", ROUGE), (" !", SOMBRE)]
    elif hier:
        fin = [("Hier : ", SOMBRE), (f"{nombre(hier)} sub{'s' * (hier > 1)}", ROUGE), (". Aujourd'hui, on fait plus !", SOMBRE)]
    else:
        fin = [("Premier palier : ", SOMBRE), (f"{nombre(paliers[0])} subs", ROUGE), (", on y va !", SOMBRE)]
    pilule(im, 644, 662, 72, "icone_courbe", 44, fin, 32, 34)
    return sortir(im)
