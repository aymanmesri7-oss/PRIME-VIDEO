"""Le bot radio : Trace FM Côte d'Ivoire dans le vocal SKYROCK de PRIME | INSTAGRAM.
Il s'allume seulement si RADIO_TOKEN est sur Railway. Vocal vide : pas de son, pour ne pas payer d'internet pour rien."""
import asyncio
import aiohttp
import discord
import imageio_ffmpeg
from discord.ext import tasks
import rangs

VOCAL = "skyrock"
RADIO = "Trace FM"
ANNUAIRE = "https://all.api.radio-browser.info/json/stations/search"
RECONNEXION = "-nostdin -reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5 -rw_timeout 15000000"

async def adresse():
    """Trace FM ne publie pas l'adresse de son direct : l'annuaire donne celle qui marche en ce moment."""
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15), headers={"User-Agent": "PRIME-radio/1.0"}) as s:
        async with s.get(ANNUAIRE, params={"name": RADIO, "countrycode": "CI", "hidebroken": "true", "order": "votes", "reverse": "true", "limit": "1"}) as r:
            r.raise_for_status()
            trouvees = await r.json(content_type=None)
    return trouvees[0]["url_resolved"] or trouvees[0]["url"]

def vocal(guild):
    return next((s for s in guild.voice_channels if VOCAL in s.name.lower()), None)

def ecoutee(salon):
    return any(not ((m := salon.guild.get_member(i)) and m.bot) for i in salon.voice_states)

class Radio(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default(), activity=discord.Activity(type=discord.ActivityType.listening, name=RADIO))
        self.verrou = asyncio.Lock()

    async def setup_hook(self):
        self.tour.start()

    async def jouer(self):
        """Présent dans le vocal, et du son dès que quelqu'un écoute. Direct coupé : le prochain tour le relance."""
        async with self.verrou:
            guild = self.get_guild(rangs.SERVEUR_ID)
            if not guild or not (salon := vocal(guild)):
                return print("Radio: vocal SKYROCK introuvable")
            v = guild.voice_client
            if v and not v.is_connected():
                await v.disconnect(force=True)
                v = None
            v = v or await salon.connect(self_deaf=True, timeout=20)
            if v.channel.id != salon.id:
                await v.move_to(salon)
            if not ecoutee(salon):
                return v.stop()
            if not v.is_playing():
                v.play(discord.FFmpegOpusAudio(await adresse(), executable=imageio_ffmpeg.get_ffmpeg_exe(), bitrate=96, before_options=RECONNEXION, options="-vn"),
                       after=lambda ex: ex and print("Radio:", repr(ex)))
                print("Radio: lecture lancée")

    async def essayer(self):
        try:
            await self.jouer()
        except Exception as ex:  # jamais de crash : le prochain tour réessaie
            print("Radio:", repr(ex))

    @tasks.loop(seconds=20)
    async def tour(self):
        await self.essayer()

    @tour.before_loop
    async def attendre(self):
        await self.wait_until_ready()

    async def on_voice_state_update(self, membre, avant, apres):
        if membre.id != self.user.id and avant.channel != apres.channel and any(s and VOCAL in s.name.lower() for s in (avant.channel, apres.channel)):
            await self.essayer()

async def lancer(token):
    try:
        async with Radio() as r:
            await r.start(token)
    except Exception as ex:  # mauvais token : Estelle et PRIME continuent
        print("La radio ne démarre pas:", type(ex).__name__, ex)
