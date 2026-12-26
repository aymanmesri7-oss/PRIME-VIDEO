"""python test_bureau.py : bannière des bureaux, sans se connecter à Discord."""
import asyncio, io
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, MagicMock
import discord, bureau as b, rangs
from PIL import Image

PIC = io.BytesIO(); Image.new('RGBA', (512, 512), (40, 90, 200, 120)).save(PIC, 'PNG')

assert b.prenom("Ayman", "arza57") == "AYMAN" and b.prenom("𝓐𝔂𝓶𝓪𝓷 🔥", "x") == "AYMAN"
assert b.prenom("🔥", "le_goat") == "LE GOAT" and b.prenom("Jean-Baptiste Kouassi", "x") == "JEAN-BAPTISTE" and b.prenom("كريم", "🔥") == "CHAMPION"
for n in ("AL", "WWWWWWWWWWWWWWWW"): assert b.banniere(n)[:4] == b"RIFF" and b.banniere(n, PIC.getvalue()) != b.banniere(n)

MOI, PRIME = 7, 50

def monde(nom, gens, video=0, prime=True, sid=rangs.SERVEUR_ID):
    """Le même bureau vu par Estelle et par PRIME. -> (bureau, messages postés)"""
    msgs, vues = [], {}
    async def fetch(i): return next(m for m in gens if m.id == i)
    async def hist(limit):
        for m in list(msgs): yield m
    for bot in (MOI, PRIME):
        s = MagicMock(spec=discord.TextChannel); s.name = nom; s.id = 1; s.mention = "<#1>"; s.history = hist; s.edit = AsyncMock()
        s.permissions_for = lambda _, ok=(bot == MOI or prime): discord.Permissions.all() if ok else discord.Permissions.none()
        s.guild = N(id=sid, me=N(id=bot), emojis=[], channels=[s], filesize_limit=10**7, get_member=lambda i: None, fetch_member=fetch)
        s.overwrites = {discord.Object(m.id, type=discord.Member): 0 for m in gens} | {discord.Object(sid, type=discord.Role): 0}
        async def send(view, files, bot=bot, **k):
            m = N(author=N(id=bot), edit=AsyncMock(), k=k, noms=[f.filename for f in files], components=[discord.components._component_factory(c) for c in view.to_components()])
            m.delete = AsyncMock(side_effect=lambda: msgs.remove(m)); msgs.append(m)
        s.send = AsyncMock(side_effect=send); vues[bot] = s
    async def regarde(limit):
        yield N(attachments=[N(filename="Moi.MOV", size=video, read=AsyncMock(return_value=b"x"))] if video else [])
    vues[MOI].guild.text_channels = [N(name="🚨・𝐑𝐄𝐆𝐀𝐑𝐃𝐄-𝐈𝐂𝐈-𝐃𝐀𝐁𝐎𝐑𝐃", history=regarde, jump_url="https://discord.com/channels/1/9")]
    b.parleur = N(get_channel=lambda i: vues[PRIME], intents=N(members=True))
    return vues[MOI], msgs
H = lambda i, n, bot=False: N(id=i, name=n, display_name=n, bot=bot, display_avatar=N(replace=lambda **k: N(read=AsyncMock(return_value=PIC.getvalue()))))
boss, lucie, va = H(b.MANAGER_ID, "boss"), H(2, "lucie", True), H(3, "koffi.229")
GENS = [boss, lucie, va, H(4, "invité")]

async def poster(s, prevenir=True):
    if b.est_bureau(s): await b.poster(s, await b.ma_video(s.guild), prevenir=prevenir)

async def test():
    s, msgs = monde("📸-koffi229", GENS, 500)
    assert (await b.proprietaire(s)) is va
    await asyncio.gather(poster(s), poster(s)); m, = msgs  # pas de doublon
    assert m.author.id == PRIME and "FÉLICITATIONS <@3>" in b.resume(m) and "Regarde cette vidéo explicative" in b.resume(m)
    assert m.noms == [b.NOM_IMAGE, "video.mov"] and m.k["allowed_mentions"].to_dict()["users"] == [3] and not m.k["silent"]
    b.estelle = N(get_guild=lambda i: s.guild); b.arrivee.rattraper = AsyncMock(return_value=0)
    it = MagicMock(guild=s.guild, response=AsyncMock(), followup=AsyncMock()); it.permissions.administrator = True
    await b.commande(it); assert "0 mis à jour" in it.followup.send.call_args[0][0]
    b.parleur.get_channel(1).edit.assert_awaited_once_with(name="🏠・koffi-229")
    s.name = "🏠・koffi-229"; s.edit.reset_mock(); await b.commande(it); s.edit.assert_not_called(); assert (await b.proprietaire(s)) is va and b.est_bureau(s)
    s.name = "📸-koffi229"; b.parleur.get_channel(1).edit = AsyncMock(side_effect=discord.HTTPException(MagicMock(status=403, reason=""), "x")); await b.commande(it); assert "1 pas renommés" in it.followup.send.call_args[0][0]
    # vidéo trop lourde : un bouton à la place, l'ancien message est modifié sans doublon
    assert await b.poster(s, "https://discord.com/channels/1/9"); m.edit.assert_awaited_once(); assert len(msgs) == 1 and "VOIR MA VIDÉO" in str(m.edit.call_args.kwargs["view"].to_components())
    # PRIME sans accès : Estelle poste ; dès qu'il l'a, il reprend le message sans notifier
    s, msgs = monde("📸-koffi229", GENS, prime=False); await poster(s); assert msgs[0].author.id == MOI and msgs[0].noms == [b.NOM_IMAGE, b.EMPLACEMENT] and "vidéo explicative" in b.resume(msgs[0])
    b.parleur.get_channel(1).permissions_for = lambda _: discord.Permissions.all()
    assert await b.poster(s, None) and [m.author.id for m in msgs] == [PRIME] and msgs[0].k["silent"] and msgs[0].k["allowed_mentions"].users is False
    assert not await b.poster(s, None) and await b.poster(s, ("video.mp4", b"x"))  # la vraie vidéo remplace l'emplacement
    assert [f.filename for f in msgs[0].edit.call_args.kwargs["attachments"]] == [b.NOM_IMAGE, "video.mp4"]
    assert await b.ma_video(monde("x", [], 10**7)[0].guild) == "https://discord.com/channels/1/9"
    for args in (("📸-prime", [boss, lucie]), ("discussions", [va]), ("📸-koffi229", [va], 0, True, 1)):
        s, msgs = monde(*args); await poster(s); assert not msgs
    s, msgs = monde("📸-koffi229", GENS); b.parleur = None; b.estelle = N(get_guild=lambda i: s.guild); s.send = AsyncMock(side_effect=discord.HTTPException(MagicMock(status=403, reason=""), "x"))
    it.guild = s.guild; await b.commande(it); assert "1 refusés" in it.followup.send.call_args[0][0] and "Pas de vidéo" in it.followup.send.call_args[0][0]
    vide, _ = monde("📸-prime", [boss, lucie]); await b.renommer(vide); vide.edit.assert_not_called()
for st in (b.RECRUE, b.ARRIVEE):  # bannières animées : assez légères, et chaque image est complète
    gif = b.animee("JEAN-BAPTISTE", PIC.getvalue(), st); im = b.Image.open(io.BytesIO(gif)); im.seek(im.n_frames - 1)
    assert im.n_frames == 30 and len(gif) < 2_000_000 and im.convert("RGBA").getextrema()[3] == (255, 255)
asyncio.run(test()); print("test ok")
