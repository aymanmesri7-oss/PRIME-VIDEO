"""python test_rangs.py : vérifie /rangs sans se connecter à Discord."""
import asyncio
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, MagicMock
import discord, rangs as r

r.messages.EMOJIS[7].update({b: f"<a:{b}:{100 + i}>" for i, (b, _) in enumerate(r.RANGS)}, prime_trophee="<a:prime_trophee:9>")

def monde():
    roles = {i: N(mention=f"<@&{i}>") for _, i in r.RANGS}
    passe = []
    async def history(limit):
        for m in passe: yield m
    s = N(id=1, name="『🏆』les-rangs", mention="<#1>", history=history, send=AsyncMock(return_value=N(jump_url="neuf")), permissions_for=lambda _: discord.Permissions.all())
    s.guild = N(channels=[s], emojis=[], roles=roles, get_role=roles.get, me=N(id=7))
    return s, passe

async def test():
    s, passe = monde()
    assert "Envoyé" in await r.publier(s.guild)
    k = s.send.call_args.kwargs
    assert k["silent"] and k["allowed_mentions"].to_dict() == {"parse": []}
    c = k["view"].to_components()[0]
    assert c["accent_color"] == 0xE0142F and [x["type"] for x in c["components"]] == [12, 10, 14, 10]
    lignes = c["components"][1]["content"].split("\n")
    assert lignes[0] == "## <a:prime_trophee:9> Obtiens ton rang" and len(lignes) == 17
    assert lignes[1] == "<a:rang_prime:100> <@&1579940811670425732>" and lignes[16] == "<a:rang_bronze_1:115> <@&1579940629352415403>"
    assert "Comment monter" in c["components"][3]["content"]
    assert k["files"][0].filename == "rangs.webp"

    # déjà envoyé : on modifie ; le message d'un autre ou un autre message d'Estelle ne compte pas
    vrai = [discord.components._component_factory(x) for x in k["view"].to_components()]
    faux = N(author=N(id=8), components=vrai, edit=AsyncMock())
    autre = N(author=N(id=7), components=[], edit=AsyncMock())
    bon = N(author=N(id=7), components=vrai, edit=AsyncMock(), jump_url="vieux")
    passe += [faux, autre, bon]
    s.send.reset_mock()
    assert "mis à jour" in await r.publier(s.guild)
    bon.edit.assert_awaited_once(); faux.edit.assert_not_called(); autre.edit.assert_not_called(); s.send.assert_not_called()
    assert bon.edit.call_args.kwargs["allowed_mentions"].to_dict() == {"parse": []}

    # il manque quelque chose : rien ne part, et on dit quoi
    for casse, attendu in ((lambda g: g.roles.pop(1579940811670425732), "rôle du badge « rang_prime » introuvable"), (lambda g: g.channels.clear(), "salon « les-rangs » introuvable")):
        s, _ = monde()
        casse(s.guild)
        assert attendu in await r.publier(s.guild)
        s.send.assert_not_called()
    del r.messages.EMOJIS[7]["rang_or_1"]
    s, _ = monde()
    assert "badge « rang_or_1 » introuvable" in await r.publier(s.guild)
    s.send.assert_not_called()
    r.messages.EMOJIS[7]["rang_or_1"] = "x"
    s, _ = monde()
    s.permissions_for = lambda _: discord.Permissions(view_channel=True, send_messages=True, attach_files=True)
    assert "anciens messages" in await r.publier(s.guild)
    s.send.assert_not_called()

    for admin, serveur in ((False, r.SERVEUR_ID), (True, 5)):
        it = MagicMock(guild_id=serveur, response=AsyncMock())
        it.permissions.administrator = admin
        await r.commande(it)
        it.response.defer.assert_not_called()

    # les rangs copient VA, une seule fois ; un rôle VA admin n'est jamais copié
    class Role(N):
        __hash__ = object.__hash__
    def role(i, p):
        x = Role(id=i, permissions=p)
        async def edit(permissions, reason): x.permissions = permissions
        x.edit = AsyncMock(side_effect=edit); return x
    va, rg = role(1, discord.Permissions(send_messages=True, view_channel=True)), {i: role(i, discord.Permissions.none()) for _, i in r.RANGS}
    ow = {va: discord.PermissionOverwrite(view_channel=True)}; salon = N(overwrites=ow, overwrites_for=lambda x: ow.get(x, discord.PermissionOverwrite()), permissions_for=lambda x: x.permissions)
    async def poser(x, overwrite, reason): ow[x] = overwrite
    salon.set_permissions = AsyncMock(side_effect=poser); g = N(get_role=rg.get, channels=[salon])
    await r.comme_va(g, va); await r.comme_va(g, va); assert all(x.permissions == va.permissions and ow[x] == ow[va] and x.edit.await_count == 1 for x in rg.values()) and salon.set_permissions.await_count == len(rg)
    await r.comme_va(g, role(2, discord.Permissions(administrator=True))); assert all(x.edit.await_count == 1 for x in rg.values())

if __name__ == "__main__":
    asyncio.run(test()); print("test ok")
