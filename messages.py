"""/envoyer (admins) : Estelle poste un message au style PRIME (cadre coloré, bannière, texte, bouton), avec aperçu avant l'envoi."""
import asyncio, io, pathlib, re
import discord
from discord import ui
import liens

ROUGE, OR = 0xE11D2E, 0xD4A843
IMAGES = pathlib.Path(__file__).parent / "images"

# nom : (couleur, bannière, texte). Dans le texte, une ligne « --- » fait un trait et « #salon » devient cliquable.
GRILLE = """## 💎 Ta grille de paiement
Tu es payé **pour chaque abonné** que tu ramènes.
---
📅 **Paiement :** toutes les 2 semaines
🪙 **Mode de paiement :** crypto
---
### 📈 Comment ça marche ?
Quand tu montes de palier, **tous tes subs** passent au nouveau prix.
**500 subs × 0,60 $ = 300 $**
---
🔥 **Plus tu ramènes, plus tu gagnes.**"""
MODELES = {
    "Message libre": (ROUGE, None, ""),
    "Grille de paiement (rouge)": (ROUGE, "paie_rouge.png", GRILLE),
    "Grille de paiement (dorée)": (OR, "paie_or.png", GRILLE),
    "Découvre tes subs": (ROUGE, "subs.png", """## 📈 Tes subs, c'est ta paie
Chaque abonné qui passe par **ton lien** compte pour toi.
---
💎 **Plus tu as de subs, plus ton prix par sub monte**
De **0,50 $** à **1,00 $** par sub.
---
🔥 **Suis tes abonnés et monte de palier !**"""),
    "Preuves de paie": (ROUGE, "preuves.png", """## 💸 Les paies de l'équipe
Ici, tu vois les paies envoyées aux VA.
---
📅 **Paiement :** toutes les 2 semaines
🪙 **Mode de paiement :** crypto
---
🔥 **La prochaine, c'est peut-être la tienne !**"""),
    "Entretien Instagram": (OR, None, """# 🎙️ Passe ton entretien Instagram
3 entretiens par jour, viens à celui que tu veux :
---
🇧🇯 **10h • 15h • 20h**
🇲🇬 **12h • 17h • 22h**
---
👉 Entre dans #ENTRETIEN à l'heure pile.

**Un seul entretien et tu peux rejoindre l'équipe PRIME. 💎**"""),
}

def trouver(guild, nom):
    """« preuves-de-paie » trouve aussi « 『💰』preuves-de-paie »."""
    nom = nom.lower()
    salons = [s for s in guild.channels if not isinstance(s, discord.CategoryChannel)]
    return next((s for s in salons if s.name.lower() == nom), None) or next((s for s in salons if re.sub(r"\W+$", "", s.name.lower()).endswith(nom)), None)

def mentions(guild, texte):
    return re.sub(r"(?<![<\w#/])#([^\s#.,!?*]+)", lambda m: s.mention if (s := trouver(guild, m[1])) else m[0], texte)

def adresse(guild, lien):
    lien = lien.strip()
    if lien.startswith("#") and (s := trouver(guild, lien[1:].strip())):
        return s.jump_url
    return lien if re.match(r"https?://[^\s/]+\.\S+$", lien) else None

class Brouillon:
    def __init__(self, salon, couleur, image, texte):  # image : (nom, contenu) ou None
        self.salon, self.couleur, self.image, self.texte = salon, couleur, image, texte
        self.bouton = self.lien = ""

    def fichiers(self):
        return [discord.File(io.BytesIO(self.image[1]), self.image[0])] if self.image else []

    def cadre(self):
        c = ui.Container(accent_colour=self.couleur)
        if self.image:
            c.add_item(ui.MediaGallery(discord.MediaGalleryItem(f"attachment://{self.image[0]}")))
        blocs = [b.strip() for b in re.split(r"(?m)^\s*-{3,}\s*$", mentions(self.salon.guild, self.texte)) if b.strip()]
        for i, bloc in enumerate(blocs):
            if i:
                c.add_item(ui.Separator())
            c.add_item(ui.TextDisplay(bloc))
        if self.bouton:
            c.add_item(ui.ActionRow(ui.Button(label=self.bouton, url=adresse(self.salon.guild, self.lien))))
        return c

    def message(self):
        return ui.LayoutView(timeout=None).add_item(self.cadre())

class Apercu(ui.LayoutView):
    def __init__(self, b):
        super().__init__(timeout=840)  # Discord coupe un aperçu privé au bout de 15 minutes
        self.b, self.parti = b, False
        self.add_item(ui.TextDisplay(f"-# 👀 Aperçu, toi seul le vois. Il partira dans {b.salon.mention}"))
        self.add_item(b.cadre())
        rangee = ui.ActionRow()
        for nom, style, action in (("Envoyer", discord.ButtonStyle.success, self.envoyer), ("Modifier", discord.ButtonStyle.secondary, self.modifier)):
            bouton = ui.Button(label=nom, style=style)
            bouton.callback = action
            rangee.add_item(bouton)
        self.add_item(rangee)

    async def envoyer(self, it):
        if self.parti:  # double clic : un seul message
            return await it.response.defer()
        self.parti = True
        await it.response.defer()
        try:
            m = await self.b.salon.send(view=self.b.message(), files=self.b.fichiers(), allowed_mentions=discord.AllowedMentions.all())
            fin = f"✅ Envoyé : {m.jump_url}"
            self.stop()
        except discord.Forbidden:
            self.parti = False
            return await it.followup.send(f"❌ Je n'ai pas le droit d'écrire dans {self.b.salon.mention}. Donne-moi « Voir le salon », « Envoyer des messages » et « Joindre des fichiers ».", ephemeral=True)
        except discord.HTTPException as ex:
            self.parti = False
            print("Envoi:", repr(ex))
            return await it.followup.send("❌ Discord a refusé le message. Réessaie, ou change le texte avec Modifier.", ephemeral=True)
        await it.edit_original_response(view=ui.LayoutView().add_item(ui.TextDisplay(fin)), attachments=[])

    async def modifier(self, it):
        await it.response.send_modal(Formulaire(self.b))

class Formulaire(ui.Modal, title="Ton message"):
    def __init__(self, b):
        super().__init__()
        self.b = b
        self.texte = ui.TextInput(label="Texte (--- fait un trait)", style=discord.TextStyle.paragraph, default=b.texte, max_length=3000)
        self.bouton = ui.TextInput(label="Bouton (facultatif)", placeholder="Aller à l'entretien", default=b.bouton, required=False, max_length=80)
        self.lien = ui.TextInput(label="Le bouton mène où ?", placeholder="#nom-du-salon ou https://...", default=b.lien, required=False, max_length=400)
        for champ in (self.texte, self.bouton, self.lien):
            self.add_item(champ)

    async def on_submit(self, it):
        b = self.b
        b.texte, b.bouton, b.lien = self.texte.value, self.bouton.value.strip(), self.lien.value.strip()
        alerte = None
        if bool(b.bouton) != bool(b.lien) or (b.lien and not adresse(it.guild, b.lien)):
            alerte = "⚠️ J'ai enlevé le bouton : il faut son texte **et** un salon qui existe (#nom) ou un lien https://"
            b.bouton = b.lien = ""
        if not b.texte.strip(" \n-"):
            return await it.response.send_message("❌ Écris un texte.", ephemeral=True)
        if it.message:  # ouvert depuis « Modifier » : on remplace l'aperçu
            await it.response.edit_message(view=Apercu(b), attachments=b.fichiers(), allowed_mentions=discord.AllowedMentions.none())
        else:
            await it.response.defer(ephemeral=True, thinking=True)
            await it.followup.send(view=Apercu(b), files=b.fichiers(), ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
        if alerte:
            await it.followup.send(alerte, ephemeral=True)

async def ouvrir(it, modele, image, salon):
    if not await liens.admin(it):
        return
    couleur, banniere, texte = MODELES[modele]
    img = (banniere, (IMAGES / banniere).read_bytes()) if banniere else None
    if image:
        ext = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp"}.get((image.content_type or "").split(";")[0])
        if not ext or image.size > it.guild.filesize_limit:
            return await it.response.send_message("❌ Mets une image (png, jpg, gif, webp) de moins de 10 Mo.", ephemeral=True)
        try:  # le formulaire doit s'ouvrir en moins de 3 secondes
            img = (f"image.{ext}", await asyncio.wait_for(image.read(), 2))
        except (asyncio.TimeoutError, discord.HTTPException):
            return await it.response.send_message("❌ Image trop longue à charger, prends-en une plus légère.", ephemeral=True)
    await it.response.send_modal(Formulaire(Brouillon(salon or it.channel, couleur, img, texte)))
