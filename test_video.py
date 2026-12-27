"""python test_video.py : vérifie le panneau vidéo sans se connecter à Discord."""
import asyncio, json
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, MagicMock
import discord, main as v, messages

messages.EMOJIS[7].update(prime_video="<a:prime_video:1586164159513366538>", prime_feu="<a:prime_feu:8>")
moi = N(id=7)
g = N(channels=[], emojis=[], me=moi, filesize_limit=10**7)

def ancien(auteur, vue):
    from discord.components import _component_factory
    return N(author=N(id=auteur), components=[_component_factory(c) for c in vue.to_components()], delete=AsyncMock())

async def test():
    vieux = ancien(7, discord.ui.View(timeout=None).add_item(v.BoutonVideo()))
    v2 = ancien(7, v.panneau(N(guild=g, mention=""), *v.PANNEAU_VIDEO)[0])
    autre, humain = ancien(7, discord.ui.View(timeout=None).add_item(v.liens.BoutonLien())), ancien(9, discord.ui.View(timeout=None).add_item(v.BoutonVideo()))
    async def history(limit):
        for m in (vieux, v2, autre, humain): yield m
    salon = N(guild=g, mention="<#1>", history=history, send=AsyncMock())
    it = MagicMock(channel=salon, guild=g, permissions=N(administrator=True)); it.response, it.followup = AsyncMock(), AsyncMock()
    await v.installer_video.callback(it)
    k = salon.send.call_args.kwargs
    c = k["view"].to_components()[0]["components"]
    assert [x["type"] for x in c] == [12, 10, 14, 10, 1]
    b = c[4]["components"][0]
    assert (b["custom_id"], b["label"], b["style"], str(b["emoji"]["id"])) == ("prime_video", "OBTENIR UNE VIDÉO", 4, "1586164159513366538")
    assert k["files"][0].filename == "videos.webp" and k["view"].is_persistent()
    assert vieux.delete.called and v2.delete.called and not autre.delete.called and not humain.delete.called
    salon.send.side_effect = discord.HTTPException(MagicMock(status=400, reason=""), "x"); vieux.delete.reset_mock()
    await v.installer_video.callback(it)
    assert not vieux.delete.called  # envoi raté : l'ancien reste
    # le bouton donne une vidéo
    a = N(id=1, size=5, filename="a.mp4", to_file=AsyncMock(return_value="fichier"), url="u")
    v.list_videos = AsyncMock(return_value=[{"id": "1-1", "att": a}]); v.json = N(dump=lambda *_: None); v.open = lambda *_: None
    it.user.id = 3; it.followup.send.reset_mock()
    await k["view"].children[0].children[4].children[0].callback(it)
    assert it.followup.send.call_args.args[0] == "# <a:prime_video:1586164159513366538> TA VIDÉO À TESTER" and it.followup.send.call_args.kwargs["file"] == "fichier"

async def liens():  # l'ancien panneau des liens gagne le bouton SUPPRIMER, une seule fois
    vieux = ancien(7, discord.ui.View(timeout=None).add_item(v.liens.BoutonLien())); vieux.edit = AsyncMock()
    async def history(limit): yield vieux
    guild = N(channels=[], emojis=[], me=moi); salon = N(name="『🔗』créer-un-lien", guild=guild, mention="", history=history); guild.channels.append(salon)
    client = N(guilds=[guild], user=moi); await v.tenir_liens(client)
    vue = vieux.edit.call_args.kwargs["view"]; assert [b["custom_id"] for b in vue.to_components()[0]["components"][-1]["components"]] == ["prime_lien", "prime_lien_supprimer"] and vue.is_persistent()
    vieux.components = ancien(7, vue).components; vieux.edit.reset_mock(); await v.tenir_liens(client); assert not vieux.edit.called

asyncio.run(liens()); asyncio.run(test())
print("test ok")
