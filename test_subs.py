"""python test_subs.py : faux serveur Infloww en local, jamais le vrai."""
import asyncio, os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as N
from unittest.mock import AsyncMock
from aiohttp import web
os.environ.update(INFLOWW_URL="http://127.0.0.1:8099/v1", INFLOWW_KEY="cle-test", INFLOWW_OID="1", SAISON_DEBUT="2026-11-02")
import discord, messages, subs as s

assert [s.prix(n) for n in (0, 499, 500, 699, 700, 800, 999, 1000, 1499, 1500)] == [50, 50, 60, 60, 70, 80, 80, 90, 90, 100]
assert [s.dollars(n * s.prix(n)) for n in (150, 500, 1000, 1500, 1)] == ["75 $", "300 $", "900 $", "1500 $", "0,50 $"]
deb, fin = s.saison(datetime(2026, 11, 16, 0, 0, tzinfo=s.PARIS)); assert (deb.day, fin.day) == (16, 30)
assert s.saison(datetime(2026, 11, 15, 23, 59, tzinfo=s.PARIS))[0].day == 2 and s.saison(datetime(2026, 11, 1, tzinfo=s.PARIS)) is None
assert s.date("1772448835447") == s.date("2026-03-02T10:53:55.447Z")
assert "Encore 1 sub**" in s.texte(499, None) and "300 $" in s.texte(499, None) and "maximum" in s.texte(1500, None) and "1 SUB\n" in s.texte(1, None)

appels, modeles = [], [{"id": "9", "userName": "javi"}]
debut = s.saison()[0].astimezone(timezone.utc); ms = lambda d: str(int(d.timestamp() * 1000))
FANS = [{"fanId": f"f{i}", "subscribedTime": ms(debut + timedelta(minutes=i))} for i in range(120)]
FANS += [{"fanId": "vieux", "subscribedTime": (debut - timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")}, {"fanId": "f1", "subscribedTime": ms(debut)}]
async def repondre(r):
    if r.headers.get("Authorization") != "cle-test" or r.headers["x-oid"] != "1": return web.json_response({"errorMessage": "invalid api key"}, status=401)
    q, ou = r.query, r.path.rsplit("/", 1)[-1]; appels.append(ou)
    if ou == "links":
        assert int(q["endTime"]) - int(q["startTime"]) <= 31 * 86400_000 and q["linkType"] == "TRACKING" and q["creatorId"] == "9"
        return web.json_response({"data": {"list": [{"id": 3, "name": " @Koffi229 ", "subCount": 121}, {"id": 4, "name": "inconnu", "subCount": 2}]}, "hasMore": False})
    liste = modeles if ou == "creators" else FANS if q["linkId"] == "3" else []
    i = int(q.get("cursor") or 0); return web.json_response({"data": {"list": liste[i:i + 100]}, "hasMore": i + 100 < len(liste), "cursor": str(i + 100)})

def clic(nom, admin=True):
    g = N(emojis=[], me=N(id=1), channels=[], members=[N(name="koffi229")])
    return N(user=N(name=nom), guild=g, channel=N(guild=g), permissions=N(administrator=admin), response=AsyncMock(), followup=AsyncMock())

async def test():
    app = web.Application(); app.router.add_get("/v1/{x}", repondre); run = web.AppRunner(app); await run.setup(); await web.TCPSite(run, "127.0.0.1", 8099).start()
    its = [clic("koffi229") for _ in range(5)]; await asyncio.gather(*(s.montrer(i) for i in its))
    vue = str(its[0].followup.send.call_args.kwargs["view"].to_components()); assert "120 SUBS" in vue and "60 $" in vue and its[0].followup.send.call_args.kwargs["ephemeral"]
    assert appels.count("creators") == 1 and appels.count("linkfans") == 2  # 5 clics, une seule lecture (2 pages)
    i = clic("autre"); await s.montrer(i); assert "pas encore relié" in i.followup.send.call_args.args[0]
    i = clic("boss"); await s.etat(i); t = i.followup.send.call_args.args[0]; assert "javi" in t and "✅ ` @Koffi229 `" in t and "⚠️ `inconnu`" in t
    modeles.clear(); i = clic("boss"); await s.etat(i); assert "aucun compte" in i.followup.send.call_args.args[0]
    os.environ["INFLOWW_KEY"] = "fausse"; i = clic("boss"); await s.etat(i); assert "refusée" in i.followup.send.call_args.args[0] and "fausse" not in i.followup.send.call_args.args[0]
    i = clic("koffi229"); await s.montrer(i); assert "Petit souci" in i.followup.send.call_args.args[0]
    i = clic("va", admin=False); await s.etat(i); assert not i.followup.send.called
    await run.cleanup()
asyncio.run(test()); print("test ok")
