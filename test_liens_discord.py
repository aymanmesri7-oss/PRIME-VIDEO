"""python test_liens_discord.py"""
import asyncio, datetime
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, MagicMock
import discord, liens_discord as l

P = discord.Permissions
refus = discord.HTTPException(N(status=403, reason=""), "x")
mort = discord.NotFound(N(status=404, reason=""), "x")
role = lambda nom, **p: N(name=nom, permissions=P(**p), managed=False, is_premium_subscriber=lambda: False, edit=AsyncMock())

def monde():
    photo = N(replace=lambda **_: N(read=AsyncMock(side_effect=refus)))
    prive = AsyncMock()
    msg = N(delete=AsyncMock())
    salon = N(name="discussions", get_partial_message=lambda i: msg)
    g = N(id=l.SERVEURS[0], name="PRIME", owner_id=1, owner=None, ban=AsyncMock(), text_channels=[salon], channels=[salon], emojis=[], me=N(id=50), get_channel_or_thread=lambda i: salon, roles=[])
    def membre(i, nom, *roles, **p): return N(id=i, name=nom, display_name=nom, mention=f"<@{i}>", guild=g, guild_permissions=P(**p), roles=list(roles), display_avatar=photo, bot=False, send=prive)
    gens = [membre(1, "arza57"), membre(2, "koffi", role("🎖 VA")), membre(3, "lea", role("BRONZE I | 10 subs")), membre(4, "max", role("𝐁𝐎𝐒𝐒")), membre(5, "zoe", administrator=True), membre(6, "tom", role("Manager VA"))]
    salon.guild = g; g.members = gens; g.get_member = lambda i: next((m for m in gens if m.id == i), None)
    return g, prive, msg, {m.name: m for m in gens}

async def test():
    for t, c in (("discord.gg/abc", ["abc"]), ("https://discord.com/invite/Ab-1 yo", ["Ab-1"]), ("HTTPS://DISCORDAPP.COM/invite/x", ["x"]), ("https://discord.com/channels/1/2", []), ("https://cdn.discordapp.com/a.png", []), ("je parle de discord", [])):
        assert l.codes(N(content=t)) == c, t
    assert l.codes(N(content="", message_snapshots=[N(content="discord.gg/z")])) == ["z"]
    async def invite(code, **_):
        if code == "mort": raise mort
        return N(guild=N(id={"nous": l.SERVEURS[1]}.get(code, 999)))
    async def jouer(nom, texte, n=1, ko=False):
        l.recents.clear(); g, prive, msg, gens = monde(); g.ban.side_effect = refus if ko else None
        l.messages.EMOJIS[50] = {}
        estelle = N(guilds=[N(id=s) for s in l.SERVEURS], fetch_invite=invite)
        l.bureau.parleur = N(guilds=[], get_guild=lambda i: g)
        m = N(id=9, guild=g, author=gens[nom], webhook_id=None, content=texte, channel=N(id=3, name="discussions"), created_at=datetime.datetime.now(datetime.timezone.utc))
        await asyncio.gather(*(l.verifier(estelle, m) for _ in range(n)))
        return g.ban.await_count, msg.delete.await_count, [str(c.kwargs["view"].to_components()) for c in prive.call_args_list]
    for nom in ("koffi", "lea"):
        b, s, mp = await jouer(nom, "venez discord.gg/autre"); assert (b, s, len(mp)) == (1, 1, 1) and "MEMBRE BANNI" in mp[0] and nom in mp[0] and "autre Discord" in mp[0]
    for nom in ("arza57", "max", "zoe", "tom"): assert await jouer(nom, "discord.gg/autre") == (0, 0, [])  # les boss
    assert await jouer("koffi", "discord.gg/nous") == (0, 0, []) and await jouer("koffi", "salut") == (0, 0, [])  # inviter un ami chez PRIME reste permis
    b, s, mp = await jouer("koffi", "discord.gg/nous discord.gg/autre"); assert b == 1
    b, s, mp = await jouer("koffi", "discord.gg/mort"); assert (b, s) == (0, 1) and "pas de ban" in mp[0]
    b, s, mp = await jouer("koffi", "discord.gg/autre", 5); assert (b, s, len(mp)) == (1, 5, 1)  # spam : un seul ban, un seul message
    b, s, mp = await jouer("koffi", "discord.gg/autre", ko=True); assert "BAN IMPOSSIBLE" in mp[0]
    assert l.copie("A" * 50, "b", None, "x", "q", "https://" + "z" * 900 + "\n" * 40)
    assert l.lisible("『💬』discussions") == "discussions" and l.lisible("𝓐𝔂𝓶𝓪𝓷 🔥 été\nok") == "Ayman  été\nok"
    # @everyone
    va, boss, tous = role("VA", mention_everyone=True, send_messages=True), role("BOSS", mention_everyone=True), role("@everyone")
    R = MagicMock(spec=discord.Role); R.permissions = va.permissions; R.managed = False; R.name = "VA"
    s = N(name="flex", overwrites={R: discord.PermissionOverwrite(mention_everyone=True, send_messages=True)}, set_permissions=AsyncMock())
    boost, robot = role("Server Booster", mention_everyone=True), role("PRIME GMAIL", mention_everyone=True); boost.managed = robot.managed = True; boost.is_premium_subscriber = lambda: True
    await l.sans_everyone(N(name="x", roles=[tous, va, boss, boost, robot], channels=[s], me=N(guild_permissions=P.all(), top_role=N(position=9))))
    d = va.edit.call_args.kwargs["permissions"]; assert not d.mention_everyone and d.send_messages and boost.edit.called and not robot.edit.called and not boss.edit.called and not tous.edit.called
    o = s.set_permissions.call_args.kwargs["overwrite"]; assert o.mention_everyone is None and o.send_messages
if __name__ == "__main__":
    asyncio.run(test()); print("test ok")
