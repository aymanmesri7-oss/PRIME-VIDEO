"""python test_parcours.py : joue toute la conversation sans se connecter à Discord."""
import asyncio, io
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, MagicMock
import discord, parcours as p
from PIL import Image
PIC = io.BytesIO(); Image.new("RGB", (64, 64), "red").save(PIC, "PNG")

class Salon(N):
    async def history(self, limit):
        for m in reversed(self.msgs[-limit:]): yield m
    async def send(self, view, files, allowed_mentions):
        noms = {f.filename for f in files}
        comp = view.to_components()
        for x in str(comp).split("attachment://")[1:]: assert x.split("'")[0] in noms  # chaque image citée est jointe
        self.msgs.append(N(author=N(id=7, bot=True), attachments=[], components=[discord.components._component_factory(c) for c in comp], am=allowed_mentions, noms=noms))

def monde(video=None):
    g = N(id=1, me=N(id=7), emojis=[], channels=[], filesize_limit=100)
    f = lambda nom: Salon(id=nom, name=nom, guild=g, msgs=[], jump_url="https://discord.com/channels/1/2")
    b, regarde, tuto = f("📸-koffi"), f("🚨・𝐑𝐄𝐆𝐀𝐑𝐃𝐄-𝐈𝐂𝐈-𝐃𝐀𝐁𝐎𝐑𝐃"), f("『1️⃣』créer-un-compte")
    g.text_channels = [b, regarde, tuto]
    p.estelle = N(get_guild=lambda i: g); p.parleur = N(get_channel=lambda i: b)
    if video: regarde.msgs.append(N(attachments=[N(filename="Moi.MOV", size=video, to_file=AsyncMock(side_effect=lambda filename: discord.File(io.BytesIO(b"x"), filename)))]))
    va = N(id=3, name="koffi", display_name="Koffi", mention="<@3>", display_avatar=N(replace=lambda **k: N(read=AsyncMock(return_value=PIC.getvalue()))))
    return g, b, va
def it(g, b, action, admin=False):
    i = MagicMock(type=discord.InteractionType.component, data={"custom_id": f"parcours:{action}"}, channel=b, guild=g, permissions=N(administrator=admin)); i.response, i.followup = AsyncMock(), AsyncMock(); return i
txt = lambda b, k=-1: str([c.to_dict() for c in b.msgs[k].components])

async def test():
    g, b, va = monde(50)
    lien = N(author=N(id=3, bot=False), guild=g, channel=b, content="voila https://www.instagram.com/koffi.x/", attachments=[], components=[])
    await p.message(lien); assert not b.msgs  # hors parcours : Estelle se tait
    await p.accueil(b, va)
    assert "FÉLICITATIONS <@3>" in txt(b) and "REGARDE CETTE VIDÉO" in txt(b) and "video.mov" in b.msgs[0].noms and b.msgs[0].am.to_dict()["users"] == [3] and "OUVRIR LE SALON" in txt(b)
    await asyncio.gather(p.clic(it(g, b, "vu")), p.clic(it(g, b, "vu"))); assert len(b.msgs) == 2 and "OUVRIR LE TUTO" in txt(b)  # double clic
    await p.message(lien); assert len(b.msgs) == 2
    await p.clic(it(g, b, "pret")); b.msgs.append(lien); await p.message(lien); await p.message(lien)
    assert "COMPTE REÇU" in txt(b) and len(b.msgs) == 5
    await p.clic(it(g, b, "valider")); assert len(b.msgs) == 5  # le VA ne se valide pas tout seul
    await p.clic(it(g, b, "valider", True)); assert p.LIEN_DEMO in txt(b) and "relais" not in txt(b)
    i = it(g, b, "copier"); await p.clic(i); assert i.response.send_message.call_args.args == (p.LIEN_DEMO,)
    await p.accueil(b, va); await p.clic(it(g, b, "vu")); assert "CRÉE TON COMPTE" in txt(b)  # rejouable
    for v in (None, 500):  # pas de vidéo, ou trop lourde : image à la place
        g, b, va = monde(v); await p.accueil(b, va); assert "etape_video.webp" in b.msgs[0].noms
    autre = it(g, b, "x"); autre.data = {"custom_id": "prime_video"}; await p.clic(autre); autre.response.defer.assert_not_called()
    p.parleur = N(get_channel=lambda i: None); await p.message(lien)  # PRIME sans accès : pas d'erreur
asyncio.run(test()); print("test ok")
