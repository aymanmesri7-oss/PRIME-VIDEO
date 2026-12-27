"""python test_affichage.py : faux PRIME Link et faux salons."""
import asyncio, os
from datetime import datetime
from types import SimpleNamespace as N
from unittest.mock import AsyncMock
import affichage as a, subs, tableaux

T = datetime(2027, 1, 20, 15, tzinfo=subs.PARIS)  # saison 2, jour 3
L = lambda **k: [{"name": q, "subs": n, "today": j} for q, (n, j) in k.items()]
SAISON = {"total": 24, "today": 17, "ranking": L(Marie=(9, 8), lucas=(5, 0), ayman=(1, 0), inconnu=(9, 9), va3=(0, 0))}
HIER = {"total": 23, "today": 17, "ranking": []}
appels, vus = [], {}
J = lambda j, h=0, mois=1: datetime(2027, mois, j, h, tzinfo=subs.PARIS)
subs.courante = subs.Saison(2, J(18, 9), J(1, 9, 2))
async def lire(depuis=None, jusqua=None): appels.append((depuis, jusqua)); return HIER if depuis == J(19) else SAISON
subs.lire = lire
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
    assert vus["saison"] == (2, 3, 24, 14000) and vus["objectif"] == (17, 100, 6, 100), vus
    assert appels == [(J(18, 9), J(1, 9, 2)), (J(19), None)] and all(s.envois == 1 and s.vieux.delete.called for s in salons.values())
    for s in salons.values(): s.messages.remove(s.vieux)
    await a.actualiser(prime, guild, T); assert all(not s.messages[-1].edit.called for s in salons.values())  # rien de neuf : on ne touche à rien
    SAISON["total"] = 25; HIER.update(total=24, today=18); await a.actualiser(prime, guild, T)
    assert [salons[a.SALONS[k]].messages[-1].edit.called for k in a.SALONS] == [False, True, True] and all(s.envois == 1 for s in salons.values())
    await a.actualiser(prime, guild, J(20, 15, 3)); assert vus["saison"][:2] == (2, 14)  # finie : le dernier résultat reste affiché
    subs.courante = subs.Saison(1, J(4, 18), J(18, 18)); await a.actualiser(prime, guild, datetime(2026, 12, 26, 20, tzinfo=subs.PARIS)); assert vus["saison"] == (1, 0, 9, 14000, "4 JANVIER") and appels[-2][0] is None
    subs.courante = None; await a.actualiser(prime, guild, T); assert vus["saison"] == (1, 0, None, 14000)
asyncio.run(test())
for n in (0, 1, 24, 25, 99, 100, 5000): tableaux.objectif(n, 100, n, a.viser(n))
for j in range(15): tableaux.saison(1, j, j * 1100, 14000, "4 JANVIER")
tableaux.saison(1, 0, None, 14000)
print("test ok")
