"""python test_bureau.py : bannière des bureaux, sans se connecter à Discord."""
import asyncio, io
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, MagicMock
import discord, bureau as b, rangs
from PIL import Image

PIC = io.BytesIO(); Image.new('RGBA', (512, 512), (40, 90, 200, 120)).save(PIC, 'PNG')

assert b.prenom("Ayman", "arza57") == "AYMAN" and b.prenom("𝓐𝔂𝓶𝓪𝓷 🔥", "x") == "AYMAN"
assert b.prenom("🔥", "le_goat") == "LE GOAT" and b.prenom("Jean-Baptiste Kouassi", "x") == "JEAN-BAPTISTE" and b.prenom("كريم", "🔥") == "CHAMPION"
for n in ("AL", "WWWWWWWWWWWWWWWW"): assert b.banniere(n)[:4] == b"RIFF" and b.banniere(n, PIC.getvalue()) != b.banniere(n)

def salon(nom, gens, sid=rangs.SERVEUR_ID):
    s = MagicMock(spec=discord.TextChannel); s.name = nom; s.mention = "<#1>"; s.msgs = []
    async def fetch(i): return next(m for m in gens if m.id == i)
    s.guild = N(id=sid, me=N(id=7), emojis=[], channels=[s], get_member=lambda i: None, fetch_member=fetch)
    s.overwrites = {discord.Object(m.id, type=discord.Member): 0 for m in gens} | {discord.Object(sid, type=discord.Role): 0}
    async def hist(limit):
        for m in s.msgs: yield m
    s.history = hist
    async def send(view, **k): s.msgs.append(N(author=N(id=7), edit=AsyncMock(), components=[discord.components._component_factory(c) for c in view.to_components()]))
    s.send = AsyncMock(side_effect=send)
    return s
H = lambda i, n, bot=False: N(id=i, name=n, display_name=n, bot=bot, display_avatar=N(replace=lambda **k: N(read=AsyncMock(return_value=PIC.getvalue()))))

async def test():
    boss, lucie, va = H(b.MANAGER_ID, "boss"), H(2, "lucie", True), H(3, "koffi.229")
    s = salon("📸-koffi229", [boss, lucie, va, H(4, "invité")])
    assert (await b.proprietaire(s)) is va
    await asyncio.gather(b.nouveau(s), b.nouveau(s)); s.send.assert_awaited_once()  # pas de doublon
    for x in (salon("📸-prime", [boss, lucie]), salon("discussions", [va]), salon("📸-koffi229", [va], 1)):
        await b.nouveau(x); x.send.assert_not_called()
    it = MagicMock(guild=s.guild, response=AsyncMock(), followup=AsyncMock()); it.permissions.administrator = True
    await b.commande(it); assert "0 bannières" in it.followup.send.call_args[0][0]
    vrai, b.NOM_IMAGE = b.NOM_IMAGE, 'nouveau.webp'; assert await b.poster(s); s.msgs[0].edit.assert_awaited_once(); s.send.assert_awaited_once(); b.NOM_IMAGE = vrai  # ancienne bannière : remplacée, pas doublée
    s.msgs.clear(); s.send = AsyncMock(side_effect=discord.HTTPException(MagicMock(status=403, reason=""), "x"))
    await b.commande(it); assert "1 refusés" in it.followup.send.call_args[0][0]
asyncio.run(test()); print("test ok")
