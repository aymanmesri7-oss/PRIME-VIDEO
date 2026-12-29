"""PRIME accueille les VA sur PRIME | INSTAGRAM : rôle, bureau 🏠, message dans « bienvenue ». Il supprime le bureau de ceux qui partent."""
import asyncio, datetime, io, re, unicodedata
import discord
import bureau
import invitation
import liens
import messages
import rangs

PAR_CATEGORIE = 20
CATEGORIE = "◆── 🏠 BUREAUX ──◆"  # créée seulement si aucun bureau n'existe encore
IMAGE = "arrivee.webp"
VIDEO = "emplacement.mp4"  # vidéo noire en attendant celle d'Ayman : « descends tout en bas, ton bureau est là »
TEXTE = """## :prime_trophee: BIENVENUE {va}
{invite}**On te souhaite la bienvenue chez PRIME INSTAGRAM !**
---
:prime_video: **Regarde cette vidéo.**
:prime_fleche: Ensuite, descends **tout en bas du serveur** : c'est ton bureau{bureau}
Là-bas, **tout est expliqué**."""
TEXTE_PRIVE = """## :prime_trophee: BIENVENUE {va}
**On te souhaite la bienvenue chez PRIME INSTAGRAM !**
---
:prime_fleche: Ton **bureau** est prêt, **tout en bas du serveur**.
Là-bas, **tout est expliqué**. Et dis-nous **qui t'a invité** !"""
REGLAGE = "\n⚠️ PRIME ne voit pas les nouveaux arriver. Sur discord.com/developers : ouvre PRIME, puis Bot, active « Server Members Intent », et relance le service sur Railway."
RECRUTEMENT_ID = 1578470902432010392  # PRIME | RECRUTEMENT : pas de bureau, juste la bienvenue
TEXTE_RECRUE = """## :or_diamant: BIENVENUE {va}
**Tu es à un entretien de rejoindre l'équipe PRIME !**
---
### :or_micro: TON ENTRETIEN
C'est **une simple discussion en vocal** avec nous. On t'explique le travail, tu poses tes questions.
**Pas de stress : viens comme tu es, à l'heure et motivé.**

🇧🇯 **14h • 19h**
🇲🇬 **16h • 21h**
:or_fleche: Choisis ton heure et entre ici : #ENTRETIEN
---
### :or_piece: ET APRÈS ?
**Jusqu'à 1 $ par sub**, payé toutes les 2 semaines : #grille-de-paie-va
**Plus tu bosses, plus tu gagnes. À toi de jouer !**
---
:or_fleche: **Tout est expliqué dans cette vidéo :**"""
verrou = asyncio.Lock()  # deux arrivées en même temps : un bureau chacun

def bureau_de(guild, id_va):
    """On reconnaît un bureau à ses accès : deux VA peuvent avoir le même prénom."""
    return next((s for s in guild.text_channels if s.name.startswith(("🏠", "📸")) and any(c.id == id_va for c in s.overwrites)), None)

def role_va(guild):
    """Le rôle VA simple : le plus bas, jamais un rôle admin ni celui d'un bot (« Manager VA » existe peut-être aussi)."""
    noms = [r for r in guild.roles if not r.managed and not r.permissions.administrator and re.search(r"(?<![A-Z])VAS?(?![A-Z])", unicodedata.normalize("NFKC", r.name).upper())]
    return min(noms, key=lambda r: r.position, default=None)

async def categorie(guild):
    """La première catégorie de bureaux qui a de la place, sinon une nouvelle."""
    deja = []
    for s in sorted(guild.text_channels, key=lambda s: s.position):
        if s.name.startswith(("🏠", "📸")) and s.category and s.category not in deja:
            deja.append(s.category)
    if not deja:  # plus aucun bureau : la catégorie vide ressert
        deja = [c for c in guild.categories if "BUREAU" in unicodedata.normalize("NFKC", c.name).upper()]
    for c in deja:
        if len(c.channels) < PAR_CATEGORIE:
            return c
    if not deja:
        return await guild.create_category(CATEGORIE)
    return await guild.create_category(f"{deja[0].name} {len(deja) + 1}"[:100])

async def creer(va):
    """-> (bureau, nouveau). va et bureau sont vus par PRIME."""
    async with verrou:
        guild = va.guild
        if salon := bureau_de(guild, va.id):
            return salon, False
        voir = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True)
        acces = {guild.default_role: discord.PermissionOverwrite(view_channel=False), va: voir, guild.me: voir}
        try:
            acces[await guild.fetch_member(bureau.MANAGER_ID)] = voir
        except discord.HTTPException:
            pass
        return await guild.create_text_channel(bureau.nom_bureau(va), category=await categorie(guild), overwrites=acces), True

async def alerter(guild, texte):
    """Un souci se dit dans le salon des admins, pas seulement dans les logs."""
    print("Arrivée:", texte)
    if salon := messages.trouver(guild, liens.SALON):
        try:
            await salon.send(texte, allowed_mentions=discord.AllowedMentions.none())
        except discord.HTTPException:
            pass

def role_attente(guild):
    """Le rôle « en attente » de PRIME | RECRUTEMENT, quels que soient la police, les accents et les emojis."""
    nu = lambda nom: re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", nom).lower())
    return next((r for r in guild.roles if not r.managed and not r.permissions.administrator and "attente" in nu(r.name)), None)

async def donner(membre, role, nom):
    """Donne ce rôle s'il ne l'a pas. -> True s'il l'a à la fin"""
    guild = membre.guild
    if not role:
        await alerter(guild, f"❌ Pas de rôle « {nom} » trouvé pour {membre.mention}.")
        return False
    if any(r.id == role.id for r in membre.roles):
        return True
    try:
        await membre.add_roles(role)
        return True
    except discord.HTTPException as ex:
        await alerter(guild, f"❌ Rôle {role.name} pas donné à {membre.mention} ({ex}). Donne à PRIME « Gérer les rôles » et mets son rôle au-dessus de {role.name}.")
        return False

async def accueillir(va, annoncer=True):
    """-> True si le bureau vient d'être créé."""
    if va.bot or va.guild.id != rangs.SERVEUR_ID:
        return False
    guild, salon, nouveau = va.guild, None, False
    await donner(va, role_va(guild), "VA")  # d'abord le rôle, ensuite le bureau
    try:
        salon, nouveau = await creer(va)
    except discord.HTTPException as ex:
        await alerter(guild, f"❌ Bureau de {va.mention} pas créé ({ex}). Donne à PRIME la permission « Gérer les salons », puis tape /bureaux.")
    vu = bureau.estelle.get_guild(guild.id) if bureau.estelle else None
    if nouveau:
        try:
            await bureau.poster(salon, await bureau.ma_video(vu) if vu else None, prevenir=True)
        except discord.HTTPException as ex:
            await alerter(guild, f"❌ Message d'accueil pas envoyé dans {salon.mention} ({ex}). Tape /bureaux pour réessayer.")
    if annoncer:  # la bienvenue part à chaque arrivée, même s'il ne dit jamais qui l'a invité
        try:
            await souhaiter(va, None)
        except discord.HTTPException as ex:
            await alerter(guild, f"❌ Bienvenue de {va.mention} pas envoyée ({ex}). PRIME doit pouvoir écrire dans « bienvenue ».")
        try:
            await invitation.demander(vu, va, salon)
        except discord.HTTPException as ex:
            await alerter(guild, f"❌ La question « qui t'a invité » n'est pas partie dans le bureau de {va.mention} ({ex}).")
        prive = await en_prive(va, await message_prive(va, salon or guild.text_channels[0], bool(salon)))
        print(f"Arrivée sur Instagram: {va.name} | bureau {bool(salon)} | privé {prive}")
    return nouveau

async def message_recrue(va, place):
    image = await bureau.carte(va, bureau.RECRUE)
    b = messages.Brouillon(place, messages.OR, ("bienvenue.webp", image), TEXTE_RECRUE.format(va=va.mention))
    b.video = ("bienvenue_v3.mp4", (messages.IMAGES / "bienvenue_v3.mp4").read_bytes())
    return b

async def message_equipe(va, place, parrain):
    """Sur PRIME | INSTAGRAM, une fois qu'il a dit qui l'a invité."""
    image = await bureau.carte(va, bureau.ARRIVEE)
    invite = f"Tu as été invité par {parrain.mention}.\n" if parrain else ""
    son_bureau = bureau_de(va.guild, va.id)
    b = messages.Brouillon(place, messages.ROUGE, (IMAGE, image), TEXTE.format(va=va.mention, invite=invite, bureau=f" {son_bureau.mention}" if son_bureau else "."))
    b.video = (VIDEO, (messages.IMAGES / VIDEO).read_bytes())
    return b

async def message_prive(va, salon, a_un_bureau):
    """La bienvenue de PRIME | INSTAGRAM en message privé, avec un bouton vers son bureau."""
    b = messages.Brouillon(salon, messages.ROUGE, (IMAGE, await bureau.carte(va, bureau.ARRIVEE)), TEXTE_PRIVE.format(va=va.mention))
    if a_un_bureau:
        b.bouton, b.lien = "OUVRIR MON BUREAU", salon.jump_url
    return b

def chez_prime(guild):
    return (bureau.parleur and bureau.parleur.get_guild(guild.id)) or guild

async def sa_bienvenue(va):
    """Le dernier message de bienvenue de ce VA, ou None. Discord sert de mémoire : le bot redémarre souvent."""
    guild = chez_prime(va.guild)
    async for m in messages.trouver(guild, "bienvenue").history(limit=1000):
        if m.author.id == guild.me.id and f"BIENVENUE <@{va.id}>" in bureau.resume(m):
            return m

async def en_prive(va, b):
    """La bienvenue en message privé. -> False si ses MP sont fermés"""
    try:
        await va.send(view=b.message(), files=b.fichiers())
        return True
    except discord.HTTPException as ex:
        print("Bienvenue en privé:", va.id, repr(ex))
        return False

def general(guild):
    """Le salon « général », quels que soient les accents et les emojis autour."""
    nu = lambda nom: unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()
    return next((s for s in guild.text_channels if "general" in nu(s.name)), None)

async def souhaiter(va, parrain, ancien=None):
    """PRIME poste la bienvenue sur PRIME | INSTAGRAM, ou ajoute le parrain sur l'ancienne. -> salon"""
    guild = chez_prime(va.guild)
    place = messages.trouver(guild, "bienvenue")
    b = await message_equipe(guild.get_member(va.id) or va, place, parrain)
    if ancien:
        await ancien.edit(view=b.message(), attachments=b.fichiers(), allowed_mentions=discord.AllowedMentions.none())
    else:
        await place.send(view=b.message(), files=b.fichiers(), allowed_mentions=discord.AllowedMentions(users=[va], everyone=False, roles=False))
    return place

async def commande(it, membre):
    """/bienvenue : envoie pour de vrai la bienvenue d'un membre, visible par tout le monde."""
    if not await liens.admin(it):
        return
    await it.response.defer(ephemeral=True, thinking=True)
    if it.guild_id == RECRUTEMENT_ID:
        place, prive = await bienvenue(membre)
        suite = "\n" + ("✅ Envoyé en privé." if prive else f"❌ Pas envoyé en privé : {membre.mention} n'accepte pas les messages privés de ce serveur.")
        ou = "général"
    else:
        suite, ou, place = "", "bienvenue", None
        if it.guild_id == rangs.SERVEUR_ID:
            try:
                place = await souhaiter(membre, None)
            except discord.HTTPException as ex:
                print("Bienvenue:", repr(ex))
    await it.followup.send((f"✅ Envoyé : {place.mention}" if place else f"❌ Pas envoyé dans le salon. PRIME doit pouvoir écrire dans « {ou} ».") + suite, ephemeral=True)

async def bienvenue(va):
    """Un nouveau sur PRIME | RECRUTEMENT : sa bannière dorée et la vidéo, dans « général » et en privé. L'un part même si l'autre échoue. -> (salon ou None, privé reçu)"""
    if va.bot:
        return None, False
    place = general(va.guild)
    b = await message_recrue(va, place or va)  # le salon ne sert qu'à retrouver les emojis et les liens du serveur
    if place:
        try:
            await place.send(view=b.message(), files=b.fichiers(), allowed_mentions=discord.AllowedMentions(users=[va], everyone=False, roles=False))
        except discord.HTTPException as ex:
            print("Bienvenue:", repr(ex))
            place = None
    else:
        print("Bienvenue: salon « général » introuvable")
    return place, await en_prive(va, b)

async def recrue(va):
    """Une arrivée sur PRIME | RECRUTEMENT : le rôle « en attente », puis la bienvenue."""
    if not va.bot:
        traites.add((va.id, va.joined_at))
        role = await donner(va, role_attente(va.guild), "en attente")
        place, prive = await bienvenue(va)
        print(f"Arrivée sur Recrutement: {va.name} | rôle {role} | général {bool(place)} | privé {prive}")

traites = set()  # {(membre, arrivé quand)} : une seule bienvenue par arrivée
FENETRE = datetime.timedelta(hours=3)

async def oublies(prime):
    """Filet de sécurité : si Discord n'a pas signalé une arrivée récente au bot, il l'accueille quand même."""
    maintenant = discord.utils.utcnow()
    for sid in (RECRUTEMENT_ID, rangs.SERVEUR_ID):
        if not (guild := prime.get_guild(sid)):
            continue
        for va in [m async for m in guild.fetch_members(limit=None)]:  # la vraie liste de Discord, pas celle en mémoire
            if va.bot or not va.joined_at or (va.id, va.joined_at) in traites or not datetime.timedelta(seconds=45) < maintenant - va.joined_at < FENETRE:
                continue
            traites.add((va.id, va.joined_at))
            if sid == rangs.SERVEUR_ID:
                fait = va.guild_permissions.administrator or bureau_de(guild, va.id)
            else:
                place = general(guild)
                fait = place and any([m.author.id == prime.user.id and va.mention in str([c.to_dict() for c in m.components]) async for m in place.history(limit=200, after=va.joined_at)])
            print(f"Arrivée vérifiée: {va.name} sur {guild.name}, {va.joined_at:%H:%M:%S} UTC, déjà accueilli : {bool(fait)}")
            if not fait:
                await (recrue if sid == RECRUTEMENT_ID else accueillir)(va)

async def rattraper(guild):
    """/bureaux : crée le bureau des VA qui n'en ont pas. -> nombre créé"""
    guild = bureau.parleur.get_guild(guild.id) if bureau.parleur else None
    role = guild and role_va(guild)
    if not role or guild.id != rangs.SERVEUR_ID:
        return 0
    return sum([await accueillir(va, annoncer=False) for va in list(role.members) if not va.guild_permissions.administrator])

async def depart(guild, id_va):
    """Le VA est parti : son bureau aussi. Un bureau avec un autre humain dedans (hors MZ) reste."""
    if guild.id != rangs.SERVEUR_ID or id_va == bureau.MANAGER_ID or not (salon := bureau_de(guild, id_va)):
        return
    for cible in salon.overwrites:
        if isinstance(cible, discord.Role) or getattr(cible, "type", None) is discord.Role or cible.id in (id_va, bureau.MANAGER_ID):
            continue
        m = guild.get_member(cible.id)
        if not m or not m.bot:
            return
    try:
        await salon.delete(reason="Le VA a quitté le serveur")
    except discord.HTTPException as ex:
        await alerter(guild, f"❌ {salon.mention} pas supprimé alors que son VA est parti ({ex}).")
