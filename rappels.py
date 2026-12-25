"""/rappels (admins) : un seul message « en direct » dans #annonce, qu'Estelle met à jour toute seule.

10 min avant : nouveau message avec @everyone. Ensuite elle modifie le même message, sans notifier : en cours, prochain, demain.
Rien à sauvegarder : l'état est écrit dans le nom de l'image du message, donc un redémarrage ne change rien.
"""
import asyncio, datetime as dt
import discord
from discord.ext import tasks
import messages

HEURES = (10, 15, 20)  # heures du Bénin ; Madagascar = +2h
BENIN = dt.timezone(dt.timedelta(hours=1))  # pas de changement d'heure là-bas
AVANT, DUREE = dt.timedelta(minutes=10), dt.timedelta(minutes=60)
SALON, MARQUE = "annonce", "estelle-direct-"
verrou = asyncio.Lock()
directs = {}  # serveur -> message en direct
faits = {}  # serveur -> dernier état posté : garantit un seul @everyone par entretien

TEXTES = {
    "rappel": """@everyone
## :or_cloche: L'ENTRETIEN DE {h}H VA COMMENCER !
:or_calendrier: **Ça commence <t:{t}:R>**
🇧🇯 **BÉNIN : {h}h**
🇲🇬 **MADAGASCAR : {m}h**
---
:or_micro: **Rejoignez le vocal maintenant : #ENTRETIEN**
:or_fleche: **Soyez présents et à l'heure !**""",
    "cours": """## :or_micro: L'ENTRETIEN DE {h}H EST EN COURS
**Ça se passe en ce moment dans #ENTRETIEN**
---
:or_calendrier: **Tu l'as raté ? Le prochain est {jour} :**
🇧🇯 **BÉNIN : {ph}h**
🇲🇬 **MADAGASCAR : {pm}h**""",
    "suite": """## :or_cloche: PROCHAIN ENTRETIEN À {h}H
:or_calendrier: **C'est aujourd'hui, <t:{t}:R>**
🇧🇯 **BÉNIN : {h}h**
🇲🇬 **MADAGASCAR : {m}h**
---
:or_micro: **Ça se passe en vocal dans #ENTRETIEN**
:or_fleche: **Prépare-toi, on t'attend !**""",
    "demain": """## :or_cloche: C'EST FINI POUR AUJOURD'HUI !
:or_diamant: **Merci à tous ceux qui sont venus**
---
:or_calendrier: **PROCHAINS ENTRETIENS, DEMAIN :**
🇧🇯 **BÉNIN : """ + " • ".join(f"{h}h" for h in HEURES) + """**
🇲🇬 **MADAGASCAR : """ + " • ".join(f"{h + 2}h" for h in HEURES) + """**
---
:or_fleche: **Soyez là demain dans #ENTRETIEN !**""",
}

def etat(maintenant):
    """-> (type, date et heure de l'entretien concerné)"""
    la = maintenant.astimezone(BENIN)
    jour = [la.replace(hour=h, minute=0, second=0, microsecond=0) for h in HEURES]
    for t in jour:
        if la < t - AVANT:
            return "suite", t
        if la < t:
            return "rappel", t
        if la < t + DUREE:
            return "cours", t
    return "demain", jour[0] + dt.timedelta(days=1)

def cle(genre, t):
    return f"{MARQUE}{genre}-{t:%Y%m%d}-{t.hour}.png"

def brouillon(salon, genre, t):
    i = HEURES.index(t.hour)
    ph = HEURES[(i + 1) % len(HEURES)]
    texte = TEXTES[genre].format(h=t.hour, m=t.hour + 2, t=int(t.timestamp()), ph=ph, pm=ph + 2, jour="aujourd'hui" if i + 1 < len(HEURES) else "demain")
    b = messages.Brouillon(salon, messages.OR, (cle(genre, t), (messages.IMAGES / f"direct_{genre}.png").read_bytes()), texte)
    if messages.trouver(salon.guild, "entretien"):
        b.bouton, b.lien = "Rejoindre le vocal", "#entretien"
    return b

def nom_image(message):
    """Nom de l'image si c'est notre message en direct, sinon None."""
    for c in message.components:
        for enfant in getattr(c, "children", ()):
            for item in getattr(enfant, "items", ()):
                if MARQUE in item.media.url:
                    return item.media.url.split("?")[0].rsplit("/", 1)[-1]

async def chercher(salon, moi):
    async for m in salon.history(limit=100):
        if m.author.id == moi.id and nom_image(m):
            return m

async def mettre_a_jour(guild, message, maintenant):
    genre, t = etat(maintenant)
    if cle(genre, t) in (nom_image(message), faits.get(guild.id)):
        return message
    b = brouillon(message.channel, genre, t)
    if genre != "rappel":
        message = await message.edit(view=b.message(), attachments=b.fichiers(), allowed_mentions=discord.AllowedMentions.none())
        faits[guild.id] = cle(genre, t)
        return message
    nouveau = await message.channel.send(view=b.message(), files=b.fichiers(), allowed_mentions=discord.AllowedMentions(everyone=True))
    faits[guild.id] = cle(genre, t)
    directs[guild.id] = nouveau  # avant d'effacer : si l'effacement rate, pas de deuxième @everyone
    try:
        await message.delete()
    except discord.HTTPException as ex:
        print("Rappels, effacement:", repr(ex))
    return nouveau

def boucle(client):
    @tasks.loop(minutes=1)
    async def tour():
        for guild in client.guilds:
            try:
                async with verrou:
                    if guild.id not in directs:  # premier tour après un démarrage
                        salon = messages.trouver(guild, SALON)
                        directs[guild.id] = await chercher(salon, guild.me) if isinstance(salon, discord.TextChannel) else None
                    if directs[guild.id]:
                        directs[guild.id] = await mettre_a_jour(guild, directs[guild.id], discord.utils.utcnow())
            except discord.NotFound:
                directs[guild.id] = None  # message supprimé à la main : on arrête
            except discord.Forbidden as ex:
                print("Rappels, permission:", guild.name, repr(ex))
                directs.setdefault(guild.id, None)
            except Exception as ex:  # réseau, Discord en panne : on réessaie dans une minute
                print("Rappels:", guild.name, repr(ex))

    @tour.before_loop
    async def attendre():
        await client.wait_until_ready()
    return tour

async def basculer(it):
    if not await messages.liens.admin(it):
        return
    await it.response.defer(ephemeral=True)
    salon = messages.trouver(it.guild, SALON)
    if not isinstance(salon, discord.TextChannel):
        return await it.followup.send("❌ Je ne trouve pas de salon « annonce » sur ce serveur.", ephemeral=True)
    p = salon.permissions_for(it.guild.me)
    manque = [nom for ok, nom in ((p.view_channel, "Voir le salon"), (p.send_messages, "Envoyer des messages"), (p.attach_files, "Joindre des fichiers"),
                                  (p.read_message_history, "Voir les anciens messages"), (p.mention_everyone, "Mentionner @everyone")) if not ok]
    if manque:
        return await it.followup.send(f"❌ Dans {salon.mention}, donne-moi : **{', '.join(manque)}**. Puis retape la commande.", ephemeral=True)
    async with verrou:
        actuel = directs.get(it.guild.id) or await chercher(salon, it.guild.me)
        if actuel:
            directs[it.guild.id] = None
            faits.pop(it.guild.id, None)
            try:
                await actuel.delete()
            except discord.NotFound:
                pass
            return await it.followup.send("🛑 Rappels arrêtés. Retape `/rappels` pour les relancer.", ephemeral=True)
        b = brouillon(salon, *etat(discord.utils.utcnow()))
        directs[it.guild.id] = await salon.send(view=b.message(), files=b.fichiers(), allowed_mentions=discord.AllowedMentions.none())
    await it.followup.send(f"✅ Rappels lancés dans {salon.mention}. Je préviens tout le monde 10 minutes avant chaque entretien.", ephemeral=True)
