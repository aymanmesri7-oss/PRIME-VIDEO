"""python test_radio.py : sans Discord, avec un vrai son local passé dans ffmpeg."""
import asyncio, functools, http.server, os, subprocess, tempfile, threading
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, MagicMock, patch
import discord, imageio_ffmpeg, radio, rangs

async def test():
    # un vrai direct en http devient de l'opus pour Discord
    d = tempfile.mkdtemp(); subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-f", "lavfi", "-i", "sine=440:d=2", f"{d}/a.mp3"], check=True)
    h = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(type("H", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=d)); threading.Thread(target=h.serve_forever, daemon=True).start()
    a = discord.FFmpegOpusAudio(f"http://127.0.0.1:{h.server_port}/a.mp3", executable=imageio_ffmpeg.get_ffmpeg_exe(), bitrate=96, before_options=radio.RECONNEXION, options="-vn")
    assert sum(1 for _ in range(50) if len(a.read()) > 10) == 50; a.cleanup(); h.shutdown()

    v = MagicMock(); v.is_connected.return_value = True; v.is_playing.return_value = False
    s = N(id=5, name="🎧・SKYROCK", voice_states={}, connect=AsyncMock(return_value=v)); v.channel = s
    g = N(id=rangs.SERVEUR_ID, voice_channels=[N(id=4, name="Réunion"), s], voice_client=None, me=N(nick=None), get_member={1: N(bot=True), 2: N(bot=False)}.get); s.guild = g
    r = radio.Radio(); r.get_guild = lambda i: g; jouees = []
    async def adr(nom): return radio.STATIONS[nom] or "http://trace"
    with patch.object(radio, "adresse", adr), patch.object(discord, "FFmpegOpusAudio", lambda url, **k: jouees.append(url)):
        s.voice_states = {1: 0}; assert await r.jouer() is None and not jouees; s.connect.assert_awaited_once()  # personne : présent, sans son
        g.voice_client = v; s.voice_states = {1: 0, 2: 0}
        assert await r.jouer() == "Trace FM" and jouees == ["http://trace"]
        v.is_playing.return_value = True; await r.jouer(); assert len(jouees) == 1  # joue déjà : on ne touche à rien
        g.me.nick = "📻 Rap US"; assert await r.jouer() == "Rap US"  # changée, et gardée après un redémarrage
        assert radio.choisie(g) == "Rap US"
        v.is_playing.return_value = False
        assert [await r.jouer() for _ in range(3)][-1] == "Afrobeats"  # le direct coupe sans arrêt : radio de secours
        v.is_playing.return_value = True; n = len(jouees); assert await r.jouer() == "Afrobeats" and len(jouees) == n
        assert await r.jouer(forcer=True) == "Rap US"
        s.voice_states = {}; assert await r.jouer() is None; v.stop.assert_called()
    async def panne(nom): raise OSError("annuaire")
    s.voice_states = {2: 0}; g.me.nick = None
    with patch.object(radio, "adresse", panne), patch.object(discord, "FFmpegOpusAudio", lambda url, **k: None):
        assert await r.jouer(forcer=True) == "Afrobeats"
    # /radio
    async def renommer(nick): g.me.nick = nick
    g.me.edit = renommer; it = N(guild=g, guild_id=g.id, client=N(essayer=AsyncMock(return_value="Rap FR")), response=AsyncMock(), followup=AsyncMock())
    with patch.object(radio.liens, "admin", AsyncMock(return_value=True)):
        await radio.commande.callback(it, N(value="Rap FR")); assert g.me.nick == "📻 Rap FR" and "Rap FR** passe" in it.followup.send.call_args.args[0]
        it.client.essayer.return_value = None; await radio.commande.callback(it, N(value="Rap US")); assert "dès que quelqu'un" in it.followup.send.call_args.args[0]
    with patch.object(radio.liens, "admin", AsyncMock(return_value=False)):
        await radio.commande.callback(it, N(value="Rap FR")); assert g.me.nick == "📻 Rap US"  # un VA ne peut pas changer
    assert all(len(f"📻 {n}") <= 32 for n in radio.STATIONS)
    await radio.lancer("faux")  # mauvais token : pas de crash
asyncio.run(test()); print("test ok")
