"""Parcours d'un nouveau VA dans son bureau : vidéo, compte, lien. C'est PRIME qui parle (les vidéos ont la voix d'Ayman).
Estelle lui sert d'yeux : elle seule a le droit de lire les messages et les fichiers des autres.
Pour l'instant c'est une DÉMO : /demo_parcours joue la conversation dans le salon, avec un faux lien."""
import asyncio, io, re, unicodedata
import discord
from discord import ui
import bureau
import liens
import messages

INSTA = re.compile(r"(?:https?://)?(?:www\.)?instagram\.com/[\w.]+", re.I)
DEMO = "-# 🧪 Démo"  # sert aussi à reconnaître les messages du parcours
LIEN_DEMO = "https://heyyybio.com/exemple"
VIDEO_EXT = (".mp4", ".mov", ".m4v", ".webm")
SUITE = {"parcours:vu": "CRÉE TON COMPTE", "parcours:pret": "ENVOIE TON COMPTE", "parcours:valider": "COMPTE VALIDÉ"}  # bouton -> titre du message suivant
estelle = parleur = None  # les deux bots, donnés par main.py ; parleur = PRIME, ou Estelle s'il est éteint
verrou = asyncio.Lock()  # double clic : un seul message

def salon_nomme(guild, bout):
    """Trouve aussi les noms en lettres stylées (𝐑𝐄𝐆𝐀𝐑𝐃𝐄-𝐈𝐂𝐈)."""
    return next((s for s in guild.text_channels if bout in unicodedata.normalize("NFKC", s.name).lower()), None)

def bouton(texte, action):
    return ui.Button(label=texte, style=discord.ButtonStyle.danger, custom_id=f"parcours:{action}")

def ouvrir(texte, salon):
    return ui.Button(label=texte, url=salon.jump_url)

async def dire(salon, *blocs, boutons=(), fichiers=(), va=None):
    """Un message dans un cadre rouge. blocs : textes, « --- » pour un trait, ou (nom d'image,)."""
    c = ui.Container(accent_colour=messages.ROUGE)
    for b in blocs:
        if isinstance(b, tuple):
            c.add_item(ui.MediaGallery(discord.MediaGalleryItem(f"attachment://{b[0]}")))
        else:
            c.add_item(ui.Separator() if b == "---" else ui.TextDisplay(messages.emojis(salon.guild, b)))
    if boutons := [b for b in boutons if b]:
        c.add_item(ui.ActionRow(*boutons))
    c.add_item(ui.TextDisplay(DEMO))
    await salon.send(view=ui.LayoutView(timeout=None).add_item(c), files=list(fichiers), allowed_mentions=discord.AllowedMentions(users=[va] if va else False, everyone=False, roles=False))

def image(nom):
    return discord.File(messages.IMAGES / nom, nom)

async def ma_video(guild):
    """La dernière vidéo postée dans REGARDE-ICI-DABORD. -> (fichier, salon) ; fichier vide si absente ou trop lourde."""
    guild = estelle.get_guild(guild.id) or guild
    salon = salon_nomme(guild, "regarde-ici")
    if salon:
        async for m in salon.history(limit=50):
            for a in m.attachments:
                if a.filename.lower().endswith(VIDEO_EXT):
                    if a.size < guild.filesize_limit:
                        return await a.to_file(filename="video." + a.filename.rsplit(".", 1)[1].lower()), salon
                    return None, salon
    return None, salon

async def accueil(salon, va):
    try:
        photo = await va.display_avatar.replace(size=512, format="png", static_format="png").read()
    except discord.HTTPException:
        photo = None
    banniere = await asyncio.to_thread(bureau.banniere, bureau.prenom(va.display_name, va.name), photo)
    try:
        video, ou = await ma_video(salon.guild)
    except discord.HTTPException:
        video, ou = None, None
    video = video or image("etape_video.webp")
    await dire(salon, (bureau.NOM_IMAGE,), f"## :prime_trophee: FÉLICITATIONS {va.mention}\n**Bienvenue chez PRIME Agency !**", "---",
               "### :prime_un: REGARDE CETTE VIDÉO\n**Tout ce que tu dois faire est dedans.**", (video.filename,),
               boutons=(ouvrir("OUVRIR LE SALON", ou) if ou else None, bouton("C'EST REGARDÉ", "vu")),
               fichiers=(discord.File(io.BytesIO(banniere), bureau.NOM_IMAGE), video), va=va)

async def deja(salon, titre):
    """Le message suivant est-il déjà posté ? On s'arrête au dernier accueil : la démo peut être rejouée."""
    async for m in salon.history(limit=60):
        contenu = str([c.to_dict() for c in m.components]) if m.author.id == salon.guild.me.id else ""
        if DEMO not in contenu:
            continue
        if titre in contenu:
            return True
        if "FÉLICITATIONS" in contenu:
            break
    return False

async def clic(it):
    """Reçoit tous les boutons du parcours (marche encore après un redémarrage)."""
    action = (it.data or {}).get("custom_id", "") if it.type is discord.InteractionType.component else ""
    if action == "parcours:copier":
        return await it.response.send_message(LIEN_DEMO, ephemeral=True, suppress_embeds=True)
    if action not in SUITE or (action == "parcours:valider" and not await liens.admin(it)):
        return
    await it.response.defer()
    salon = it.channel
    async with verrou:
        if await deja(salon, SUITE[action]):
            return await it.followup.send("C'est déjà fait, regarde juste en dessous 👇", ephemeral=True)
        if action == "parcours:vu":
            tuto = salon_nomme(it.guild, "créer-un-compte")
            await dire(salon, "## :prime_deux: CRÉE TON COMPTE\n**Suis le tuto, étape par étape.**", ("etape_compte.webp",),
                       boutons=(ouvrir("OUVRIR LE TUTO", tuto) if tuto else None, bouton("MON COMPTE EST PRÊT", "pret")), fichiers=(image("etape_compte.webp"),))
        elif action == "parcours:pret":
            await dire(salon, "## :prime_trois: ENVOIE TON COMPTE\n**Colle le lien de ton compte Instagram ici.**\nExemple : `instagram.com/ton.compte`")
        else:
            await dire(salon, "## :prime_valide: COMPTE VALIDÉ !\n**Voici ton lien. Chaque sub qui passe par lui compte pour toi.**", f"```{LIEN_DEMO}```",
                       boutons=(bouton("COPIER MON LIEN", "copier"),))

async def on_interaction(it):
    await clic(it)

async def message(m):
    """Le VA colle son compte : Estelle le voit, PRIME répond, l'équipe valide."""
    if m.author.bot or not m.guild or not INSTA.search(m.content):
        return
    salon = parleur.get_channel(m.channel.id)
    if not salon:  # PRIME n'a pas accès à ce salon
        return
    async with verrou:
        if not await deja(salon, "ENVOIE TON COMPTE") or await deja(salon, "COMPTE REÇU"):
            return
        await dire(salon, "## :prime_chrono: COMPTE REÇU\n**On le vérifie, ton lien arrive.**", boutons=(bouton("VALIDER (ÉQUIPE)", "valider"),))

async def commande(it):
    if not await liens.admin(it):
        return
    await it.response.defer(ephemeral=True, thinking=True)
    try:
        await accueil(it.channel, it.user)
    except discord.HTTPException as ex:
        print("Parcours:", repr(ex))
        return await it.followup.send("❌ Discord a refusé. Donne-moi « Voir le salon », « Envoyer des messages », « Joindre des fichiers » et « Voir les anciens messages ».", ephemeral=True)
    await it.followup.send("✅ C'est parti. Joue le VA : appuie sur les boutons, puis colle un lien Instagram.", ephemeral=True)
