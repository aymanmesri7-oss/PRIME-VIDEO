"""python test_passages.py : un passage de rang = un seul message, même après un redémarrage. Rien n'est envoyé à Discord."""
import asyncio
from datetime import datetime, timedelta
from types import SimpleNamespace as N
import discord, main, passages as p, rangs, subs

T = datetime(2026, 12, 29, 14, 20, tzinfo=subs.PARIS)
BRONZE, ARGENT = rangs.RANGS[13], rangs.RANGS[12]
ROLES = {BRONZE[1]: "🥉・BRONZE III | 50 subs", ARGENT[1]: "🥈・ARGENT I | 100 subs"}
class Salon:
    name = "『💬』discussion"; msgs = []; panne = False
    async def history(self, limit, after):
        for m in list(self.msgs):
            if m.at > after: yield m
    async def send(self, view, files=(), allowed_mentions=None, silent=False):
        if self.panne: raise discord.HTTPException(N(status=500, reason=""), "x")
        self.msgs.append(N(at=H[0], author=N(id=1), components=[N(to_dict=lambda: view.to_components())], ping=allowed_mentions.to_dict(), silent=silent, fichiers=len(files)))
VA_ROLE = N(id=3, name="VA"); PANNE_ROLE = []
def membre(i, nom, admin=False):
    m = N(id=i, name=nom, display_name=nom.title(), mention=f"<@{i}>", bot=False, guild_permissions=N(administrator=admin), roles=[VA_ROLE])
    async def plus(*l, reason):
        if PANNE_ROLE: raise discord.HTTPException(N(status=403, reason=""), "x")
        m.roles += l
    async def moins(*l, reason): m.roles = [x for x in m.roles if x not in l]
    m.add_roles, m.remove_roles = plus, moins; return m
def rangs_de(i): return [x.id for x in guild.members[i].roles if x is not VA_ROLE]
OBJ = {i: N(id=i, name=n) for i, n in ROLES.items()}; s = Salon(); prime = N(user=N(id=1))
guild = N(text_channels=[s], channels=[], emojis=[], me=N(id=1), members=[membre(5, "koffi"), membre(6, "aina"), membre(7, "boss", True)], get_role=lambda i: OBJ.get(i))
s.guild = guild
H, PASSE = [T], []  # PASSE : (moment, qui, combien)
async def lire(depuis=None, jusqua=None):
    t = {q: 0 for q in ("koffi", "aina", "boss", "inconnu")}
    for quand, qui, n in PASSE:
        if quand <= H[0] and (not depuis or quand >= depuis) and (not jusqua or quand < jusqua): t[qui] += n
    return {"ranking": [{"name": q, "subs": n, "today": 0} for q, n in t.items()]}
subs.lire = lire
txt = lambda i=-1: str(s.msgs[i].components[0].to_dict())
async def a(h, m, jour=29): H[0] = T.replace(day=jour, hour=h, minute=m); await p.tenir(prime, guild, H[0])

async def test():
    subs.courante = subs.Saison(1, T.replace(day=28), T.replace(day=28) + subs.QUINZAINE)
    J = lambda h, m: T.replace(hour=h, minute=m)
    PASSE.extend([(J(9, 0), "koffi", 48), (J(9, 0), "aina", 60), (J(9, 0), "boss", 500)])
    await a(14, 20); assert rangs_de(0) == [] and rangs_de(1) == [BRONZE[1]] and rangs_de(2) == [] and not s.msgs  # le rôle est mis, sans annonce : rang obtenu bien avant : rien au démarrage
    PASSE.append((J(14, 25), "koffi", 4)); await a(14, 26)
    assert len(s.msgs) == 1 and "<@5> PASSE BRONZE III !" in txt() and "Vient d'atteindre 50 subs cette saison" in txt() and "ARGENT I, à 100 subs" in txt() and s.msgs[0].ping["users"] == [5] and s.msgs[0].fichiers == 1
    await a(14, 28); p.vu.clear(); await a(14, 30); assert len(s.msgs) == 1  # redémarrage : pas de doublon
    p.vu.clear(); PASSE.append((J(14, 32), "aina", 45)); await a(14, 36); assert len(s.msgs) == 2 and "<@6> PASSE ARGENT I !" in txt() and "plus haut rang" in txt() and rangs_de(0) == [BRONZE[1]] and rangs_de(1) == [ARGENT[1]] and VA_ROLE in guild.members[1].roles  # un seul rang à la fois ; arrivé pendant le redémarrage : pas oublié
    await a(15, 2); await a(16, 1); assert len(s.msgs) == 2  # des subs sans nouveau rang : aucun message
    PASSE.append((J(16, 5), "koffi", 50)); s.panne = True
    try: await a(16, 6); assert 0
    except discord.HTTPException: s.panne = False
    await a(16, 8); assert len(s.msgs) == 3 and "<@5> PASSE ARGENT I" in txt()  # envoi raté : on réessaie
    subs.courante = subs.Saison(2, J(16, 10), J(16, 10) + subs.QUINZAINE); PASSE.append((J(16, 20), "koffi", 55)); await a(16, 22)
    assert len(s.msgs) == 4 and "<@5> PASSE BRONZE III" in txt() and rangs_de(0) == [BRONZE[1]] and rangs_de(1) == []  # nouvelle saison : on repart de zéro
    subs.courante = None; await a(16, 24); await a(16, 26); assert len(s.msgs) == 4
    guild.members[0].roles = [VA_ROLE]; PANNE_ROLE.append(1); await a(16, 28); await a(16, 30); assert rangs_de(0) == [] and len(p.averti) == 1  # rôle mal placé : on le dit une fois, le reste continue
    for badge, _ in rangs.RANGS: assert p.dessiner("Jean-Baptiste Emmanuel", badge, 1000)
asyncio.run(test()); print("ok")
