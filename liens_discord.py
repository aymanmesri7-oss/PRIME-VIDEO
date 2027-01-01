"""Un VA qui poste une invitation vers un autre Discord est banni, et Ayman reçoit la preuve en privé. Estelle lit les messages, PRIME agit."""
import asyncio, io, re, time, unicodedata
import discord
from PIL import Image, ImageDraw
import arrivee
import bureau
import messages
import rangs
import subs
from carte_subs import arrondi, ecrire, large, police

SERVEURS = (rangs.SERVEUR_ID, arrivee.RECRUTEMENT_ID)
AYMAN = "arza57"
LIEN = re.compile(r"(?:discord(?:app)?\.com\s*/\s*invite|discord\.gg)\s*/\s*([\w-]+)", re.I)
recents = {}  # (serveur, membre) -> quand : dix messages d'un coup = un seul ban, un seul message privé

def chef(nom):
    nu = "".join(c for c in unicodedata.normalize("NFKD", nom).lower() if not unicodedata.combining(c))
    return bool(re.search(r"boss|manager|fondateur|owner|admin|moderateur", nu))

def protege(membre):
    """Les boss : jamais bannis par le bot."""
    d = membre.guild_permissions
    return membre.id in (membre.guild.owner_id, bureau.MANAGER_ID) or membre.name == AYMAN or d.administrator or d.manage_guild or d.ban_members or any(chef(r.name) for r in membre.roles)

def codes(m):
    """Les invitations du message, messages transférés compris."""
    textes = [m.content, *(s.content for s in getattr(m, "message_snapshots", []))]
    return list(dict.fromkeys(c for t in textes for c in LIEN.findall(t or "")))

def a_nous(estelle):
    return {g.id for b in (estelle, bureau.parleur) if b for g in b.guilds}

async def verdict(estelle, trouves):
    """-> « ban » (autre serveur), « doute » (lien mort ou illisible) ou None (c'est un de nos serveurs)"""
    avis = None
    for code in trouves[:5]:
        try:
            invite = await estelle.fetch_invite(code, with_counts=False)
        except discord.HTTPException:
            avis = "doute"
            continue
        if not invite.guild or invite.guild.id not in a_nous(estelle):
            return "ban"
    return avis

def lignes(texte, p, largeur, maxi=18):
    sorties = []
    for bloc in texte.split("\n"):
        ligne = ""
        for mot in bloc.split(" "):
            while large(mot, p) > largeur:  # un lien très long est coupé
                n = next(i for i in range(len(mot), 0, -1) if large(mot[:i], p) <= largeur)
                if ligne: sorties.append(ligne); ligne = ""
                sorties.append(mot[:n]); mot = mot[n:]
            if large(f"{ligne} {mot}".strip(), p) > largeur:
                sorties.append(ligne); ligne = mot
            else:
                ligne = f"{ligne} {mot}".strip()
        sorties.append(ligne)
    return sorties[:maxi] + ["…"] * (len(sorties) > maxi)

def lisible(t):
    """Sans les emojis et décorations que la police ne sait pas dessiner (des carrés à la place)."""
    t = unicodedata.normalize("NFKC", t)
    return "".join(c for c in t if c == "\n" or ord(c) < 0x2000 or c in "’‘“”…–—•€").strip()

def copie(nom, pseudo, photo, salon, quand, texte):
    """Le message, redessiné comme sur Discord (un bot ne peut pas faire de vraie capture d'écran)."""
    nom, salon, texte = lisible(nom) or pseudo, lisible(salon), lisible(texte)
    p, gras, petit = police("Inter-Bold", 34), police("Inter-ExtraBold", 38), police("Inter-Bold", 26)
    suite = lignes(texte, p, 860)
    im = Image.new("RGB", (1080, 210 + 50 * len(suite)), "#1a1a1e")
    d = ImageDraw.Draw(im)
    ecrire(d, 40, 44, [(f"# {salon}", "#a6a6ad")], petit)
    arrondi(im, (40, 90, 130, 180), 45, "#e0142f")
    if photo:
        rond = Image.open(io.BytesIO(photo)).convert("RGBA").resize((90, 90), Image.Resampling.LANCZOS)
        fond = Image.new("RGBA", rond.size, "#2a2a30"); fond.alpha_composite(rond)
        arrondi(im, (40, 90, 130, 180), 45, fond.convert("RGB"))
    x = ecrire(d, 158, 112, [(nom[:24], "#ffffff")], gras)
    ecrire(d, x + 18, 114, [(f"@{pseudo[:20]}  {quand}", "#a6a6ad")], petit)
    for i, ligne in enumerate(suite):
        ecrire(d, 158, 166 + 50 * i, [(ligne, "#dfe0e2")], p)
    sortie = io.BytesIO(); im.save(sortie, "WEBP", quality=92)
    return sortie.getvalue()

async def prevenir(guild, b):
    """En privé à Ayman, sinon dans le salon des admins."""
    ayman = discord.utils.get(guild.members, name=AYMAN) or guild.owner
    try:
        return await ayman.send(view=b.message(), files=b.fichiers())
    except (discord.HTTPException, AttributeError) as ex:
        print("Message privé à Ayman:", repr(ex))
    if salon := messages.trouver(guild, arrivee.liens.SALON):
        await salon.send(view=b.message(), files=b.fichiers(), allowed_mentions=discord.AllowedMentions.none())

async def verifier(estelle, m):
    if not m.guild or m.guild.id not in SERVEURS or m.author.bot or m.webhook_id or not (trouves := codes(m)) or not bureau.parleur:
        return
    guild = bureau.parleur.get_guild(m.guild.id)
    membre = guild and (guild.get_member(m.author.id) or await guild.fetch_member(m.author.id))
    if not membre or protege(membre) or not (avis := await verdict(estelle, trouves)):
        return
    salon = guild.get_channel_or_thread(m.channel.id)
    try:
        await salon.get_partial_message(m.id).delete()
    except (discord.HTTPException, AttributeError) as ex:
        print("Lien pas supprimé:", repr(ex))
    cle = guild.id, membre.id
    if time.monotonic() - recents.get(cle, -1e9) < 60:
        return
    recents[cle] = time.monotonic()
    texte = "\n".join(t for t in [m.content, *(s.content for s in getattr(m, "message_snapshots", []))] if t)
    try:
        photo = await membre.display_avatar.replace(size=128, static_format="png", format="png").read()
    except discord.HTTPException:
        photo = None
    image = await asyncio.to_thread(copie, membre.display_name, membre.name, photo, m.channel.name, f"{m.created_at.astimezone(subs.PARIS):%d/%m à %H:%M}", texte)
    titre, fait = "LIEN DISCORD SUPPRIMÉ", "Le lien ne marche pas ou est expiré : **message supprimé, pas de ban**. À toi de voir."
    if avis == "ban":
        try:
            await guild.ban(membre, reason="Lien vers un autre Discord", delete_message_seconds=3600)
            titre, fait = "MEMBRE BANNI", "Je l'ai **banni** et j'ai supprimé ses messages de la dernière heure."
        except discord.HTTPException as ex:
            titre, fait = "BAN IMPOSSIBLE", f"Je n'ai **pas réussi à le bannir** ({ex.status}). Mets le rôle de PRIME tout en haut, avec « Bannir des membres »."
    print("Lien Discord:", guild.name, membre.name, avis, titre)
    await prevenir(guild, messages.Brouillon(salon or guild.text_channels[0], messages.ROUGE, ("preuve.webp", image), f"## :prime_attention: {titre}\n**Qui :** {membre.mention} (`{membre.name}`)\n**Serveur :** {guild.name}\n**Raison :** il a posté un lien vers un autre Discord.\n{fait}"))

async def sans_everyone(guild):
    """Seuls les boss peuvent faire @everyone : le droit est retiré à tous les autres rôles et dans tous les salons."""
    boss = lambda r: r.permissions.administrator or (r.managed and not r.is_premium_subscriber()) or chef(r.name)  # « Server Booster » est un rôle de membre
    moi = guild.me.guild_permissions
    print("Droits de PRIME:", guild.name, "| bannir", moi.ban_members, "| rôles", moi.manage_roles, "| messages", moi.manage_messages, "| rendre muet", moi.moderate_members, "| mon rôle", guild.me.top_role.position, "sur", len(guild.roles) - 1)
    for r in guild.roles:
        retire = not boss(r) and r.permissions.mention_everyone
        if retire:
            droits = discord.Permissions(r.permissions.value); droits.mention_everyone = False
            try:
                await r.edit(permissions=droits, reason="Pas de @everyone pour les VA")
            except discord.HTTPException as ex:
                print("@everyone pas retiré:", guild.name, r.name, repr(ex))
                await arrivee.alerter(guild, f"❌ Je n'arrive pas à retirer @everyone au rôle {r.name}. Mets le rôle de PRIME au-dessus.")
        print("Rôle:", guild.name, "|", r.name, "| boss", boss(r), "| @everyone", "RETIRÉ" if retire else r.permissions.mention_everyone)
    for s in guild.channels:
        for cible, droit in list(s.overwrites.items()):
            if droit.mention_everyone and not (isinstance(cible, discord.Role) and boss(cible)) and not (isinstance(cible, discord.Member) and (cible.bot or protege(cible))):
                droit.mention_everyone = None
                try:
                    await s.set_permissions(cible, overwrite=droit, reason="Pas de @everyone pour les VA")
                    print("@everyone retiré:", guild.name, s.name, cible)
                except discord.HTTPException as ex:
                    print("@everyone pas retiré:", guild.name, s.name, cible, repr(ex))
