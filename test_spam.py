"""python test_spam.py"""
import asyncio, datetime
from types import SimpleNamespace as N
from unittest.mock import AsyncMock
import discord, spam as s, liens_discord as l
from test_liens_discord import monde, refus

async def jouer(nom, textes, pas=.5, ko=False):
    s.derniers.clear(); s.punis.clear(); g, prive, msg, gens = monde(); l.messages.EMOJIS[50] = {}
    gens[nom].timeout = AsyncMock(side_effect=refus if ko else None); s.bureau.parleur = N(guilds=[], get_guild=lambda i: g)
    for i, t in enumerate(textes):
        s.time = N(monotonic=lambda: 1000 + i * pas)
        await s.verifier(N(id=i, guild=g, author=gens[nom], webhook_id=None, content=t, is_system=lambda: False, channel=N(id=3, name="『💬』discussions"), created_at=datetime.datetime.now(datetime.timezone.utc)))
    return gens[nom].timeout.await_count, msg.delete.await_count, [str(c.kwargs["view"].to_components()) for c in prive.call_args_list]

async def test():
    dix = [f"m{i}" for i in range(10)]
    n, eff, mp = await jouer("koffi", dix); assert (n, eff, len(mp)) == (1, 10, 1) and "MUET" in mp[0] and "koffi" in mp[0] and "1 heure" in mp[0]
    assert (await jouer("koffi", dix[:5]))[0] == 0 and await jouer("koffi", dix, 1.5) == (0, 0, [])  # quelqu'un qui parle vite
    assert (await jouer("lea", ["Achète ici"] * 5, 5))[0] == 1 and (await jouer("lea", ["ok"] * 5, 10))[0] == 0 and (await jouer("lea", [""] * 5, 5))[0] == 0  # photos d'affilée
    for boss in ("arza57", "max", "zoe"): assert await jouer(boss, dix) == (0, 0, [])
    n, eff, mp = await jouer("koffi", dix, ko=True); assert "PAS PU" in mp[0]
asyncio.run(test()); print("test ok")
