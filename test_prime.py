"""python test_prime.py : PRIME reprend les salons d'argent, sans se connecter à Discord."""
import asyncio
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, MagicMock
import discord, main as v, prime as p, rangs, messages

MOI, ESTELLE = 50, 7
for b in (MOI, ESTELLE):
    messages.EMOJIS[b].update({n: f"<a:{n}:1586164159513366{b:03}>" for n, _ in rangs.RANGS})

class Salon(N):
    async def history(self, limit, oldest_first=False):
        for m in list(self.msgs): yield m
    async def send(self, texte="", view=None, files=(), allowed_mentions=None, silent=False):
        if texte: self.textes.append(texte); self.msgs.append(N(author=N(id=MOI), components=[], content=texte, edit=AsyncMock())); return
        assert silent and allowed_mentions.to_dict() == {"parse": []}
        m = N(author=N(id=MOI), content="", components=[discord.components._component_factory(c) for c in view.to_components()], jump_url="u", edit=AsyncMock())
        self.msgs.append(m); return m
    def permissions_for(self, _): return discord.Permissions.all()

def monde():
    g = N(emojis=[], me=N(id=MOI), get_role=lambda i: N(mention=f"<@&{i}>"))
    g.channels = [Salon(id=i, name=f"『x』{n}", mention=f"<#{i}>", guild=g, msgs=[], textes=[]) for i, n in enumerate([*p.SALONS, "les-rangs"])]
    def vieux(s, texte, auteur=ESTELLE):
        c = messages.Brouillon(s, 1, None, texte).cadre()
        m = N(author=N(id=auteur), components=[discord.components._component_factory(c.to_component_dict())])
        m.delete = AsyncMock(side_effect=lambda: s.msgs.remove(m)); s.msgs.append(m); return m
    bots = N(user=N(id=MOI), estelle=N(user=N(id=ESTELLE), get_channel=lambda i: g.channels[i]))
    return g, vieux, bots

async def test():
    g, vieux, bots = monde()
    grille = vieux(g.channels[0], messages.GRILLE); rang = vieux(g.channels[-1], "## Obtiens ton rang")
    humain, autre = vieux(g.channels[0], messages.GRILLE, 99), vieux(g.channels[0], "## Autre chose")
    assert (await p.installer(bots, g)).count("✅") == len(p.SALONS) + 1
    assert grille.delete.called and rang.delete.called and not humain.delete.called and not autre.delete.called
    assert [sum(m.author.id == MOI and bool(m.components) for m in s.msgs) for s in g.channels] == [1] * len(g.channels)
    await p.installer(bots, g)
    assert [sum(m.author.id == MOI and bool(m.components) for m in s.msgs) for s in g.channels] == [1] * len(g.channels)  # rejoué : pas de doublon
    assert [s.textes for s in g.channels if s.textes] == [messages.TEXTES_LIEN]  # un par un, une seule fois
    assert not any(m.edit.called for s in g.channels for m in s.msgs if m.author.id == MOI)  # rien n'a changé : aucune modification
    vrai = messages.MODELES["Inviter un ami"]
    messages.MODELES["Inviter un ami"] = (*vrai[:2], vrai[2] + "\nnouveau")
    await p.installer(bots, g)
    ami = g.channels[3].msgs[0]; ami.edit.assert_awaited_once(); assert "nouveau" in str(ami.edit.call_args.kwargs["view"].to_components())
    messages.MODELES["Inviter un ami"] = vrai
    it = MagicMock(response=AsyncMock()); await p.BoutonInviter().callback(it)
    assert it.response.send_message.call_args.args == (p.INVITATION,) and p.INVITATION in vrai[2] and "18 ans" not in vrai[2]
    # les étapes sont renumérotées : le message est modifié, pas doublé ; plus de vidéo dans « lien »
    g, vieux, bots = monde(); warm = next(s for s in g.channels if s.name.endswith("le-warm-up")); av = vieux(warm, "## :prime_fusee: ÉTAPE 3 : LE WARM-UP", MOI); av.edit = AsyncMock(); await p.installer(bots, g)
    assert warm.msgs == [av]; ed = av.edit.call_args.kwargs; assert "ÉTAPE 2 : LE WARM-UP" in str(ed["view"].to_components()) and "étape 3 :" in str(ed["view"].to_components())
    lien = next(s for s in g.channels if s.name.endswith("』lien")); assert ".mp4" not in str(lien.msgs[0].components[0].to_dict()) and "vidéo" not in str(lien.msgs[0].components[0].to_dict())
    # sans PRIME : Estelle poste l'invitation une fois, puis PRIME la reprend
    g, vieux, bots = monde(); e = N(wait_until_ready=AsyncMock(), get_guild=lambda i: g)
    await p.secours(e); await p.secours(e)
    ami = g.channels[3]; assert len(ami.msgs) == 1 and "discord.gg/RdkKa3yHB" in str(ami.msgs[0].components[0].to_dict())
    # PRIME reprend la présentation à l'identique, avec ses emojis à lui
    g, vieux, bots = monde(); s = g.channels[0]; ex = "Bienvenue chez PRIME"; coul, ban, txt = messages.MODELES[ex]
    messages.EMOJIS[ESTELLE]["or_diamant"], messages.EMOJIS[MOI]["or_diamant"] = "<a:or_diamant:111>", "<a:or_diamant:222>"
    d = messages.Brouillon(N(guild=N(emojis=[], me=N(id=ESTELLE), channels=[])), coul, (ban, b"i"), txt.replace(":prime_", ":or_") + " modifié"); d.video = ("bienvenue.mp4", b"v"); d.bouton, d.lien = "Passer mon entretien", "https://discord.com/channels/1/2"
    cad = d.cadre().to_component_dict()
    for c in cad["components"]:
        for i in c.get("items", []): i["media"]["url"] = "https://cdn.discordapp.com/attachments/1/2/" + i["media"]["url"][13:] + "?ex=1&hm=2"
    e = N(author=N(id=ESTELLE), components=[discord.components._component_factory(cad)]); e.delete = AsyncMock(side_effect=lambda: s.msgs.remove(e)); s.msgs.append(e)
    bots.get_channel = bots.estelle.get_channel = lambda i: s; bots.http = N(get_from_cdn=AsyncMock(return_value=b"x")); envoi = s.send
    async def refus(**_): raise discord.HTTPException(MagicMock(status=403, reason=""), "x")
    s.send = refus
    try: await p.reprendre(bots, *p.PRESENTATION); assert 0
    except discord.HTTPException: assert s.msgs == [e]  # refusé : celui d'Estelle reste
    s.send = envoi; assert "✅" in await p.reprendre(bots, *p.PRESENTATION); n, = s.msgs; assert n.author.id == MOI
    recu = p.contenu([n.components[0].to_dict()]); assert recu == [x.replace(":111>", ":222>") for x in p.contenu([cad])] and "modifié" in str(recu) and ":222>" in str(recu)
    assert "rien" in await p.reprendre(bots, *p.PRESENTATION) and s.msgs == [n]  # rejoué : rien ne bouge
    # Estelle tient ses salons sur les deux serveurs
    g, vieux, bots = monde(); ids = list(p.ESTELLE); g.channels = [Salon(id=i, name=n, mention=f"<#{i}>", guild=g, msgs=[], textes=[]) for i, n in zip(ids, ("ami", "『』qui-t-a-invité", "flex", "gagnantes", "story", "suggestions"))]
    fich = lambda n, w=900, t="image/png", z=9: N(filename=n, width=w, height=1600, content_type=t, size=z, to_file=AsyncMock(return_value=n))
    story = g.channels[-2]; g.filesize_limit = 100; story.msgs = [N(author=N(id=99, bot=False), components=[], attachments=[fich(f"{i}.png") for i in range(8)] + [fich("banniere.png", 9000), fich("v.mp4", t="video/mp4"), fich("lourd.png", z=500)])]
    envoyer, recus = story.send, []
    async def send(view=None, files=(), silent=False, **k):
        if view: m = await envoyer(view=view, files=files, silent=silent, **k); m.attachments = []; return m
        recus.append(files); story.msgs.append(N(author=N(id=MOI, bot=True), components=[], attachments=[N(filename=f) for f in files]))
    story.send = send
    e = N(user=N(id=MOI), get_channel=lambda i: next(s for s in g.channels if s.id == i))
    await p.tenir(e); await p.tenir(e)  # rejoué : pas de doublon
    assert [len(s.msgs) for s in g.channels] == [1, 1, 1, 1, 4, 1] and not any(s.msgs[0].edit.called for s in g.channels if s is not story)
    assert recus == [[f"{i}.png" for i in range(6)], ["6.png", "7.png"]] and "TA STORY" in str(story.msgs[1].components[0].to_dict())  # chaque image une fois, sous la bannière
    par, qui, *_ = [str(s.msgs[0].components[0].to_dict()) for s in g.channels[:2]]
    assert "prime_inviter" in par and "0,10 $" in par and "avoir passé ton entretien" in par and "prime_parrain'" in qui and "prime_parrain_personne" in qui
    # envoi refusé : Estelle garde son message
    g, vieux, bots = monde(); grille = vieux(g.channels[0], messages.GRILLE)
    async def refus(**_): raise discord.HTTPException(MagicMock(status=403, reason=""), "x")
    g.channels[0].send = refus
    assert "❌" in await p.installer(bots, g) and not grille.delete.called
    assert {c.name for c in v.bot.tree.get_commands()} == {"envoyer", "rangs", "installer_video", "installer_liens", "bureaux"}
    q = p.Prime(v.bot)
    for c in (v.envoyer, v.commande_rangs, v.installer_prime): q.tree.add_command(c)
    assert len(q.tree.get_commands()) == 3 and len(v.bot.tree.get_commands()) == 5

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
