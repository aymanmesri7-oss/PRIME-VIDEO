"""Estelle reste 24h/24 dans le vocal ENTRETIEN, casque coupé, micro ouvert."""
import discord
from discord.ext import tasks

VOCAL_ID = 1579221842302861442

async def rejoindre(client):
    salon = client.get_channel(VOCAL_ID)
    if salon is None:
        return print("Vocal: salon introuvable")
    moi = salon.guild.me
    v = moi.voice
    if v and v.channel and v.channel.id == VOCAL_ID and not v.self_mute and v.self_deaf:
        return
    if not salon.permissions_for(moi).connect:
        return print("Vocal: il manque la permission « Se connecter »")
    # simple présence, sans flux audio : elle n'entend rien et n'envoie rien
    await salon.guild.change_voice_state(channel=salon, self_mute=False, self_deaf=True)

def boucle(client):
    @tasks.loop(seconds=30)  # remet Estelle dans le vocal après une coupure ou une expulsion
    async def tour():
        try:
            await rejoindre(client)
        except Exception as ex:
            print("Vocal:", repr(ex))

    @tour.before_loop
    async def attendre():
        await client.wait_until_ready()
    return tour
