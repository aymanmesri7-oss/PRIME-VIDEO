"""Bannière « VOICI TON BUREAU + prénom » : postée par Estelle dans chaque bureau 📸, seule pour les nouveaux, avec /bureaux pour les anciens."""
import asyncio, io, pathlib, re, unicodedata
import discord
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import liens
import messages
import prime
import rangs

MANAGER_ID = 977960166945325106  # Lucie l'ajoute dans tous les bureaux : ce n'est pas le sien
POLICE = str(pathlib.Path(__file__).parent / "polices" / "InterDisplay-BlackItalic.otf")
CENTRE, LARGEUR, TAILLE = (802, 325), 850, 194  # place du prénom dans images/bureau.webp
PHOTO, RAYON = (196, 312), 118  # place de la photo Discord
NOM_IMAGE = "bureau_photo.webp"  # en changer fait remplacer les anciennes bannières par /bureaux
RELIEF = ((12, "#850a1f"), (10, "#b01830"), (7, "#d9374d"), (5, "#f58c98"), (2, "#ffc4ca"), (0, "#ffffff"))
TITRE = "BIENVENUE DANS TON BUREAU"  # sert aussi à reconnaître le message déjà posté
TEXTE = f"""## :prime_couronne: {TITRE}
:prime_lien: Tu reçois **ton lien** ici
:prime_micro: Une question ? **Écris-la ici**
:prime_cloche: Regarde ce salon **tous les jours**"""
verrou = asyncio.Lock()

def propre(texte):
    """Garde les lettres et chiffres que la police sait écrire (𝓐𝔂 devient Ay, les emojis partent)."""
    texte = unicodedata.normalize("NFKC", texte)
    texte = "".join(c for c in texte if c in " -'._" or (c.isalnum() and ord(c) < 0x250))
    return " ".join(re.sub(r"[._]+", " ", texte).split()).strip(" -'").upper()

def prenom(affiche, pseudo):
    nom = propre(affiche) or propre(pseudo) or "CHAMPION"
    premier = nom.split()[0]
    return premier[:16] if len(nom) > 12 and len(premier) > 2 else nom[:16].strip()

def ronde(photo):
    """-> photo en rond avec un cadre blanc et un fin cercle rouge."""
    k, cote = 3, 2 * RAYON  # dessiné 3 fois plus grand puis réduit : bords lisses
    img = Image.open(io.BytesIO(photo)).convert("RGBA").resize((cote * k, cote * k), Image.Resampling.LANCZOS)
    fond = Image.new("RGBA", img.size, "#8f0a20")  # sous les photos transparentes
    fond.alpha_composite(img)
    total = cote + 32
    rond = Image.new("RGBA", (total * k, total * k))
    d = ImageDraw.Draw(rond)
    d.ellipse((0, 0, total * k - 1, total * k - 1), fill="#e0142f")
    d.ellipse((6 * k, 6 * k, (total - 6) * k, (total - 6) * k), fill="#ffffff")
    masque = Image.new("L", img.size)
    ImageDraw.Draw(masque).ellipse((0, 0, cote * k - 1, cote * k - 1), fill=255)
    rond.paste(fond, (16 * k, 16 * k), masque)
    return rond.resize((total, total), Image.Resampling.LANCZOS)

def banniere(nom, photo=None):
    """-> image webp avec le prénom en relief, penché comme les autres bannières."""
    accent = unicodedata.normalize("NFD", nom) != nom  # É, Ï : plus petit et plus bas, sinon l'accent touche la ligne du dessus
    taille = 156 if accent else TAILLE
    while (police := ImageFont.truetype(POLICE, taille)).getlength(nom) > LARGEUR:
        taille -= 4
    fond = Image.open(messages.IMAGES / "bureau.webp").convert("RGB")
    calque = Image.new("RGBA", fond.size)
    d = ImageDraw.Draw(calque)
    for y, couleur in RELIEF:
        # la hauteur part du milieu des capitales : les accents ne décalent pas le mot
        d.text((CENTRE[0], CENTRE[1] + 14 * accent + taille * .364 + y * taille / TAILLE), nom, font=police, fill=couleur, anchor="ms")
    calque = calque.rotate(3, Image.Resampling.BICUBIC, center=CENTRE)
    fond.paste(calque, mask=calque)
    if photo:
        rond = ronde(photo)
        coin = (PHOTO[0] - rond.width // 2, PHOTO[1] - rond.height // 2)
        ombre = Image.new("L", fond.size)
        ImageDraw.Draw(ombre).ellipse((coin[0], coin[1] + 14, coin[0] + rond.width, coin[1] + 14 + rond.height), fill=150)
        fond.paste("#140206", mask=ombre.filter(ImageFilter.GaussianBlur(14)))
        fond.paste(rond, coin, rond)
    sortie = io.BytesIO()
    fond.save(sortie, "WEBP", quality=90)
    return sortie.getvalue()

def est_bureau(salon):
    return isinstance(salon, discord.TextChannel) and salon.guild.id == rangs.SERVEUR_ID and salon.name.startswith("📸")

async def proprietaire(salon):
    """Le VA du bureau : celui dont le pseudo est dans le nom du salon, sinon le seul humain invité."""
    humains = []
    for cible in salon.overwrites:
        if isinstance(cible, discord.Role) or getattr(cible, "type", None) is discord.Role or cible.id == MANAGER_ID:
            continue
        try:
            m = salon.guild.get_member(cible.id) or await salon.guild.fetch_member(cible.id)
        except discord.NotFound:  # parti du serveur
            continue
        if not m.bot:
            humains.append(m)
    cle = lambda s: re.sub(r"[^a-z0-9_]", "", s.lower())
    return next((m for m in humains if cle(m.name) == cle(salon.name)), humains[0] if len(humains) == 1 else None)

async def poster(salon):
    """-> True si posté ou mis à jour, False si déjà bon ou si personne n'a ce bureau."""
    async with verrou:
        anciens = await prime.trouves(salon, salon.guild.me.id, TITRE)
        if anciens and NOM_IMAGE in str([c.to_dict() for c in anciens[0].components]):
            return False
        va = await proprietaire(salon)
        if not va:
            return False
        try:
            photo = await va.display_avatar.replace(size=512, static_format="png", format="png").read()
        except discord.HTTPException:  # photo introuvable : la bannière part sans
            photo = None
        image = await asyncio.to_thread(banniere, prenom(va.display_name, va.name), photo)
        b = messages.Brouillon(salon, messages.ROUGE, (NOM_IMAGE, image), TEXTE)
        if anciens:
            await anciens[0].edit(view=b.message(), attachments=b.fichiers(), allowed_mentions=discord.AllowedMentions.none())
            return True
        await salon.send(view=b.message(), files=b.fichiers(), allowed_mentions=discord.AllowedMentions.none(), silent=True)
        return True

async def nouveau(salon):
    if est_bureau(salon):
        try:
            await poster(salon)
        except discord.HTTPException as ex:
            print("Bureau:", salon.name, repr(ex))

async def commande(it):
    if not await liens.admin(it):
        return
    await it.response.defer(ephemeral=True, thinking=True)
    poses, passes, refus = 0, 0, []
    for salon in [s for s in it.guild.channels if est_bureau(s)]:
        try:
            if await poster(salon):
                poses += 1
            else:
                passes += 1
        except discord.HTTPException as ex:
            print("Bureau:", salon.name, repr(ex))
            refus.append(salon.mention)
    bilan = f"✅ {poses} bannières posées ou mises à jour, {passes} passés (déjà fait, ou personne dedans)."
    if refus:
        bilan += f"\n❌ {len(refus)} refusés : donne à Estelle « Voir le salon », « Envoyer des messages », « Joindre des fichiers » et « Voir les anciens messages ».\n" + " ".join(refus[:40])
    await it.followup.send(bilan, ephemeral=True)
