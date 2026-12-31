"""python test_arrivee.py : arrivée et départ d'un VA, sans se connecter à Discord."""
import asyncio
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, MagicMock
import discord, invitation, arrivee as a, bureau, liens, main, prime, rangs

b_poster = bureau.poster = AsyncMock(return_value=True); bureau.ma_video = AsyncMock(return_value=("video.mp4", b"x")); bureau.carte = AsyncMock(return_value=b"img")
bureau.estelle = N(get_guild=lambda i: g)
perms = lambda adm=False: N(administrator=adm)
role = lambda i, nom, pos, adm=False: N(id=i, name=nom, position=pos, managed=False, permissions=perms(adm), members=[])
refus = discord.HTTPException(MagicMock(status=403, reason=""), "x")

class VA(N):
    __hash__ = object.__hash__

def serveur():
    global g
    g = MagicMock(); g.id = rangs.SERVEUR_ID; g.emojis = []; g.categories = []
    g.default_role = MagicMock(spec=discord.Role, id=1); g.me = VA(id=50, bot=True)
    g.text_channels = []; g.channels = g.text_channels; g.gens = {bureau.MANAGER_ID: VA(id=bureau.MANAGER_ID, bot=False), 50: g.me}
    g.get_member = g.gens.get
    async def fm(i): return g.gens[i]
    g.fetch_member = fm
    g.roles = [role(5, "MANAGER VA", 9), role(6, "🌱・VA", 2), role(7, "CEO VA", 1, True), role(8, "NOUVEAU", 1)]
    async def cat(nom):
        c = N(name=nom, channels=[]); g.categories.append(c); return c
    g.create_category = AsyncMock(side_effect=cat)
    async def salon(nom, category=None, overwrites=None):
        s = N(id=len(g.text_channels) + 100, name=nom, position=len(g.text_channels), jump_url="https://discord.com/channels/1/2", category=category, overwrites=overwrites or {}, mention=f"<#{nom}>", guild=g, send=AsyncMock(), delete=AsyncMock())
        if category: category.channels.append(s)
        g.text_channels.append(s); return s
    g.get_channel = lambda i: next((s for s in g.text_channels if s.id == i), None)
    g.create_text_channel = AsyncMock(side_effect=salon); return g

def va(i, nom, bot=False):
    v = VA(id=i, name=nom, display_name=nom, bot=bot, roles=[], joined_at=None, guild=g, mention=f"<@{i}>", add_roles=AsyncMock(), send=AsyncMock(), guild_permissions=perms()); g.gens[i] = v; return v

async def test():
    g = serveur(); bienvenue = await g.create_text_channel("『👋』bienvenue"); admin = await g.create_text_channel(liens.SALON); quest = await g.create_text_channel("『』qui-t-a-invité")
    k = va(3, "Koffi")
    await asyncio.gather(a.accueillir(k), a.accueillir(k))  # deux signaux pour la même arrivée : un seul bureau
    s, = [s for s in g.text_channels if s.name.startswith("🏠")]
    assert s.name == "🏠・koffi" and s.category.name == a.CATEGORIE and s.overwrites[g.default_role].view_channel is False and s.overwrites[k].send_messages and len(s.overwrites) == 4
    assert k.add_roles.call_args.args[0].id == 6 and b_poster.await_args.kwargs == {"prevenir": True}  # le rôle VA simple, pas manager ni admin
    assert bienvenue.send.await_count == 2 and not quest.send.called and "invité par" not in str(bienvenue.send.call_args.kwargs["view"].to_components()); assert "prime_parrain" in str(s.send.call_args_list[0].kwargs["view"].to_components()) and s.send.await_count == 2; assert k.send.await_count == 2 and "OUVRIR MON BUREAU" in str(k.send.call_args.kwargs["view"].to_components()) and [f.filename for f in k.send.call_args.kwargs["files"]] == [a.IMAGE]  # la bienvenue part à chaque arrivée, sans attendre sa réponse
    k2 = va(4, "Koffi"); await a.accueillir(k2); assert a.bureau_de(g, 4) is not s  # même prénom : son propre bureau
    for i in range(10, 29): await a.accueillir(va(i, f"v{i}"))
    assert [len(c.channels) for c in g.categories] == [20, 1] and g.categories[1].name.endswith(" 2")
    n = len(g.text_channels); await a.accueillir(va(60, "bot", True)); autre = va(61, "x"); autre.guild = N(id=9); await a.accueillir(autre); assert len(g.text_channels) == n
    tous = g.text_channels[:]; g.text_channels[:] = [s for s in tous if not s.name.startswith("🏠")]; sauve = g.categories[:]; g.categories[:] = [N(name="◆━━ 📁 TON BUREAU ━━◆", channels=[])]
    assert await a.categorie(g) is g.categories[0]; g.text_channels[:] = tous; g.categories[:] = sauve  # tous les bureaux supprimés : on garde la même catégorie
    # départs
    await a.depart(g, 3); s.delete.assert_awaited_once(); a.bureau_de(g, 4).delete.assert_not_called()
    a.bureau_de(g, 4).overwrites[k] = 0; await a.depart(g, 4); a.bureau_de(g, 4).delete.assert_not_called()  # un autre humain est dedans
    await a.depart(g, bureau.MANAGER_ID); await a.depart(g, 999); assert sum(x.delete.await_count for x in g.text_channels) == 1
    # permissions manquantes : les admins sont prévenus, le reste continue
    admin.send.reset_mock(); z = va(70, "Zoe"); z.add_roles.side_effect = refus; await a.accueillir(z); assert "Rôle" in admin.send.call_args.args[0] and a.bureau_de(g, 70)
    g.create_text_channel.side_effect = refus; await a.accueillir(va(71, "Lea")); bienvenue.send.reset_mock(); await a.accueillir(va(72, "Leo")); assert any("Gérer les salons" in c.args[0] for c in admin.send.call_args_list) and bienvenue.send.called  # bienvenue même sans bureau
    g.create_text_channel.side_effect = None; g.create_text_channel.side_effect = refus; y = va(73, "Yao"); await a.accueillir(y); y.add_roles.assert_awaited_once()  # le rôle VA est donné même si le bureau échoue
    y.roles = [g.roles[1]]; await a.accueillir(y); y.add_roles.assert_awaited_once()  # déjà VA : rien à redonner
    # /bureaux rattrape ceux qui n'ont pas de bureau, sans annonce
    g = serveur(); r = va(3, "Koffi"); chef = va(4, "Boss"); chef.guild_permissions = perms(True); g.roles[1].members = [r, chef]
    bureau.parleur = N(get_guild=lambda i: g); assert await a.rattraper(g) == 1 and await a.rattraper(g) == 0
    # qui t'a invité : une seule réponse, PRIME souhaite la bienvenue avec la vidéo, Estelle note le parrainage
    g = serveur(); g.me = VA(id=50, bot=True); pl = await g.create_text_channel("『👋』bienvenue"); par = await g.create_text_channel("『🎁』parrainage"); jr = await g.create_text_channel("『』discussion"); q = await g.create_text_channel("『』qui-t-a-invité"); adm = await g.create_text_channel(liens.SALON)
    bureau.parleur = N(get_guild=lambda i: g); w, ami = va(80, "Max"), va(81, "Koffi"); postes = []
    async def envoi(view, files, allowed_mentions): 
        m = N(author=N(id=50), components=[discord.components._component_factory(c) for c in view.to_components()])
        async def edit(view, attachments, allowed_mentions): m.components = [discord.components._component_factory(c) for c in view.to_components()]; m.noms = [f.filename for f in attachments]
        m.edit = edit; postes.append(m)
    async def hist(limit):
        for m in postes: yield m
    pl.send = AsyncMock(side_effect=envoi); pl.history = hist
    appel, autre = N(author=N(id=50), mentions=[w], components=[], delete=AsyncMock()), N(author=N(id=50), mentions=[ami], components=[], delete=AsyncMock())
    async def appels(limit):
        for m in (appel, autre): yield m
    q.history = appels; clic = lambda: N(user=w, channel=q, guild=g, response=AsyncMock(), followup=AsyncMock())
    for faux in (w, va(82, "bot", True)): i = clic(); await invitation.repondre(i, faux); i.response.send_message.assert_awaited_once()
    assert not postes and not jr.send.called; await a.souhaiter(w, None); assert "invité par" not in str(postes[0].components[0].to_dict()); w.send.assert_not_called()  # rien en privé sur INSTAGRAM
    await invitation.repondre(clic(), None); assert len(postes) == 1  # « personne » : sa bienvenue suffit, il peut encore se corriger
    await asyncio.gather(invitation.repondre(clic(), ami), invitation.repondre(clic(), ami))  # double clic
    assert not par.send.called and len(postes) == 1 and jr.send.await_count == 1 and postes[0].noms == [a.IMAGE] and "vidéo" not in str(postes[0].components[0].to_dict())
    txt = str(postes[0].components[0].to_dict()); assert "BIENVENUE <@80>" in txt and "invité par <@81>" in txt and "<@81>" in str(jr.send.call_args.kwargs["view"].to_components())
    # dans son bureau : la question s'efface après la réponse, et l'équipe ne peut pas répondre à sa place
    chez = await g.create_text_channel("🏠・max", overwrites={w: 1}); ic = clic(); ic.channel, ic.message = chez, N(delete=AsyncMock()); ic.user = ami
    await invitation.repondre(ic, w); assert "C'est au VA" in ic.response.send_message.call_args.args[0] and not ic.message.delete.called
    ic.user = w; await invitation.repondre(ic, None); ic.message.delete.assert_awaited_once()
    # les anciens appels publics passent dans le bureau
    public = N(author=N(id=77), components=[], content="👆 <@80> dis-nous **qui t'a invité**", mentions=[w], delete=AsyncMock())
    async def vieux(limit): yield public
    q.history = vieux; await invitation.demenager(N(user=N(id=77), get_guild=lambda i: g)); public.delete.assert_awaited_once(); assert "prime_parrain" in str(chez.send.call_args.kwargs["view"].to_components())
    postes.clear(); await invitation.repondre(clic(), None); assert "invité par" not in str(postes[0].components[0].to_dict()) and jr.send.await_count == 1  # venu tout seul
    pl.send.side_effect = refus; postes.clear(); i = clic(); await invitation.repondre(i, ami); assert jr.send.await_count == 1 and adm.send.called and "réessaie" in i.followup.send.call_args.args[0]
    # PRIME | RECRUTEMENT : PRIME souhaite la bienvenue (il y a une vidéo), sans créer de bureau
    rec = serveur(); rec.id = a.RECRUTEMENT_ID; rec.roles.append(role(9, "⏳・𝐄𝐧 𝐚𝐭𝐭𝐞𝐧𝐭𝐞", 1)); pl = await rec.create_text_channel("『💭』général"); qui = await rec.create_text_channel("╰-➤{ 🔊 ENTRETIEN }")
    w = va(80, "Max")
    p = prime.Prime(None); await p.on_member_join(w); await p.on_member_join(va(81, "bot", True))
    pl.send.assert_awaited_once(); txt = str(pl.send.call_args.kwargs["view"].to_components()); assert "BIENVENUE <@80>" in txt and qui.mention in txt
    assert len(rec.text_channels) == 2 and w.add_roles.await_args.args[0].id == 9 and w.add_roles.await_count == 1  # le rôle « en attente »
    assert [f.filename for f in pl.send.call_args.kwargs["files"]] == ["bienvenue.webp", "bienvenue_v4.mp4"]
    # la même bienvenue part aussi en privé ; MP fermés : celle du salon part quand même
    w.send.assert_awaited_once(); prive = w.send.call_args.kwargs; assert str(prive["view"].to_components()) == txt and [f.filename for f in prive["files"]] == ["bienvenue.webp", "bienvenue_v4.mp4"] and all(f.fp.read(1) for f in prive["files"])
    ferme = va(83, "Zoe"); ferme.send.side_effect = refus; pl.send.reset_mock(); assert await a.bienvenue(ferme) == (pl, False); pl.send.assert_awaited_once()
    w.send.reset_mock(); pl.send.side_effect = refus; assert await a.bienvenue(w) == (None, True); pl.send.side_effect = None  # salon bloqué : le privé part
    pl.name = "autre"; assert await a.bienvenue(w) == (None, True); pl.name = "『💭』général"
    rouge = await rec.create_text_channel("『👋』bienvenue"); doree = pl
    for srv, pl in ((a.RECRUTEMENT_ID, doree), (rangs.SERVEUR_ID, rouge)):  # /bienvenue : un vrai message dans le salon
        rec.id = srv; bureau.parleur = N(get_guild=lambda i: rec); pl.send.reset_mock(); it = N(user=w, guild=rec, guild_id=srv, permissions=perms(True), response=AsyncMock(), followup=AsyncMock())
        await a.commande(it, w); pl.send.assert_awaited_once(); assert "BIENVENUE <@80>" in str(pl.send.call_args.kwargs["view"].to_components()) and "✅" in it.followup.send.call_args.args[0]
    pl.send.side_effect = refus; await a.commande(it, w); assert "❌" in it.followup.send.call_args.args[0]
    it.guild_id = a.RECRUTEMENT_ID; await a.commande(it, ferme); dit = it.followup.send.call_args.args[0]; assert "✅ Envoyé : " in dit and "❌ Pas envoyé en privé" in dit
async def oubli():
    """Discord n'a pas signalé l'arrivée : le filet de sécurité accueille, une seule fois."""
    import datetime
    rec = serveur(); rec.id = a.RECRUTEMENT_ID; rec.name = "R"; rec.roles.append(role(9, "En attente", 1)); pl = await rec.create_text_channel("『💭』général")
    il_y_a = lambda **k: discord.utils.utcnow() - datetime.timedelta(**k); p = N(user=N(id=50), get_guild=lambda i: rec if i == a.RECRUTEMENT_ID else None)
    neuf, ancien, instant, vu = va(90, "Neuf"), va(91, "Ancien"), va(92, "Instant"), va(93, "Vu")
    neuf.joined_at, ancien.joined_at, instant.joined_at, vu.joined_at = il_y_a(minutes=5), il_y_a(days=2), il_y_a(seconds=5), il_y_a(minutes=9)
    async def fm(limit):
        for m in (neuf, ancien, instant, vu): yield m
    async def hist(limit, after): yield N(author=N(id=50), components=[N(to_dict=lambda: {"content": "BIENVENUE <@93>"})])
    rec.fetch_members, pl.history = fm, hist
    await a.oublies(p); await a.oublies(p)
    pl.send.assert_awaited_once(); assert "<@90>" in str(pl.send.call_args.kwargs["view"].to_components()); neuf.send.assert_awaited_once(); neuf.add_roles.assert_awaited_once()
    assert not (ancien.send.called or instant.send.called or vu.send.called)
asyncio.run(test()); asyncio.run(oubli()); print("test ok")

# Discord refuse « voir les membres » : PRIME redémarre sans, au lieu de rester éteint
async def sans_reglage():
    essais = []
    async def start(self, token):
        essais.append(self.intents.members)
        if self.intents.members: raise discord.PrivilegedIntentsRequired(None)
    prime.Prime.start = start; main.PRIME_TOKEN = "x"; main.os.environ["DISCORD_TOKEN"] = "x"
    async def estelle(_): await asyncio.sleep(.05)
    main.bot.start = estelle; main.prime.secours = AsyncMock()
    await main.lancer(); assert essais == [True, False]; main.prime.secours.assert_not_called()
asyncio.run(sans_reglage()); print("réglage ok")
