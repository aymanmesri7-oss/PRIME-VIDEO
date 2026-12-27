"""python test_subs.py : faux PRIME Link en local, jamais le vrai."""
import asyncio, io, os
from datetime import datetime
from types import SimpleNamespace as N
from unittest.mock import AsyncMock
from aiohttp import web
os.environ.update(PRIME_LINK_KEY="x", PRIME_LINK_URL="http://127.0.0.1:8099")
import discord, subs as s

assert [s.prix(n) for n in (0, 499, 500, 699, 700, 800, 999, 1000, 1499, 1500)] == [50, 50, 60, 60, 70, 80, 80, 90, 90, 100]
assert [s.dollars(n * s.prix(n)) for n in (150, 500, 1000, 1500, 1)] == ["75 $", "300 $", "900 $", "1 500 $", "0,50 $"]
S1 = s.Saison(1, datetime(2026, 11, 2, 15, 20, tzinfo=s.PARIS), datetime(2026, 11, 16, 15, 20, tzinfo=s.PARIS))
try: s.saison(); assert False  # panneau pas encore relu : on n'affiche pas n'importe quoi
except s.Erreur: pass
s.courante = None; assert s.saison() is None
s.courante = S1; assert s.saison(datetime(2026, 11, 2, 15, 19, tzinfo=s.PARIS)) is None and s.saison(datetime(2026, 11, 2, 15, 20, tzinfo=s.PARIS)) == S1 == s.saison(datetime(2027, 1, 1, tzinfo=s.PARIS))
vrais, vus = s.carte_subs.dessiner, []
def espion(*a): vus.append(a); return vrais(*a)
s.carte_subs.dessiner = espion
for n in (0, 1, 499, 500, 742, 1499, 1500, 25000):  # tous les paliers, avec et sans rang : l'image sort toujours
    for r in (None, "rang_prime", "rang_or_3"): assert s.carte_subs.Image.open(io.BytesIO(vrais("Jean-Baptiste W", None, r, n, n % 7, s.PALIERS, s.dollars))).size == (1080, 1296)
ROLES = {s.rangs.RANGS[9][1]: "🥇・OR I | 400 subs", s.rangs.RANGS[12][1]: "🥈・ARGENT I | 100 subs", s.rangs.RANGS[13][1]: "BRONZE III | 50 subs"}
g = N(get_role=lambda i: ROLES.get(i) and N(name=ROLES[i])); assert [s.rang(g, n) for n in (49, 50, 120, 400)] == [None, "rang_bronze_3", "rang_argent_1", "rang_or_1"]

M = lambda i, nom, aff, bot=False: N(id=i, name=nom, display_name=aff, bot=bot)
g = N(id=1, members=[M(1, "lucas_229", "Lucas"), M(2, "marie", "Lili"), M(3, "marie2", "Lili"), M(4, "robot", "Zoe", True)])
assert [getattr(s.liens.qui(g, x), "id", None) for x in ("@Lucas_229", "lucas ", "<@2>", "Lili", "marie", "Zoe", "inconnu")] == [1, 1, 2, None, 2, None, None]
appels, SUBS = [], {"updated_at": "2026-12-27T13:30:00Z", "error": None, "total": 130, "today": 7, "ranking": [{"name": "@Koffi229", "subs": 100, "today": 5}, {"name": "koffi229", "subs": 20, "today": 2}, {"name": "inconnu", "subs": 10, "today": 0}, {"name": "neuf", "subs": 0, "today": 0}]}
async def lire(r):
    appels.append((r.query.get("from"), r.query.get("to"))); return web.json_response(SUBS) if r.headers["Authorization"] == "Bearer x" else web.json_response({"error": "non"}, status=401)

RECUS, PANNE, EFFACES = [], {}, []
PRIME = [{"alias": "stella1", "name": "arza57", "url": "u", "destination": "https://onlyfans.com/javi/c1"}]
async def prime_link(r):
    if r.method == "GET": return web.json_response({"links": PRIME})
    if r.method == "DELETE":
        assert r.query["tracking"] == "1"; alias = r.match_info["alias"]
        if PANNE: return web.json_response({"error": "Rien n'est supprimé : plus de crédits"}, status=502)
        PRIME[:] = [l for l in PRIME if l["alias"] != alias]; EFFACES.append(alias); return web.json_response({"tracking_deleted": 1})
    d = await r.json(); RECUS.append(d); PRIME.append({**d, "url": "u/" + d["alias"], "destination": f"https://onlyfans.com/Javi/c{(502, 510, 77, 78)[len(RECUS) - 1]}", **PANNE}); return web.json_response(PRIME[-1], status=201)

def clic(nom, admin=True):
    g = N(get_role=lambda i: ROLES.get(i) and N(name=ROLES[i]), members=[N(name="koffi229")])
    return N(user=N(name=nom, display_name=nom, display_avatar=N(replace=lambda **_: N(read=AsyncMock(side_effect=discord.HTTPException(N(status=404, reason=""), "x"))))), guild=g, channel=N(guild=g), permissions=N(administrator=admin), response=AsyncMock(), followup=AsyncMock(), edit_original_response=AsyncMock())

async def test():
    app = web.Application(); app.router.add_get("/api/v1/subs", lire); app.router.add_route("*", "/api/v1/links", prime_link); app.router.add_route("DELETE", "/api/v1/links/{alias}", prime_link); run = web.AppRunner(app); await run.setup(); await web.TCPSite(run, "127.0.0.1", 8099).start()
    its = [clic("koffi229") for _ in range(5)]; await asyncio.gather(*(s.montrer(i) for i in its))
    k = its[0].followup.send.call_args.kwargs; assert k["ephemeral"] and k["file"].filename == "mes_subs.webp" and "Saison 1, du 02/11 au 16/11" in its[0].followup.send.call_args.args[0]
    assert len(vus) == 5 and vus[0][2:5] == ("rang_argent_1", 120, 7) and vus[0][0].startswith("Koffi")
    assert appels == [("2026-11-02T14:20:00+00:00", "2026-11-16T14:20:00+00:00")] and "Mis à jour <t:1798378200:R>" in its[0].followup.send.call_args.args[0]  # 5 clics, une seule lecture
    i = clic("neuf"); await s.montrer(i); assert i.followup.send.call_args.kwargs.get("file")  # lien tout neuf : 0 sub, mais relié
    i = clic("autre"); await s.montrer(i); assert "pas encore relié" in i.followup.send.call_args.args[0]
    i = clic("boss"); await s.etat(i); r = i.followup.send.call_args.args[0]; assert "✅ Subs lus <t:" in r and "**130** subs, dont **7**" in r and "✅ `koffi229` : 120 subs (+7)" in r and "⚠️ `inconnu`" in r
    SUBS["error"] = "plus de crédits"; i = clic("boss"); await s.etat(i); assert "❌ plus de crédits" in i.followup.send.call_args.args[0]
    # créer-un-lien : une page modèle au hasard, le nom tel quel, jamais de destination envoyée
    L = s.liens; a, b, c = [await L.reponse(n) for n in ("Lucas", " Marie ", "@lucas")]
    assert [(d["name"], d["alias"]) for d in RECUS] == [("Lucas", "stella2"), ("Marie", "stella3")] and "déjà" in c and "⚠️" not in a + b and "u/stella2" in a
    assert all(set(d) == {"from", "alias", "name"} and d["from"] in L.MODELES for d in RECUS)
    PANNE.update(warning="Lien créé sans lien de suivi : plus de crédits"); r = await L.reponse("zed"); assert "plus de crédits" in r and "sans lien de suivi" in r and "u/stella4" in r and len(RECUS) == 3
    PANNE.clear(); PANNE.update(destination="https://onlyfans.com/javi"); r = await L.reponse("zoe"); assert "sans lien de suivi" in r and "onlyfans.com/javi" in r and len(RECUS) == 4
    PANNE.clear(); assert "Colle le pseudo" in await L.reponse(" @ ") and len(RECUS) == 4
    tirages = [L.random.choice(L.MODELES) for _ in range(5000)]; assert len(L.MODELES) == 5 and all(850 < tirages.count(m) < 1150 for m in L.MODELES)
    # supprimer-un-lien : on montre la page et ses subs, on confirme, puis PRIME Link efface les deux
    async def demander(nom):
        f = L.FormulaireSupprimer(); f.nom._value = nom; i = clic("boss"); await f.on_submit(i); return i.followup.send.call_args
    k = await demander(" @LUCAS "); assert "Supprimer Lucas ?" in k.args[0] and "u/stella2" in k.args[0] and "**0 subs**" in k.args[0] and k.kwargs["ephemeral"] and not EFFACES
    v = k.kwargs["view"]; await v.children[1].callback(clic("boss")); assert not EFFACES  # annulé
    v = (await demander("lucas")).kwargs["view"]; PANNE["x"] = 1; i = clic("boss"); await v.children[0].callback(i); assert "Rien n'est supprimé" in i.edit_original_response.call_args.kwargs["content"] and not EFFACES; PANNE.clear()
    v = (await demander("lucas")).kwargs["view"]; i = clic("boss"); await v.children[0].callback(i); await v.children[0].callback(clic("boss")); assert EFFACES == ["stella2"] and "lien de suivi OnlyFans aussi" in i.edit_original_response.call_args.kwargs["content"]
    assert "Aucun lien" in (await demander("lucas")).args[0] and "modèles" in (await demander("arza57")).args[0] and "Écris le nom" in (await demander(" @ ")).args[0] and EFFACES == ["stella2"]
    os.environ["PRIME_LINK_KEY"] = "fausse"; i = clic("boss"); await s.etat(i); assert "refusée" in i.followup.send.call_args.args[0] and "fausse" not in i.followup.send.call_args.args[0]
    i = clic("koffi229"); await s.montrer(i); assert "Petit souci" in i.followup.send.call_args.args[0]
    i = clic("va", admin=False); await s.etat(i); assert not i.followup.send.called
    await run.cleanup()
asyncio.run(test()); print("test ok")
