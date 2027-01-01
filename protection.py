"""Anti-DM : les membres ne peuvent pas s'écrire en privé (sauf amis, admins et bots). Discord limite la pause à 24 h, PRIME la renouvelle."""
from datetime import timedelta
import discord
from discord.ext import tasks
import arrivee
import rangs

DUREE = timedelta(hours=23, minutes=30)
averti = set()  # un seul message aux admins par serveur

async def tenir(prime):
    maintenant = discord.utils.utcnow()
    for sid in (rangs.SERVEUR_ID, arrivee.RECRUTEMENT_ID):
        guild = prime.get_guild(sid)
        if not guild or (guild.dms_paused_until and guild.dms_paused_until - maintenant > DUREE / 2):
            continue
        try:
            await guild.edit(dms_disabled_until=maintenant + DUREE)
            print("Messages privés bloqués:", guild.name)
            averti.discard(sid)
        except Exception as ex:  # une panne sur un serveur ne laisse pas l'autre ouvert
            print("Messages privés pas bloqués:", guild.name, repr(ex))
            if sid not in averti:
                averti.add(sid)
                await arrivee.alerter(guild, "❌ Je n'arrive pas à bloquer les messages privés entre membres. Donne à PRIME la permission « Gérer le serveur ».")

@tasks.loop(minutes=15)
async def boucle(prime):
    await tenir(prime)
