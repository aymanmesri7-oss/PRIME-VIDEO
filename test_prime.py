"""python test_prime.py : PRIME reprend les salons d'argent, sans se connecter à Discord."""
import asyncio
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, MagicMock
import discord, main as v, prime as p, rangs, messages

MOI, ESTELLE = 50, 7
for b in (MOI, ESTELLE):
    messages.EMOJIS[b].update({n: f"<a:{n}:1586164159513366{b:03}>" for n, _ in rangs.RANGS})

class Salon(N):
    async def history(self, limit):
        for m in list(self.msgs): yield m
    async def send(self, view, files, allowed_mentions, silent):
        assert silent and allowed_mentions.to_dict() == {"parse": []}
        m = N(author=N(id=MOI), components=[discord.components._component_factory(c) for c in view.to_components()], jump_url="u", edit=AsyncMock())
        self.msgs.append(m); return m
    def permissions_for(self, _): return discord.Permissions.all()

def monde():
    g = N(emojis=[], me=N(id=MOI), get_role=lambda i: N(mention=f"<@&{i}>"))
    g.channels = [Salon(id=i, name=f"『x』{n}", mention=f"<#{i}>", guild=g, msgs=[]) for i, n in enumerate([*p.SALONS, "les-rangs"])]
    def vieux(s, texte, auteur=ESTELLE):
        c = messages.Brouillon(s, 1, None, texte).cadre()
        m = N(author=N(id=auteur), components=[discord.components._component_factory(c.to_component_dict())])
        m.delete = AsyncMock(side_effect=lambda: s.msgs.remove(m)); s.msgs.append(m); return m
    bots = N(user=N(id=MOI), estelle=N(user=N(id=ESTELLE), get_channel=lambda i: g.channels[i]))
    return g, vieux, bots

async def test():
    g, vieux, bots = monde()
    grille = vieux(g.channels[0], messages.GRILLE); rang = vieux(g.channels[4], "## Obtiens ton rang")
    humain, autre = vieux(g.channels[0], messages.GRILLE, 99), vieux(g.channels[0], "## Autre chose")
    assert (await p.installer(bots, g)).count("✅") == 5
    assert grille.delete.called and rang.delete.called and not humain.delete.called and not autre.delete.called
    assert [sum(m.author.id == MOI for m in s.msgs) for s in g.channels] == [1, 1, 1, 1, 1]
    await p.installer(bots, g)
    assert [sum(m.author.id == MOI for m in s.msgs) for s in g.channels] == [1, 1, 1, 1, 1]  # rejoué : pas de doublon
    assert not any(m.edit.called for s in g.channels for m in s.msgs if m.author.id == MOI)  # rien n'a changé : aucune modification
    vrai = messages.MODELES["Inviter un ami"]
    messages.MODELES["Inviter un ami"] = (*vrai[:2], vrai[2] + "\nnouveau")
    await p.installer(bots, g)
    ami = g.channels[3].msgs[0]; ami.edit.assert_awaited_once(); assert "nouveau" in str(ami.edit.call_args.kwargs["view"].to_components())
    messages.MODELES["Inviter un ami"] = vrai
    it = MagicMock(response=AsyncMock()); await p.BoutonInviter().callback(it)
    assert it.response.send_message.call_args.args == (p.INVITATION,) and p.INVITATION in vrai[2] and "18 ans" not in vrai[2]
    # sans PRIME : Estelle poste l'invitation une fois, puis PRIME la reprend
    g, vieux, bots = monde(); e = N(wait_until_ready=AsyncMock(), get_guild=lambda i: g)
    await p.secours(e); await p.secours(e)
    ami = g.channels[3]; assert len(ami.msgs) == 1 and "discord.gg/RdkKa3yHB" in str(ami.msgs[0].components[0].to_dict())
    # envoi refusé : Estelle garde son message
    g, vieux, bots = monde(); grille = vieux(g.channels[0], messages.GRILLE)
    async def refus(**_): raise discord.HTTPException(MagicMock(status=403, reason=""), "x")
    g.channels[0].send = refus
    assert "❌" in await p.installer(bots, g) and not grille.delete.called
    assert {c.name for c in v.bot.tree.get_commands()} == {"envoyer", "rangs", "installer_video", "installer_liens", "bureaux", "rangs", "demo_parcours"}
    q = p.Prime(v.bot)
    for c in (v.envoyer, v.commande_rangs, v.installer_prime): q.tree.add_command(c)
    assert len(q.tree.get_commands()) == 3 and len(v.bot.tree.get_commands()) == 6

asyncio.run(test()); print("test ok")

# mauvais token PRIME : Estelle continue
async def panne():
    vus = []
    async def estelle(_): await asyncio.sleep(.05); vus.append("estelle finie")
    v.bot.start = estelle; v.PRIME_TOKEN = "faux"
    p.Prime.start = AsyncMock(side_effect=discord.LoginFailure("token refusé"))
    v.os.environ["DISCORD_TOKEN"] = "x"
    p.secours = AsyncMock()
    await v.lancer()
    p.secours.assert_awaited_once()
    assert vus == ["estelle finie"] and p.Prime.start.await_count == 1
asyncio.run(panne()); print("panne ok")
