"""Le bot radio : il joue une radio dans le vocal SKYROCK de PRIME | INSTAGRAM. Un admin choisit laquelle avec /radio.
Il s'allume seulement si RADIO_TOKEN est sur Railway. Vocal vide : pas de son, pour ne pas payer d'internet pour rien."""
import asyncio
import aiohttp
import discord
import imageio_ffmpeg
from discord import app_commands
from discord.ext import tasks
import liens
import rangs

VOCAL = "skyrock"
NRJ = "https://streaming.nrjaudio.fm/"
# nom affiché : adresse du direct, ou None quand on la demande à l'annuaire radio-browser.info
STATIONS = {
    "Trace FM": None,
    "Afrobeats": NRJ + "ouju93nxeb5p",
    "Skyrock Abidjan": "https://icecast.skyrock.net/s/abidjan_aac_64k",
    "Rap US": NRJ + "ouw84bsk6j4d",
    "Rap FR": "http://icecast.skyrock.net/s/natio_mp3_128k",
    "Un peu de tout": NRJ + "oumvmk8fnozc",
}
DEFAUT, SECOURS = "Trace FM", "Afrobeats"
ANNUAIRE = "https://all.api.radio-browser.info/json/stations/search"
RECONNEXION = "-nostdin -reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5 -rw_timeout 15000000"

async def adresse(nom):
    """Trace FM n'a pas d'adresse officielle publiée : l'annuaire donne celle qui marche en ce moment."""
    if STATIONS[nom]:
        return STATIONS[nom]
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15), headers={"User-Agent": "PRIME-radio/1.0"}) as s:
        async with s.get(ANNUAIRE, params={"name": nom, "countrycode": "CI", "hidebroken": "true", "order": "votes", "reverse": "true", "limit": "1"}) as r:
            r.raise_for_status()
            trouvees = await r.json(content_type=None)
    return trouvees[0]["url_resolved"] or trouvees[0]["url"]

def choisie(guild):
    """La radio est écrite dans le pseudo du bot (« 📻 Trace FM ») : ça survit aux redémarrages, et tout le monde voit ce qui passe."""
    return next((n for n in STATIONS if guild.me.nick == f"📻 {n}"), DEFAUT)

def vocal(guild):
    return next((s for s in guild.voice_channels if VOCAL in s.name.lower()), None)

def ecoutee(salon):
    return any(not ((m := salon.guild.get_member(i)) and m.bot) for i in salon.voice_states)

class Radio(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)
        self.tree.add_command(commande)
        self.verrou = asyncio.Lock()
        self.joue = None  # radio en cours
        self.rates = 0  # essais ratés d'affilée

    async def setup_hook(self):
        await self.tree.sync()
        self.tour.start()

    async def jouer(self, forcer=False):
        """Présent dans le vocal, et du son dès que quelqu'un écoute. -> radio en cours, ou None"""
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
                v.stop()
                self.joue, self.rates = None, 0
                return None
            nom = choisie(guild)
            if v.is_playing() and not forcer and self.joue in (nom, SECOURS if self.rates >= 3 else nom):
                return self.joue
            self.rates = 0 if forcer or self.joue is None else self.rates + 1  # elle devrait jouer et s'est arrêtée : direct coupé
            v.stop()
            if self.rates >= 3:
                nom = SECOURS
            try:
                source = await adresse(nom)
            except Exception as ex:
                print("Radio:", nom, repr(ex))
                nom, source = SECOURS, STATIONS[SECOURS]
            v.play(discord.FFmpegOpusAudio(source, executable=imageio_ffmpeg.get_ffmpeg_exe(), bitrate=96, before_options=RECONNEXION, options="-vn"),
                   after=lambda ex: ex and print("Radio:", repr(ex)))
            self.joue = nom
            return nom

    async def essayer(self, **k):
        try:
            return await self.jouer(**k)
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

@app_commands.command(name="radio", description="Change la radio du vocal SKYROCK")
@app_commands.describe(station="La radio à mettre")
@app_commands.choices(station=[app_commands.Choice(name=n, value=n) for n in STATIONS])
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def commande(it: discord.Interaction, station: app_commands.Choice[str]):
    if not await liens.admin(it):
        return
    await it.response.defer(ephemeral=True, thinking=True)
    if it.guild_id != rangs.SERVEUR_ID:
        return await it.followup.send("❌ La radio est sur PRIME | INSTAGRAM.", ephemeral=True)
    try:
        await it.guild.me.edit(nick=f"📻 {station.value}")
    except discord.HTTPException:
        return await it.followup.send("❌ Donne au bot radio la permission « Changer le pseudo », puis réessaie.", ephemeral=True)
    for _ in range(20):  # Discord confirme le nouveau pseudo avec un petit retard
        if choisie(it.guild) == station.value and it.guild.me.nick:
            break
        await asyncio.sleep(.25)
    joue = await it.client.essayer(forcer=True)
    if joue == station.value:
        texte = f"✅ **{joue}** passe maintenant dans le vocal."
    elif joue:
        texte = f"⚠️ {station.value} ne répond pas, je mets **{joue}** en attendant."
    else:
        texte = f"✅ C'est noté : **{station.value}** démarre dès que quelqu'un entre dans le vocal."
    await it.followup.send(texte, ephemeral=True)

async def lancer(token):
    try:
        async with Radio() as r:
            await r.start(token)
    except Exception as ex:  # mauvais token : Estelle et PRIME continuent
        print("La radio ne démarre pas:", type(ex).__name__, ex)
