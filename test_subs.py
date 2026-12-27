"""python test_subs.py : faux serveur Infloww en local, jamais le vrai."""
import asyncio, io, os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as N
from unittest.mock import AsyncMock
from aiohttp import web
os.environ.pop("PRIME_LINK_KEY", None); os.environ.update(PRIME_LINK_URL="http://127.0.0.1:8099", INFLOWW_URL="http://127.0.0.1:8099/v1", INFLOWW_KEY="cle-test", INFLOWW_OID="1", SAISON_DEBUT="2026-11-02")
import discord, subs as s

assert [s.prix(n) for n in (0, 499, 500, 699, 700, 800, 999, 1000, 1499, 1500)] == [50, 50, 60, 60, 70, 80, 80, 90, 90, 100]
assert [s.dollars(n * s.prix(n)) for n in (150, 500, 1000, 1500, 1)] == ["75 $", "300 $", "900 $", "1 500 $", "0,50 $"]
deb, fin = s.saison(datetime(2026, 11, 16, 0, 0, tzinfo=s.PARIS)); assert (deb.day, fin.day) == (16, 30)
assert s.saison(datetime(2026, 11, 15, 23, 59, tzinfo=s.PARIS))[0].day == 2 and s.saison(datetime(2026, 11, 1, tzinfo=s.PARIS)) is None
assert s.date("1772448835447") == s.date("2026-03-02T10:53:55.447Z")
vrais, vus = s.carte_subs.dessiner, []
def espion(*a): vus.append(a); return vrais(*a)
s.carte_subs.dessiner = espion
for n in (0, 1, 499, 500, 742, 1499, 1500, 25000):  # tous les paliers, avec et sans rang : l'image sort toujours
    for r in (None, "rang_prime", "rang_or_3"): assert s.carte_subs.Image.open(io.BytesIO(vrais("Jean-Baptiste W", None, r, n, n % 7, s.PALIERS, s.dollars))).size == (1080, 1296)
ROLES = {s.rangs.RANGS[9][1]: "🥇・OR I | 400 subs", s.rangs.RANGS[12][1]: "🥈・ARGENT I | 100 subs", s.rangs.RANGS[13][1]: "BRONZE III | 50 subs"}
g = N(get_role=lambda i: ROLES.get(i) and N(name=ROLES[i])); assert [s.rang(g, n) for n in (49, 50, 120, 400)] == [None, "rang_bronze_3", "rang_argent_1", "rang_or_1"]

garde = {k: os.environ.pop(k) for k in ("INFLOWW_KEY", "INFLOWW_OID")}
assert s.cle() == s.oid() == ""
os.environ["INFLOWW_TOKEN"] = "= st_ifw_12345678901234569abc "; assert s.cle() == "st_ifw_12345678901234569abc" and s.oid() == "1234567890123456"
del os.environ["INFLOWW_TOKEN"]; os.environ.update(garde)
M = lambda i, nom, aff, bot=False: N(id=i, name=nom, display_name=aff, bot=bot)
g = N(id=1, members=[M(1, "lucas_229", "Lucas"), M(2, "marie", "Lili"), M(3, "marie2", "Lili"), M(4, "robot", "Zoe", True)])
assert [getattr(s.liens.qui(g, x), "id", None) for x in ("@Lucas_229", "lucas ", "<@2>", "Lili", "marie", "Zoe", "inconnu")] == [1, 1, 2, None, 2, None, None]
appels, modeles = [], [{"id": "9", "userName": "Javi"}]
debut = s.saison()[0].astimezone(timezone.utc); ms = lambda d: str(int(d.timestamp() * 1000))
FANS = [{"fanId": f"f{i}", "subscribedTime": ms(debut + timedelta(minutes=i))} for i in range(120)]
FANS += [{"fanId": "vieux", "subscribedTime": (debut - timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")}, {"fanId": "f1", "subscribedTime": ms(debut)}]
async def repondre(r):
    if r.headers.get("Authorization") != "cle-test" or r.headers["x-oid"] != "1": return web.json_response({"errorMessage": "invalid api key"}, status=401)
    q, ou = r.query, r.path.rsplit("/", 1)[-1]; appels.append(ou)
    if ou == "links":
        assert int(q["endTime"]) - int(q["startTime"]) <= 31 * 86400_000 and q["linkType"] == "TRACKING" and q["creatorId"] == "9"
        return web.json_response({"data": {"list": [{"id": 3, "name": " @Koffi229 ", "subCount": 121}, {"id": 4, "name": "inconnu", "subCount": 2}, {"id": 5, "name": "va10", "code": 510}, {"id": 6, "name": "VA2", "code": "c502"}]}, "hasMore": False})
    liste = modeles if ou == "creators" else FANS if q["linkId"] == "3" else []
    i = int(q.get("cursor") or 0); return web.json_response({"data": {"list": liste[i:i + 100]}, "hasMore": i + 100 < len(liste), "cursor": str(i + 100)})

RECUS, PANNE = [], {}
PRIME = [{"alias": "stella1", "name": "arza57", "url": "u", "destination": "https://onlyfans.com/javi/c1"}]
async def prime_link(r):
    if r.method == "GET": return web.json_response({"links": PRIME})
    d = await r.json(); RECUS.append(d); PRIME.append({**d, "url": "u/" + d["alias"], "destination": f"https://onlyfans.com/Javi/c{(502, 510, 77, 78)[len(RECUS) - 1]}", **PANNE}); return web.json_response(PRIME[-1], status=201)

def clic(nom, admin=True):
    g = N(get_role=lambda i: ROLES.get(i) and N(name=ROLES[i]), members=[N(name="koffi229")])
    return N(user=N(name=nom, display_name=nom, display_avatar=N(replace=lambda **_: N(read=AsyncMock(side_effect=discord.HTTPException(N(status=404, reason=""), "x"))))), guild=g, channel=N(guild=g), permissions=N(administrator=admin), response=AsyncMock(), followup=AsyncMock())

async def test():
    app = web.Application(); app.router.add_get("/v1/{x}", repondre); app.router.add_route("*", "/api/v1/links", prime_link); run = web.AppRunner(app); await run.setup(); await web.TCPSite(run, "127.0.0.1", 8099).start()
    its = [clic("koffi229") for _ in range(5)]; await asyncio.gather(*(s.montrer(i) for i in its))
    k = its[0].followup.send.call_args.kwargs; assert k["ephemeral"] and k["file"].filename == "mes_subs.webp" and "Du " in its[0].followup.send.call_args.args[0]
    assert len(vus) == 5 and vus[0][2:4] == ("rang_argent_1", 120) and vus[0][0].startswith("Koffi")
    assert appels.count("creators") == 1 and appels.count("linkfans") == 2  # 5 clics, une seule lecture (2 pages)
    i = clic("autre"); await s.montrer(i); assert "pas encore relié" in i.followup.send.call_args.args[0]
    i = clic("boss"); await s.etat(i); t = i.followup.send.call_args.args[0]; assert "Javi" in t and "✅ `koffi229`" in t and "libres pour les prochains VA : **2**" in t and "⚠️ `inconnu`" in t
    # créer-un-lien : une page modèle au hasard, le nom tel quel, jamais de destination envoyée
    os.environ["PRIME_LINK_KEY"] = "x"; L = s.liens; a, b, c = [await L.reponse(n) for n in ("Lucas", " Marie ", "@lucas")]
    assert [(d["name"], d["alias"]) for d in RECUS] == [("Lucas", "stella2"), ("Marie", "stella3")] and "déjà" in c and "⚠️" not in a + b and "u/stella2" in a
    assert all(set(d) == {"from", "alias", "name"} and d["from"] in L.MODELES for d in RECUS)
    PANNE.update(warning="Lien créé sans lien de suivi : plus de crédits"); r = await L.reponse("zed"); assert "plus de crédits" in r and "sans lien de suivi" in r and "u/stella4" in r and len(RECUS) == 3
    PANNE.clear(); PANNE.update(destination="https://onlyfans.com/javi"); r = await L.reponse("zoe"); assert "sans lien de suivi" in r and "onlyfans.com/javi" in r and len(RECUS) == 4
    PANNE.clear(); assert "Colle le pseudo" in await L.reponse(" @ ") and len(RECUS) == 4
    tirages = [L.random.choice(L.MODELES) for _ in range(5000)]; assert len(L.MODELES) == 5 and all(850 < tirages.count(m) < 1150 for m in L.MODELES)
    FANS_AVANT = appels.count("linkfans"); assert await s.compter("lucas", None) == [] and appels.count("linkfans") == FANS_AVANT + 1  # relié par PRIME Link
    assert await s.compter("koffi229", None) and await s.compter("arza57", None) is None
    i = clic("boss"); await s.etat(i); t = i.followup.send.call_args.args[0]; assert "VA : **0**" in t and "`lucas`" in t and "`marie`" in t
    modeles.clear(); i = clic("boss"); await s.etat(i); assert "aucun compte" in i.followup.send.call_args.args[0]
    os.environ["INFLOWW_KEY"] = "fausse"; i = clic("boss"); await s.etat(i); assert "refusée" in i.followup.send.call_args.args[0] and "fausse" not in i.followup.send.call_args.args[0]
    i = clic("koffi229"); await s.montrer(i); assert "Petit souci" in i.followup.send.call_args.args[0]
    i = clic("va", admin=False); await s.etat(i); assert not i.followup.send.called
    await run.cleanup()
asyncio.run(test()); print("test ok")
