"""Quelqu'un spamme : PRIME le rend muet 1 heure, efface son spam et envoie la preuve à Ayman. Estelle lit les messages, PRIME agit."""
import asyncio, time
from collections import deque
from datetime import timedelta
import discord
import bureau
import messages
import subs
from liens_discord import SERVEURS, copie, prevenir, protege

RAFALE = (6, 5)  # 6 messages en 5 secondes
REPETE = (5, 30)  # 5 fois le même message en 30 secondes
MUET = timedelta(hours=1)
derniers = {}  # (serveur, membre) -> ses messages récents [(quand, message)]
punis = {}  # (serveur, membre) -> quand : un seul message privé par spam

def est_spam(suite, maintenant):
    """suite : [(quand, message)], le dernier à la fin."""
    if sum(maintenant - q <= RAFALE[1] for q, _ in suite) >= RAFALE[0]:
        return True
    texte = suite[-1][1].content.strip().lower()
    return bool(texte) and sum(maintenant - q <= REPETE[1] and m.content.strip().lower() == texte for q, m in suite) >= REPETE[0]

async def effacer(guild, m):
    try:
        await guild.get_channel_or_thread(m.channel.id).get_partial_message(m.id).delete()
    except (discord.HTTPException, AttributeError) as ex:
        print("Spam pas supprimé:", repr(ex))

async def verifier(m):
    if not m.guild or m.guild.id not in SERVEURS or m.author.bot or m.webhook_id or m.is_system() or not bureau.parleur:
        return
    guild, cle, maintenant = bureau.parleur.get_guild(m.guild.id), (m.guild.id, m.author.id), time.monotonic()
    if not guild:
        return
    if maintenant - punis.get(cle, -1e9) < 20:  # ses derniers messages arrivent encore
        return await effacer(guild, m)
    for vieux in [k for k, s in derniers.items() if maintenant - s[-1][0] > REPETE[1]]:
        del derniers[vieux]
    suite = derniers.setdefault(cle, deque(maxlen=20))
    suite.append((maintenant, m))
    if not est_spam(suite, maintenant):
        return
    membre = guild.get_member(m.author.id) or await guild.fetch_member(m.author.id)
    if protege(membre) or maintenant - punis.get(cle, -1e9) < 20:
        return
    punis[cle] = maintenant
    spam = [x for q, x in derniers.pop(cle, suite) if maintenant - q <= REPETE[1]]
    titre, fait = "SPAM : MEMBRE MUET", "Je l'ai rendu **muet pendant 1 heure** et j'ai effacé son spam."
    try:
        await membre.timeout(MUET, reason="Spam")
    except discord.HTTPException as ex:
        titre, fait = "SPAM : JE N'AI PAS PU LE RENDRE MUET", f"J'ai effacé son spam, mais il peut encore écrire ({ex.status}). Mets le rôle de PRIME tout en haut, avec « Exclure temporairement des membres »."
    await asyncio.gather(*(effacer(guild, x) for x in spam))
    try:
        photo = await membre.display_avatar.replace(size=128, static_format="png", format="png").read()
    except discord.HTTPException:
        photo = None
    texte = "\n".join(x.content or "(image ou fichier)" for x in spam)
    image = await asyncio.to_thread(copie, membre.display_name, membre.name, photo, m.channel.name, f"{m.created_at.astimezone(subs.PARIS):%d/%m à %H:%M}", texte)
    print("Spam:", guild.name, membre.name, len(spam), "messages |", titre)
    salon = guild.get_channel_or_thread(m.channel.id) or guild.text_channels[0]
    await prevenir(guild, messages.Brouillon(salon, messages.ROUGE, ("preuve.webp", image), f"## :prime_attention: {titre}\n**Qui :** {membre.mention} (`{membre.name}`)\n**Serveur :** {guild.name}\n**Raison :** il a envoyé {len(spam)} messages d'un coup.\n{fait}"))
