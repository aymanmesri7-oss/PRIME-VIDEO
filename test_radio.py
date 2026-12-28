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
    with patch.object(radio, "adresse", AsyncMock(return_value="http://trace")) as adr, patch.object(discord, "FFmpegOpusAudio", lambda url, **k: jouees.append(url)):
        s.voice_states = {1: 0}; await r.jouer(); assert not jouees; s.connect.assert_awaited_once()  # personne : présent, sans son
        g.voice_client = v; s.voice_states = {1: 0, 2: 0}; await r.jouer(); assert jouees == ["http://trace"]
        v.is_playing.return_value = True; await r.jouer(); assert len(jouees) == 1  # joue déjà : on ne touche à rien
        v.is_playing.return_value = False; await r.jouer(); assert len(jouees) == 2  # direct coupé : relancé
        adr.side_effect = OSError("annuaire"); await r.essayer(); assert len(jouees) == 2  # annuaire en panne : pas de crash
        v.stop.reset_mock(); s.voice_states = {}; await r.jouer(); v.stop.assert_called_once()
    await radio.lancer("faux")  # mauvais token : pas de crash
asyncio.run(test()); print("test ok")
