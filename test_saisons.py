"""python test_saisons.py : le panneau des saisons, avec un faux salon."""
import asyncio, os
from datetime import datetime, timedelta
from types import SimpleNamespace as N
from unittest.mock import AsyncMock
os.environ["SAISON_CODE"] = "diamant é1"
import saisons as p, subs
D = lambda j, h=0, m=1, a=2027: datetime(a, m, j, h, tzinfo=subs.PARIS)
T = D(27, 15, 12, 2026)

def refuse(f, *x):
    try: f(*x)
    except subs.Erreur: return True

assert p.lire_date(" ", T) == T and p.lire_date("04/01/2027 18:30", T) == D(4, 18) + timedelta(minutes=30) and p.lire_date("4/1", T) == D(4) and p.lire_date("28/12 9h", T) == D(28, 9, 12, 2026)
assert all(refuse(p.lire_date, x, T) for x in ("demain", "31/02/2027", "04/01/2027 25:00"))
s1 = p.demarrer(None, T, T); assert s1 == subs.Saison(1, T, D(10, 15))  # 2 semaines, à la même heure
assert refuse(p.demarrer, s1, T, T)  # déjà en cours
fini = p.arreter(s1, D(30, 9, 12, 2026), D(30, 9, 12, 2026)); assert fini.fin == D(30, 9, 12, 2026) and p.arreter(s1, D(8), T).fin == D(8)
assert refuse(p.arreter, fini, D(2), D(2)) and refuse(p.arreter, None, T, T) and refuse(p.arreter, s1, T - timedelta(days=1), T)
assert refuse(p.demarrer, fini, D(29, 0, 12, 2026), D(2)) and p.demarrer(fini, D(2), D(2)).numero == 2  # jamais deux saisons sur les mêmes jours
futur = p.demarrer(fini, D(4, 18), D(2)); assert p.demarrer(futur, D(5), D(3)) == subs.Saison(2, D(5), D(19)) and refuse(p.arreter, futur, D(3), D(3))  # programmée : on change sa date
for s in (s1, fini, futur): assert p.relire(str(p.texte(s, D(3)))) == s
assert p.relire(p.texte(None, T)) is None and [p.etat(futur, d) for d in (D(3), D(5), D(18, 18))] == ["SAISON 2 PROGRAMMÉE", "SAISON 2 EN COURS", "SAISON 2 TERMINÉE"]
assert p.code_bon(" diamant é1 ") and not p.code_bon("") and not p.code_bon("Diamant é1")

async def test():
    msgs = []; guild = N(emojis=[], channels=[], me=N(id=1))
    async def history(limit):
        for m in msgs: yield m
    async def send(view, files, silent):
        m = N(author=N(id=1), channel=salon, components=[]); poser(m, view); m.edit = AsyncMock(side_effect=lambda view, attachments: poser(m, view)); msgs.append(m); return m
    poser = lambda m, view: setattr(m, "components", [N(to_dict=lambda: view.to_components())])
    salon = N(name="『🏁』saison", guild=guild, mention="", history=history, send=send); prime = N(user=N(id=1))
    await p.tenir(prime, guild); assert not msgs and subs.courante is ...  # pas de salon
    guild.channels.append(salon); await p.tenir(prime, guild); assert len(msgs) == 1 and subs.courante is None and "AUCUNE SAISON" in str(msgs[0].components[0].to_dict())
    async def valider(action, quand, code, admin=True):
        f = p.Formulaire("x", action); f.quand._value, f.code._value = quand, code
        i = N(permissions=N(administrator=admin), response=AsyncMock(), followup=AsyncMock()); await f.on_submit(i); return i.followup.send.call_args and i.followup.send.call_args.args[0]
    assert "Mauvais code" in await valider(p.demarrer, "", "faux") and await valider(p.demarrer, "", "diamant é1", admin=False) is None and subs.courante is None
    assert "SAISON 1 EN COURS" in await valider(p.demarrer, "", "diamant é1") and subs.courante.fin - subs.courante.debut == timedelta(days=14)
    garde = subs.courante; assert "en cours" in await valider(p.demarrer, "", "diamant é1")
    msgs[0].edit.side_effect = p.discord.HTTPException(N(status=500, reason=""), "x"); assert "Rien n'a changé" in await valider(p.arreter, "", "diamant é1") and subs.courante == garde
    msgs[0].edit.side_effect = lambda view, attachments: poser(msgs[0], view)
    p.poste.clear(); subs.courante = ...; await p.tenir(prime, guild); assert subs.courante == garde and len(msgs) == 1  # redémarrage : la saison est relue, pas de doublon
    assert "SAISON 1 TERMINÉE" in await valider(p.arreter, "", "diamant é1")
    del os.environ["SAISON_CODE"]; assert "SAISON_CODE" in await valider(p.demarrer, "", "")
asyncio.run(test()); print("test ok")
