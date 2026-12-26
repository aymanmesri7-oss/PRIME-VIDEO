"""Message d'accueil dans chaque bureau 🏠 : bannière avec prénom et photo, puis la vidéo d'Ayman (la dernière de REGARDE-ICI-DABORD).
Posté par arrivee.py pour les nouveaux, avec /bureaux pour les anciens. C'est PRIME qui parle ; Estelle prend le relais s'il n'a pas accès."""
import asyncio, io, pathlib, re, unicodedata
import discord
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import arrivee
import liens
import messages
import rangs

MANAGER_ID = 977960166945325106  # MZ est ajouté dans tous les bureaux : ce n'est pas le sien
POLICE = str(pathlib.Path(__file__).parent / "polices" / "InterDisplay-BlackItalic.otf")
# place du prénom (centre, largeur max, taille, angle) et de la photo (centre, rayon) sur chaque fond
BUREAU = dict(fond="bureau.webp", centre=(802, 325), largeur=850, taille=194, angle=3, photo=(196, 312), rayon=118)
ARRIVEE = dict(fond="arrivee.webp", centre=(1044, 297), largeur=930, taille=232, angle=2, photo=(281, 291), rayon=144, dessus=("coche.png", (328, 306)))
RECRUE = dict(fond="recrue.webp", centre=(835, 288), largeur=880, taille=232, angle=2, photo=(186, 296), rayon=128, cadre=("#ffd257", "#070504"),
              relief=((15, "#5a3000"), (12, "#a86400"), (9, "#d98a00"), (6, "#ffc226"), (3, "#ffe08a"), (0, "#ffffff")))
NOM_IMAGE = "bureau_accueil.webp"  # en changer fait remplacer les anciens messages par /bureaux
RELIEF = ((12, "#850a1f"), (10, "#b01830"), (7, "#d9374d"), (5, "#f58c98"), (2, "#ffc4ca"), (0, "#ffffff"))
TEXTE = "## :prime_trophee: FÉLICITATIONS {va}\n**Bienvenue chez PRIME Agency !**\n---\n"
AVEC_VIDEO = ":prime_video: **Regarde cette vidéo explicative.**\nJe t'y montre les étapes à suivre.\nUne question\u00a0? **Écris-moi ici.**"
EMPLACEMENT = "emplacement.mp4"  # vidéo de test d'Ayman (noire), à la place de la vraie tant qu'il n'y en a pas
VIDEO_EXT = (".mp4", ".mov", ".m4v", ".webm")
estelle = None  # donné par main.py : elle seule a le droit de lire les fichiers des autres
parleur = None  # le bot PRIME, donné par main.py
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

def ronde(photo, rayon, cadre="#ffffff", bord="#e0142f"):
    """-> photo en rond avec un cadre et un fin cercle autour."""
    k, cote = 3, 2 * rayon  # dessiné 3 fois plus grand puis réduit : bords lisses
    img = Image.open(io.BytesIO(photo)).convert("RGBA").resize((cote * k, cote * k), Image.Resampling.LANCZOS)
    fond = Image.new("RGBA", img.size, "#8f0a20")  # sous les photos transparentes
    fond.alpha_composite(img)
    total = cote + 32
    rond = Image.new("RGBA", (total * k, total * k))
    d = ImageDraw.Draw(rond)
    d.ellipse((0, 0, total * k - 1, total * k - 1), fill=bord)
    d.ellipse((6 * k, 6 * k, (total - 6) * k, (total - 6) * k), fill=cadre)
    masque = Image.new("L", img.size)
    ImageDraw.Draw(masque).ellipse((0, 0, cote * k - 1, cote * k - 1), fill=255)
    rond.paste(fond, (16 * k, 16 * k), masque)
    return rond.resize((total, total), Image.Resampling.LANCZOS)

def banniere(nom, photo=None, style=BUREAU):
    """-> image webp avec le prénom en relief, penché comme les autres bannières."""
    accent = unicodedata.normalize("NFD", nom) != nom  # É, Ï : plus petit et plus bas, sinon l'accent touche la ligne du dessus
    centre, taille = style["centre"], int(style["taille"] * (.8 if accent else 1))
    while (police := ImageFont.truetype(POLICE, taille)).getlength(nom) > style["largeur"]:
        taille -= 4
    fond = Image.open(messages.IMAGES / style["fond"]).convert("RGB")
    calque = Image.new("RGBA", fond.size)
    d = ImageDraw.Draw(calque)
    for y, couleur in style.get("relief", RELIEF):
        # la hauteur part du milieu des capitales : les accents ne décalent pas le mot
        d.text((centre[0], centre[1] + 14 * accent + taille * .364 + y * taille / 194), nom, font=police, fill=couleur, anchor="ms")
    calque = calque.rotate(style["angle"], Image.Resampling.BICUBIC, center=centre)
    fond.paste(calque, mask=calque)
    if photo:
        rond = ronde(photo, style["rayon"], *style.get("cadre", ()))
        coin = (style["photo"][0] - rond.width // 2, style["photo"][1] - rond.height // 2)
        ombre = Image.new("L", fond.size)
        ImageDraw.Draw(ombre).ellipse((coin[0], coin[1] + 14, coin[0] + rond.width, coin[1] + 14 + rond.height), fill=150)
        fond.paste("#140206", mask=ombre.filter(ImageFilter.GaussianBlur(14)))
        fond.paste(rond, coin, rond)
    if "dessus" in style:
        nom_image, place = style["dessus"]
        dessus = Image.open(messages.IMAGES / nom_image).convert("RGBA")
        fond.paste(dessus, place, dessus)
    sortie = io.BytesIO()
    fond.save(sortie, "WEBP", quality=90)
    return sortie.getvalue()

def est_bureau(salon):
    return isinstance(salon, discord.TextChannel) and salon.guild.id == rangs.SERVEUR_ID and salon.name.startswith(("🏠", "📸"))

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
    return (next((m for m in humains if cle(m.name) == cle(salon.name)), None)
            or next((m for m in humains if nom_bureau(m) == salon.name), humains[0] if len(humains) == 1 else None))

def nom_bureau(va):
    return "🏠・" + prenom(va.display_name, va.name).lower().replace("'", "-").replace(" ", "-")

async def renommer(salon):
    """Ancien nom 📸-pseudo -> 🏠・prénom. Les bureaux sans VA (📸-prime) ne bougent pas."""
    if salon.name.startswith("📸") and (va := await proprietaire(salon)):
        await gerant(salon).edit(name=nom_bureau(va))

def gerant(salon):
    """Le salon vu par PRIME s'il peut gérer les salons, sinon par Estelle."""
    autre = parleur.get_channel(salon.id) if parleur else None
    return autre if autre and autre.permissions_for(autre.guild.me).manage_channels else salon

def chez_parleur(salon):
    """Le même salon vu par PRIME s'il peut y écrire, sinon par Estelle."""
    autre = parleur.get_channel(salon.id) if parleur else None
    if autre:
        p = autre.permissions_for(autre.guild.me)
        if p.view_channel and p.send_messages and p.attach_files and p.read_message_history:
            return autre
    return salon

def resume(m):
    return str([c.to_dict() for c in m.components])

async def accueils(salon):
    """Nos messages d'accueil dans ce bureau, anciennes versions comprises."""
    return [m async for m in salon.history(limit=200) if m.author.id == salon.guild.me.id and re.search(r"bureau(_\w+)?\.webp", resume(m))]

async def ma_video(guild):
    """La dernière vidéo de REGARDE-ICI-DABORD. -> (nom, contenu), ou l'adresse du salon si elle est trop lourde, ou None."""
    salon = next((s for s in guild.text_channels if "regarde-ici" in unicodedata.normalize("NFKC", s.name).lower()), None)
    if salon:
        async for m in salon.history(limit=50):
            for a in m.attachments:
                if a.filename.lower().endswith(VIDEO_EXT):
                    return ("video." + a.filename.rsplit(".", 1)[1].lower(), await a.read()) if a.size < guild.filesize_limit - 1_000_000 else salon.jump_url
    return None

async def carte(va, style):
    try:
        photo = await va.display_avatar.replace(size=512, static_format="png", format="png").read()
    except discord.HTTPException:  # photo introuvable : la bannière part sans
        photo = None
    return await asyncio.to_thread(banniere, prenom(va.display_name, va.name), photo, style)

async def poster(salon, video, prevenir=False):
    """salon : vu par Estelle. -> True si posté ou mis à jour, False si déjà bon ou si personne n'a ce bureau."""
    async with verrou:
        ici = chez_parleur(salon)
        miens = await accueils(ici)
        try:
            d_estelle = await accueils(salon) if ici is not salon else []
        except discord.HTTPException:  # Estelle ne voit pas ce bureau : elle n'y a rien écrit
            d_estelle = []
        attendu = [NOM_IMAGE, video if isinstance(video, str) else "video." if video else EMPLACEMENT]
        if miens and not d_estelle and all(x in resume(miens[0]) for x in attendu):
            return False
        va = await proprietaire(salon)
        if not va:
            return False
        image = await carte(va, BUREAU)
        b = messages.Brouillon(ici, messages.ROUGE, (NOM_IMAGE, image), TEXTE.format(va=f"<@{va.id}>") + AVEC_VIDEO)
        if isinstance(video, str):
            b.bouton, b.lien = "VOIR MA VIDÉO", video
        else:
            b.video = video or (EMPLACEMENT, (messages.IMAGES / EMPLACEMENT).read_bytes())
        if miens:
            await miens[0].edit(view=b.message(), attachments=b.fichiers(), allowed_mentions=discord.AllowedMentions.none())
        else:
            await ici.send(view=b.message(), files=b.fichiers(), silent=not prevenir, allowed_mentions=discord.AllowedMentions(users=[va] if prevenir else False, everyone=False, roles=False))
        for m in d_estelle:  # PRIME a repris le message : celui d'Estelle part
            await m.delete()
        return True

async def commande(it):
    if not await liens.admin(it):
        return
    await it.response.defer(ephemeral=True, thinking=True)
    guild = estelle.get_guild(it.guild_id) or it.guild
    crees = await arrivee.rattraper(it.guild)
    poses, passes, refus, sans_nom = 0, 0, [], 0
    try:
        video = await ma_video(guild)
    except discord.HTTPException as ex:
        print("Vidéo d'accueil:", repr(ex))
        video = None
    for salon in [s for s in guild.channels if est_bureau(s)]:
        try:
            if await poster(salon, video):
                poses += 1
            else:
                passes += 1
        except discord.HTTPException as ex:
            print("Bureau:", salon.name, repr(ex))
            refus.append(salon.mention)
        try:  # après l'accueil : le pseudo dans l'ancien nom aide à trouver le VA
            await renommer(salon)
        except discord.HTTPException as ex:
            print("Nom du bureau:", salon.name, repr(ex))
            sans_nom += 1
    bilan = f"✅ {crees} bureaux créés, {poses} mis à jour, {passes} passés (déjà fait, ou personne dedans)."
    if not video:
        bilan += "\n🎬 Pas de vidéo trouvée : poste-la dans REGARDE-ICI-DABORD, puis refais /bureaux."
    if sans_nom:
        bilan += f"\n❌ {sans_nom} pas renommés : donne à PRIME la permission « Gérer les salons », puis refais /bureaux."
    if refus:
        bilan += f"\n❌ {len(refus)} refusés : donne à PRIME « Voir le salon », « Envoyer des messages », « Joindre des fichiers » et « Voir les anciens messages ».\n" + " ".join(refus[:40])
    if parleur and not parleur.intents.members:
        bilan += arrivee.REGLAGE
    await it.followup.send(bilan, ephemeral=True)
