"""python test_rappels.py : un rappel par jour, dès le lendemain, seulement à ceux qui attendent. Rien n'est envoyé à Discord."""
import asyncio, datetime as dt
from types import SimpleNamespace as N
from unittest.mock import AsyncMock
import discord, main, arrivee, bureau, rangs, rappels as r

T = lambda j, h=12: dt.datetime(2026, 12, j, h, 5, tzinfo=r.BENIN) if j <= 31 else dt.datetime(2027, 1, j - 31, h, 5, tzinfo=r.BENIN)
attente = N(id=9, name="En attente", managed=False, permissions=N(administrator=False))
r.asyncio = N(sleep=AsyncMock())
def membre(i, nom, arrive, roles=(attente,), admin=False, bot=False):
    v = N(id=i, name=nom, display_name=nom, joined_at=arrive, roles=list(roles), bot=bot, guild_permissions=N(administrator=admin), boite=[])
    async def history(limit, after, oldest_first):
        for m in reversed(v.boite): yield m
    async def send(view): v.boite.append(N(author=N(id=77), created_at=H[0], components=view.children))
    v.create_dm = AsyncMock(return_value=N(history=history, send=AsyncMock(side_effect=send))); return v
bureau.resume = lambda m: str([c.to_component_dict() for c in m.components])
H = [None]

async def test():
    koffi, admin, bot, pris, equipe, vieux = membre(1, "Koffi", T(30, 21)), membre(2, "Boss", T(30), admin=True), membre(3, "Bot", T(30), bot=True), membre(4, "Pris", T(30), roles=()), membre(5, "Equipe", T(30)), membre(6, "Vieux", T(20), roles=())
    tous = [koffi, admin, bot, pris, equipe, vieux]
    def liste(*l):
        async def f(limit):
            for m in l: yield m
        return f
    vocal = N(id=2, name="╰┈➤{ 🔊 ENTRETIEN }", mention="<#2>", jump_url="https://discord.com/channels/1/2"); s = N(id=1, name="général", mention="<#1>")
    rec = N(roles=[attente], fetch_members=liste(*tous), text_channels=[s], channels=[s, vocal, N(id=3, name="『📸』instagram", mention="<#3>")], emojis=[], me=N(id=77)); s.guild = rec
    bureau.parleur = N(get_guild=lambda i: rec if i == arrivee.RECRUTEMENT_ID else N(fetch_members=liste(equipe)))
    est = N(user=N(id=77), get_guild=lambda i: rec, get_user=lambda i: next(m for m in tous if m.id == i))
    async def a(j, h=12): H[0] = T(j, h); await r.envoyer(est, H[0])
    await a(30, 12); assert not koffi.boite  # le jour de l'arrivée : c'est la bienvenue de PRIME
    await a(31, 11); await a(31, 14); assert not koffi.boite  # hors de l'heure
    await a(31); await a(31); r.refuses.clear(); await a(31); assert len(koffi.boite) == 1  # une seule fois, même après un redémarrage
    t = str(koffi.boite[0].components[0].to_component_dict()); assert "🔔 KOFFI, TON ENTRETIEN T'ATTEND" in t and "14h • 19h" in t and "16h • 21h" in t and "REJOINDRE LE VOCAL" in t and "channels/1/2" in t and "rappel_stop" in t and "Clique ici :** <#3>" in t
    for j in range(32, 40): await a(j)
    assert len(koffi.boite) == 9 and "NE RATE PAS TA CHANCE" in str(koffi.boite[4].components[0].to_component_dict()) and "TON ENTRETIEN T'ATTEND" in str(koffi.boite[5].components[0].to_component_dict())  # tous les jours, les 5 textes tournent
    assert not any(m.boite for m in tous[1:])
    rec.fetch_members = liste(); await a(41); assert len(koffi.boite) == 9  # parti de Recrutement : plus rien
    # « Ne plus me rappeler »
    lea = membre(7, "Léa", T(30)); tous.append(lea); rec.fetch_members = liste(lea); await a(31); assert len(lea.boite) == 1
    it = N(response=N(edit_message=AsyncMock())); await r.Arreter().callback(it); lea.boite[0].components = it.response.edit_message.call_args.kwargs["view"].children
    await a(32); assert len(lea.boite) == 1
    # messages privés fermés : un seul essai par jour
    zoe = membre(8, "Zoé", T(30)); tous.append(zoe); rec.fetch_members = liste(zoe); zoe.create_dm.return_value.send.side_effect = discord.Forbidden(N(status=403, reason=""), "x"); await a(31); await a(31); assert zoe.create_dm.return_value.send.await_count == 1
asyncio.run(test()); print("ok")
