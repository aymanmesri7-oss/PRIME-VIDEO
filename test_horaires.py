"""python test_horaires.py : un vieux message prend les nouvelles heures, une seule fois."""
import asyncio
from types import SimpleNamespace as N
from unittest.mock import AsyncMock
import discord, main, horaires as h, messages, prime

def vieux(salon, texte, image, video=None):
    b = messages.Brouillon(salon, messages.OR, (image, b"i"), texte)
    b.video = video and (video, b"v"); b.bouton, b.lien = "REJOINDRE", "https://discord.com/channels/1/2"
    cad = b.cadre().to_component_dict()
    for c in cad["components"]:
        for i in c.get("items", []): i["media"]["url"] = "https://cdn.discordapp.com/attachments/1/2/" + i["media"]["url"][13:] + "?ex=1"
    m = N(author=N(id=7), channel=salon, jump_url="u", content="", components=[discord.components._component_factory(cad)])
    async def edit(view, attachments, allowed_mentions):
        assert allowed_mentions.to_dict() == {"parse": []}
        m.noms = [f.filename for f in attachments]; d = view.to_components()[0]
        for c in d["components"]:
            for i in c.get("items", []): i["media"]["url"] = i["media"]["url"].replace("attachment://", "https://cdn.discordapp.com/attachments/1/2/")
        m.components = [discord.components._component_factory(d)]
    m.edit = AsyncMock(side_effect=edit); return m

async def test():
    salon = N(guild=N(emojis=[], me=N(id=7), channels=[], text_channels=[], roles=[]))
    bot = N(http=N(get_from_cdn=AsyncMock(return_value=b"carte")))
    a = vieux(salon, "# PASSE TON ENTRETIEN\n---\n# 🇧🇯 10h • 15h • 20h\n# 🇲🇬 12h • 17h • 22h\nperso", "annonce_or.png")
    assert await h.corriger(bot, a); t = str(prime.contenu([a.components[0].to_dict()]))
    assert "🇧🇯 14h • 19h" in t and "🇲🇬 16h • 21h" in t and "15h" not in t and "perso" in t and "REJOINDRE" in t and not await h.corriger(bot, a)
    w = vieux(salon, "BIENVENUE <@5>\n🇧🇯 **10h • 15h • 20h**", "bienvenue.webp", "bienvenue.mp4")
    assert await h.corriger(bot, w) and w.noms == ["bienvenue.webp", "recrutement_v2.mp4"] and "**14h • 19h**" in str(w.components[0].to_dict()) and "<@5>" in str(w.components[0].to_dict())
    assert not await h.corriger(bot, w)
    v = vieux(salon, "Bienvenue", "bienvenue.png", "bienvenue.mp4"); assert await h.corriger(bot, v)  # la vidéo seule suffit
    v = vieux(salon, messages.MODELES["Bienvenue chez PRIME"][2], "bienvenue.png", "bienvenue_v4.mp4"); assert await h.corriger(bot, v) and v.noms == ["bienvenue.png", "motivation.mp4"] and not await h.corriger(bot, v)
    n = vieux(salon, ":or_calendrier: **3 ENTRETIENS PAR JOUR :**\n🇧🇯 **BÉNIN : 14h • 19h**", "image.png")
    assert await h.corriger(bot, n) and n.noms == ["annonce_or.png"] and "2 ENTRETIENS PAR JOUR" in str(n.components[0].to_dict()) and not await h.corriger(bot, n)
    r = vieux(salon, "# FLEX", "flex.png"); assert not await h.corriger(bot, r) and not r.edit.called
    # la vidéo noire des bienvenues de PRIME | INSTAGRAM disparaît, une seule fois
    bv = vieux(salon, "## 🏆 BIENVENUE <@5>\nTu as été invité par <@6>.\n---\n<a:prime_video:1> **Regarde cette vidéo.**\n<a:prime_fleche:2> Ensuite, descends **tout en bas** <#9>", "arrivee.webp", "emplacement.mp4")
    async def hist(limit): yield bv
    ch = N(name="『👋』bienvenue", history=hist, guild=salon.guild); g2 = N(text_channels=[ch], channels=[ch]); pb = N(user=N(id=7), get_guild=lambda i: g2, http=bot.http)
    await h.sans_video(pb); await h.sans_video(pb); bv.edit.assert_awaited_once(); tx = str(bv.components[0].to_dict()); assert bv.noms == ["arrivee.webp"] and "vidéo" not in tx and "Descends **tout en bas** <#9>" in tx and "<@6>" in tx
    # plus aucune ancienne heure dans les modèles
    tous = " ".join(x[2] for x in messages.MODELES.values()) + main.arrivee.TEXTE_RECRUE if hasattr(main, "arrivee") else " ".join(x[2] for x in messages.MODELES.values())
    assert not h.RESTE.search(tous) and "🇧🇯 19h  •  🇲🇬 21h" in tous
    assert all((messages.IMAGES / v).exists() for v in messages.VIDEOS.values())
asyncio.run(test()); print("ok")
