"""Le bot radio : Trace FM Côte d'Ivoire dans le vocal SKYROCK de PRIME | INSTAGRAM.
Il s'allume seulement si RADIO_TOKEN est sur Railway. Elle joue tout le temps : le son est là dès qu'on entre."""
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

QUALITE = "-vn -af volume=0.8 -compression_level 10 -packet_loss 1"  # le direct touche déjà le maximum : un peu moins fort, donc sans saturation

async def adresse():
    """Trace FM ne publie pas l'adresse de son direct : l'annuaire donne celle qui marche en ce moment."""
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15), headers={"User-Agent": "PRIME-radio/1.0"}) as s:
        async with s.get(ANNUAIRE, params={"name": RADIO, "countrycode": "CI", "hidebroken": "true", "order": "votes", "reverse": "true", "limit": "1"}) as r:
            r.raise_for_status()
            trouvees = await r.json(content_type=None)
    return trouvees[0]["url_resolved"] or trouvees[0]["url"]

async def volume(url):
    """Écoute 8 secondes du direct et note son volume dans les logs : -91 dB = silence, vers -15 dB = musique."""
    p = await asyncio.create_subprocess_exec(imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-hide_banner", "-t", "8", "-i", url, "-vn", "-af", "volumedetect", "-f", "null", "-",
                                             stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
    texte = (await p.communicate())[1].decode(errors="replace")
    print("Radio: direct", [l.split("] ")[-1] for l in texte.splitlines() if "mean_volume" in l or "max_volume" in l])

def vocal(guild):
    return next((s for s in guild.voice_channels if VOCAL in s.name.lower()), None)

class Radio(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default(), activity=discord.Activity(type=discord.ActivityType.listening, name=RADIO))
        self.verrou = asyncio.Lock()
        self.nouveau = False
        self.attente = 0

    async def setup_hook(self):
        self.tour.start()
        asyncio.create_task(self.verifier())

    async def verifier(self):
        try:
            await volume(await adresse())
        except Exception as ex:
            print("Radio: direct pas vérifié", repr(ex))

    async def jouer(self):
        """Présent dans le vocal, avec le son. Direct coupé : le prochain tour le relance."""
        async with self.verrou:
            guild = self.get_guild(rangs.SERVEUR_ID)
            if not guild or not (salon := vocal(guild)):
                return print("Radio: vocal SKYROCK introuvable")
            v = guild.voice_client
            if v and not v.is_connected():  # discord.py est en train de revenir ; s'en mêler ici le coupait en boucle
                self.attente += 1
                if self.attente < 3:
                    return
                await v.disconnect(force=True)  # 1 minute sans succès : on repart de zéro au prochain tour
                self.attente = 0
                return
            self.attente = 0
            v = v or await salon.connect(timeout=20)
            if v.channel.id != salon.id:
                await v.move_to(salon)
            if not salon.permissions_for(guild.me).speak:
                print("Radio: il manque la permission « Parler »")
            if v.is_playing():
                if self.nouveau:  # preuve dans les logs que le son part vraiment : 50 paquets par seconde
                    self.nouveau = False
                    print("Radio: ça joue,", v._player.loops, "paquets envoyés, son lisible par tous :", v._connection.can_encrypt)
            else:
                self.nouveau = True
                v.play(discord.FFmpegOpusAudio(await adresse(), executable=imageio_ffmpeg.get_ffmpeg_exe(), bitrate=128, before_options=RECONNEXION, options=QUALITE),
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

async def lancer(token):
    try:
        async with Radio() as r:
            await r.start(token)
    except Exception as ex:  # mauvais token : Estelle et PRIME continuent
        print("La radio ne démarre pas:", type(ex).__name__, ex)
