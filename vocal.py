"""Estelle reste 24h/24 dans le vocal ENTRETIEN, casque et micro ouverts. Elle sort et revient toutes les heures."""
import asyncio
import discord
from discord.ext import tasks

VOCAL_ID = 1579221842302861442
PAUSE = 2  # secondes dehors, le temps que Discord enregistre la sortie

async def rejoindre(client, relancer=False):
    salon = client.get_channel(VOCAL_ID)
    if salon is None:
        return print("Vocal: salon introuvable")
    moi = salon.guild.me
    v = moi.voice
    if not relancer and v and v.channel and v.channel.id == VOCAL_ID and not v.self_mute and not v.self_deaf:
        return
    if not salon.permissions_for(moi).connect:
        return print("Vocal: il manque la permission « Se connecter »")
    if relancer and v and v.channel:
        await salon.guild.change_voice_state(channel=None)
        await asyncio.sleep(PAUSE)
    # simple présence, sans flux audio : elle n'entend rien et n'envoie rien
    await salon.guild.change_voice_state(channel=salon, self_mute=False, self_deaf=False)

def boucle(client):
    @tasks.loop(seconds=30)  # remet Estelle dans le vocal après une coupure ou une expulsion
    async def tour():
        try:
            n = tour.current_loop
            await rejoindre(client, relancer=n > 0 and n % 120 == 0)  # 120 x 30 s = 1 heure
        except Exception as ex:
            print("Vocal:", repr(ex))

    @tour.before_loop
    async def attendre():
        await client.wait_until_ready()
    return tour
