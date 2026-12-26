"""Estelle reste 24h/24 dans le vocal ENTRETIEN, micro ouvert. Casque coupé dès que quelqu'un est là, ouvert quand elle est seule.
Toutes les heures elle sort et revient, sauf s'il y a quelqu'un (le bruit gênerait un entretien)."""
import asyncio
import discord
from discord.ext import tasks

VOCAL_ID = 1579221842302861442
PAUSE = 2  # secondes dehors, le temps que Discord enregistre la sortie

verrou = asyncio.Lock()

def quelqu_un(salon):
    """Un humain dans le vocal ? voice_states marche même si le membre n'est pas en mémoire."""
    return any(not ((m := salon.guild.get_member(i)) and m.bot) for i in salon.voice_states)

async def rejoindre(client, relancer=False):
    async with verrou:
        await _rejoindre(client, relancer)

async def _rejoindre(client, relancer):
    salon = client.get_channel(VOCAL_ID)
    if salon is None:
        return print("Vocal: salon introuvable")
    moi = salon.guild.me
    casque_coupe = quelqu_un(salon)
    relancer = relancer and not casque_coupe
    v = moi.voice
    if not relancer and v and v.channel and v.channel.id == VOCAL_ID and not v.self_mute and v.self_deaf == casque_coupe:
        return
    if not salon.permissions_for(moi).connect:
        return print("Vocal: il manque la permission « Se connecter »")
    if relancer and v and v.channel:
        await salon.guild.change_voice_state(channel=None)
        await asyncio.sleep(PAUSE)
        casque_coupe = quelqu_un(salon)
    # simple présence, sans flux audio : elle n'entend rien et n'envoie rien
    await salon.guild.change_voice_state(channel=salon, self_mute=False, self_deaf=casque_coupe)

async def mouvement(client, avant, apres):
    """Quelqu'un entre ou sort du vocal : réaction immédiate."""
    if avant.channel != apres.channel and VOCAL_ID in {getattr(avant.channel, "id", 0), getattr(apres.channel, "id", 0)}:
        try:
            await rejoindre(client)
        except Exception as ex:
            print("Vocal:", repr(ex))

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
