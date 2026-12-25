"""python test_rappels.py : une journée complète, sans Discord."""
import asyncio, datetime as dt
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, MagicMock
import discord, rappels as r

def u(h, mn=0, j=26): return dt.datetime(2026, 12, j, h, mn, tzinfo=r.BENIN).astimezone(dt.timezone.utc)
for quand, attendu in (((0, 5), ("suite", 10)), ((9, 49), ("suite", 10)), ((9, 50), ("rappel", 10)), ((10, 0), ("cours", 10)), ((11, 0), ("suite", 15)),
                       ((14, 50), ("rappel", 15)), ((19, 55), ("rappel", 20)), ((20, 30), ("cours", 20)), ((21, 0), ("demain", 10)), ((23, 59), ("demain", 10))):
    g, t = r.etat(u(*quand)); assert (g, t.hour) == attendu, (quand, g, t)
assert r.etat(u(22))[1].day == 27

async def jour():
    vocal = N(id=2, name="╰┈➤{ 🔊 ENTRETIEN }", mention="<#2>", jump_url="https://discord.com/channels/9/2")
    guild = N(id=9, channels=[vocal], emojis=[], name="PRIME")
    envois, modifs, effaces = [], [], []
    def message(view, fichiers):
        url = f"https://cdn/x/{fichiers[0].filename}?ex=1"
        m = N(channel=salon, components=[N(children=[N(items=[N(media=N(url=url))])])], view=view)
        async def edit(view, attachments, allowed_mentions):
            modifs.append(view); return message(view, attachments)
        async def delete(): effaces.append(m)
        m.edit, m.delete = edit, delete
        return m
    async def send(view, files, allowed_mentions):
        envois.append((view, allowed_mentions)); return message(view, files)
    salon = N(id=1, name="annonce", mention="<#1>", guild=guild, send=send)
    guild.channels.append(salon)
    b = r.brouillon(salon, *r.etat(u(0))); m = message(b.message(), b.fichiers())
    t = u(0)
    while t < u(0, j=27):  # chaque minute de la journée
        m = await r.mettre_a_jour(guild, m, t); t += dt.timedelta(minutes=1)
    assert (len(envois), len(effaces), len(modifs)) == (3, 3, 6), (len(envois), len(effaces), len(modifs))
    assert all(a.everyone is True and "@everyone" in str(v.to_components()) for v, a in envois)
    assert all("@everyone" not in str(v.to_components()) for v in modifs)
    assert "demain" in str(modifs[4].to_components()) and "aujourd'hui" in str(modifs[0].to_components())
async def illisible():  # même si Discord change le format des images : jamais deux @everyone
    r.faits.clear()
    salon = N(id=1, name="annonce", mention="<#1>", guild=None, send=AsyncMock(side_effect=lambda **k: N(channel=salon, components=[], delete=AsyncMock())))
    salon.guild = guild = N(id=9, channels=[salon], emojis=[], name="PRIME")
    m = N(channel=salon, components=[], delete=AsyncMock())
    for i in range(9):
        m = await r.mettre_a_jour(guild, m, u(9, 50 + i))
    assert salon.send.await_count == 1
asyncio.run(illisible())
r.faits.clear()
asyncio.run(jour()); print("test ok")
