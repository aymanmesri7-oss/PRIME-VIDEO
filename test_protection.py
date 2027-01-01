"""python test_protection.py"""
import asyncio
from datetime import timedelta
from types import SimpleNamespace as N
from unittest.mock import AsyncMock
import discord, protection as p

async def test():
    p.arrivee.alerter = AsyncMock(); dans = lambda h: discord.utils.utcnow() + timedelta(hours=h)
    g = lambda fin, **k: N(name="x", dms_paused_until=fin, edit=AsyncMock(**k))
    for fin, n in ((None, 1), (dans(-1), 1), (dans(5), 1), (dans(20), 0)):
        s = g(fin); await p.tenir(N(get_guild=lambda i: s)); assert s.edit.await_count == 2 * n  # deux serveurs
    fin = s = g(None); await p.tenir(N(get_guild=lambda i: s)); reste = s.edit.call_args.kwargs["dms_disabled_until"] - discord.utils.utcnow(); assert timedelta(hours=23) < reste < timedelta(hours=24)
    ko, ok = g(None, side_effect=discord.HTTPException(N(status=403, reason=""), "x")), g(None); faux = N(get_guild=lambda i: ko if i == p.rangs.SERVEUR_ID else ok)
    await p.tenir(faux); await p.tenir(faux); assert ok.edit.await_count == 2 and p.arrivee.alerter.await_count == 1  # l'autre serveur reste protégé, un seul message
    await p.tenir(N(get_guild=lambda i: None))
asyncio.run(test()); print("test ok")
