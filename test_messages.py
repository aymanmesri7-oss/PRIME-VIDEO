"""python test_messages.py : vérifie les messages sans se connecter à Discord."""
import asyncio
from types import SimpleNamespace as N
from unittest.mock import AsyncMock, MagicMock
import discord, messages as m

def salon(i, nom):
    return N(id=i, name=nom, mention=f"<#{i}>", jump_url=f"https://discord.com/channels/9/{i}", send=AsyncMock(return_value=N(jump_url="https://ok")))
paie, ent = salon(1, "『💰』preuves-de-paie"), salon(2, "╰┈➤{ 🔊 ENTRETIEN }")
g = N(channels=[paie, ent], filesize_limit=10**7, emojis=[], me=N(id=7))
paie.guild = ent.guild = g

async def test():
    client = N(user=N(id=7), fetch_application_emojis=AsyncMock(return_value=[]), create_application_emoji=AsyncMock(side_effect=lambda name, image: f"<a:{name}:7>"))
    assert m.emojis(g, ":prime_micro: 10:15:20 :rien:") == "🎙️ 10:15:20 :rien:"  # secours
    await m.charger_emojis(client)
    assert set(m.EMOJIS[7]) >= set(m.SECOURS)
    assert m.emojis(g, ":prime_micro: <a:x:1> <:y:2>") == "<a:prime_micro:7> <a:x:1> <:y:2>"
    assert m.mentions(g, "va dans #entretien. #inconnu\n## Titre\n-# petit <#5>") == "va dans <#2>. #inconnu\n## Titre\n-# petit <#5>"
    assert m.adresse(g, "#preuves-de-paie").endswith("/1") and m.adresse(g, "https://a.fr/x") and not m.adresse(g, "javascript:x")
    for nom, (c, img, texte) in m.MODELES.items():
        it = MagicMock(guild=g, channel=paie, message=None, response=AsyncMock(), followup=AsyncMock(), edit_original_response=AsyncMock())
        it.permissions.administrator = False
        await m.ouvrir(it, nom, None, None)
        it.response.send_modal.assert_not_called()  # réservé aux admins
        it.permissions.administrator = True
        await m.ouvrir(it, nom, None, None)
        form = it.response.send_modal.call_args[0][0]
        form.to_dict()
        form.texte._value, form.bouton._value, form.lien._value = texte or "Salut #entretien", "Voir", "#entretien"
        await form.on_submit(it)
        vue = it.followup.send.call_args.kwargs["view"]
        vue.to_components()
        paie.send.reset_mock()
        await asyncio.gather(vue.envoyer(it), vue.envoyer(it))
        paie.send.assert_awaited_once()  # double clic = un seul envoi
        k = paie.send.call_args.kwargs
        comp = k["view"].to_components()[0]
        assert comp["accent_color"] == c and next(c for c in comp["components"] if c["type"] == 1)["components"][0]["url"].endswith("/2")
        assert [f.filename for f in k["files"]] == [f for f in (img, m.VIDEOS.get(nom)) if f]
        assert (comp["components"][-1]["type"] == 12) == (nom in m.VIDEOS)  # la vidéo est tout en bas
    form.bouton._value, form.lien._value = "Voir", "nimporte"
    it.followup.send.reset_mock(); it.message = object()
    await form.on_submit(it)
    it.edit_original_response.assert_awaited()
    assert "enlevé le bouton" in it.followup.send.call_args[0][0]
    # plusieurs images d'un coup : en galerie sous le texte, les grosses allégées, le reste refusé
    import io, os; from PIL import Image
    def piece(nom, type_, taille):
        f = io.BytesIO(); Image.frombytes("RGB", taille, os.urandom(taille[0] * taille[1] * 3)).save(f, "PNG")
        return N(filename=nom, content_type=type_, read=AsyncMock(return_value=f.getvalue()))
    it = MagicMock(guild=g, channel=paie, message=None, response=AsyncMock(), followup=AsyncMock(), edit_original_response=AsyncMock())
    await m.ouvrir(it, "Preuves de paie (dorée)", None, None); form = it.response.send_modal.call_args[0][0]; d = form.to_dict()["components"]
    assert len(d) == 4 and d[1]["component"]["type"] == 19 and d[1]["component"]["max_values"] == 9
    form.texte._value, form.bouton._value, form.lien._value = "Preuves", "", ""
    form.images._values = [piece("a.png", "image/png", (50, 50)), piece("b.png", "image/png", (1500, 1000)), piece("c.mp4", "video/mp4", (5, 5))]
    await form.on_submit(it); vue = it.followup.send.call_args_list[0].kwargs["view"]; assert "c.mp4" in it.followup.send.call_args[0][0]
    await vue.envoyer(it); k = paie.send.call_args.kwargs; noms = [f.filename for f in k["files"]]; assert noms[1:] == ["photo_1.png", "photo_2.webp"], noms
    comp = k["view"].to_components()[0]["components"]; assert [c["type"] for c in comp][0] == 12 and len(comp[-1]["items"]) == 2
    encore = m.Formulaire(vue.b); encore.texte._value, encore.bouton._value, encore.lien._value = "Autre texte", "", ""; await encore.on_submit(it); assert len(vue.b.photos) == 2  # « Modifier » sans images : elles restent

if __name__ == "__main__":
    asyncio.run(test()); print("test ok")
