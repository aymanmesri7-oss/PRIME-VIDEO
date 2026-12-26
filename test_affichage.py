"""python test_affichage.py : faux Infloww et faux salons."""
import asyncio, os
from datetime import datetime, timedelta
from types import SimpleNamespace as N
from unittest.mock import AsyncMock
os.environ.update(INFLOWW_KEY="x", INFLOWW_OID="1"); os.environ.pop("PRIME_LINK_KEY", None); os.environ.pop("SAISON_DEBUT", None)
import affichage as a, subs, tableaux

T = datetime(2027, 1, 20, 15, tzinfo=subs.PARIS)  # saison 2, jour 3
H = lambda h, k=0: (T - timedelta(hours=h, seconds=k)).isoformat()
LIENS = [{"id": i, "name": q, "subCount": 1, "creatorId": "9", "adresse": None} for i, q in enumerate(("lucas", "marie", "ayman", "inconnu", "va3"))]
FANS = {0: [H(30, k) for k in range(5)], 1: [H(30)] + [H(1, k) for k in range(8)], 2: [H(2)], 3: [H(1)] * 9, 4: []}
FANS[0].append((T - timedelta(days=10)).isoformat())  # saison d'avant : ne compte pas
appels, vus = [], {}
async def lire(s, chemin, linkId=None, **_):
    appels.append(linkId); return [{"fanId": f"{linkId}-{i}", "subscribedTime": d} for i, d in enumerate(FANS[linkId])]
async def liens_suivi(): return [], LIENS
subs.lire, subs.liens_suivi = lire, liens_suivi
for n in ("classement", "saison", "objectif"):
    def espion(*x, n=n, vrai=getattr(tableaux, n)): vus[n] = x; return vrai(*x)
    setattr(tableaux, n, espion)
M = lambda nom, admin=False: N(name=nom, display_name=nom, bot=False, guild_permissions=N(administrator=admin), display_avatar=N(replace=lambda **_: N(read=AsyncMock(return_value=None))))
for m in (membres := [M("lucas"), M("Marie"), M("ayman", True)]): m.display_avatar.replace = lambda **_: N(read=AsyncMock(side_effect=a.discord.HTTPException(N(status=404, reason=""), "x")))
guild = N(emojis=[], channels=[], me=N(id=1), members=membres, get_role=lambda i: None)

class Salon:
    guild = guild
    def __init__(self):
        self.envois, self.vieux = 0, N(author=N(id=1), components=[], attachments=[N(filename=f"prime_{n}.webp") for n in a.SALONS], delete=AsyncMock())  # l'ancienne image sans texte
        self.messages = [N(author=N(id=7), components=[], attachments=[N(filename="prime_saison.webp")]), self.vieux]  # la première est à quelqu'un d'autre : on n'y touche pas
    async def history(self, limit):
        for m in self.messages: yield m
    async def send(self, view, files, silent): self.envois += 1; self.messages.append(N(author=N(id=1), attachments=[], components=[N(to_dict=lambda: view.to_components())], edit=AsyncMock()))
salons = {i: Salon() for i in a.SALONS.values()}; prime = N(user=N(id=1), get_channel=salons.get)

async def test():
    assert [a.viser(n) for n in (0, 10, 100, 500, 999, 20000)] == [100, 100, 200, 1000, 1000, 10000]
    await a.actualiser(prime, guild, T)
    assert [(l[0], l[2], l[4]) for l in vus["classement"][0]] == [("Marie", 9, 1), ("Lucas", 5, -1)], vus["classement"]  # sans l'admin ni l'inconnu
    assert vus["saison"] == (2, 3, 15, 14000) and vus["objectif"] == (9, 100, 6, 100), vus
    assert 3 not in appels and all(s.envois == 1 and s.vieux.delete.called for s in salons.values())
    for s in salons.values(): s.messages.remove(s.vieux)
    n = len(appels); await a.actualiser(prime, guild, T); assert len(appels) == n and all(not s.messages[-1].edit.called for s in salons.values())  # rien de neuf : on ne touche à rien
    FANS[2].append(H(0, 5)); LIENS[2]["subCount"] = 2; await a.actualiser(prime, guild, T)
    assert len(appels) == n + 1 and [salons[a.SALONS[k]].messages[-1].edit.called for k in a.SALONS] == [False, True, True] and all(s.envois == 1 for s in salons.values())
    await a.actualiser(prime, guild, datetime(2026, 12, 26, 20, tzinfo=subs.PARIS)); assert vus["saison"] == (1, 0, 9, 14000, "4 JANVIER") and vus["objectif"][0] == 0
    del os.environ["INFLOWW_KEY"]; assert await a.dates(guild) == {}
asyncio.run(test())
for n in (0, 1, 24, 25, 99, 100, 5000): tableaux.objectif(n, 100, n, a.viser(n))
for j in range(15): tableaux.saison(1, j, j * 1100, 14000, "4 JANVIER")
print("test ok")
