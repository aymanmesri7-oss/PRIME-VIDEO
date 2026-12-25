"""/envoyer (admins) : Estelle poste un message au style PRIME (cadre coloré, bannière, texte, bouton), avec aperçu avant l'envoi."""
import asyncio, io, pathlib, re
import discord
from discord import ui
import liens

ROUGE, OR = 0xE11D2E, 0xD4A843
COULEURS = {"Rouge": ROUGE, "Doré": OR, "Bleu": 0x2F7BFF, "Vert": 0x1FB866}
IMAGES = pathlib.Path(__file__).parent / "images"

# nom : (couleur, bannière, texte). Dans le texte, une ligne « --- » fait un trait et « #salon » devient cliquable.
GRILLE = """## :prime_piece: CHAQUE SUB TE RAPPORTE
**C'est aussi simple que ça !**
---
### :prime_courbe: COMBIEN TU GAGNES
**150 subs = 75 $**
**500 subs = 300 $**
**1 000 subs = 900 $**
**1 500 subs = 1 500 $**
---
:prime_calendrier: **Payé toutes les 2 semaines, en crypto**
:prime_diamant: **Plus tu ramènes, plus tu gagnes !**"""
PREUVES = """## :prime_piece: ILS ONT ÉTÉ PAYÉS
**Ici, tu vois les paies envoyées à l'équipe.**
---
:prime_calendrier: **Payé toutes les 2 semaines, en crypto**
:prime_diamant: **La prochaine, c'est peut-être la tienne !**"""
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
    "Preuves de paie (rouge)": (ROUGE, "preuves.png", PREUVES),
    "Preuves de paie (dorée)": (OR, "preuves_or.png", PREUVES),
    "Annonce entretiens (dorée)": (OR, "annonce_or.png", """@everyone
## :prime_cloche: BONJOUR À TOUS !
:prime_diamant: **Venez passer votre entretien pour rejoindre l'équipe PRIME**
---
:prime_calendrier: **3 ENTRETIENS PAR JOUR :**
🇧🇯 **BÉNIN : 10h • 15h • 20h**
🇲🇬 **MADAGASCAR : 12h • 17h • 22h**
---
:prime_micro: **Ça se passe en vocal dans #ENTRETIEN**
:prime_fleche: **Soyez présents et à l'heure !**
:prime_piece: **On vous attend, venez faire du cash !**"""),
    "Témoignages (dorée)": (OR, "temoignages_or.png", """## :prime_micro: ILS BOSSENT AVEC NOUS
**Ici, nos VA te racontent comment ça se passe.**
---
:prime_fleche: **Lis leurs messages juste en dessous**
:prime_diamant: **Le prochain témoignage, c'est peut-être le tien !**"""),
    "Entretien Instagram": (ROUGE, "instagram.png", """## :prime_micro: REJOINS-NOUS SUR INSTAGRAM
**Viens passer ton entretien, y'en a 3 par jour !**
---
### :prime_cloche: LES HORAIRES
🇧🇯 **10h • 15h • 20h** au Bénin
🇲🇬 **12h • 17h • 22h** à Madagascar
---
:prime_fleche: **Choisis ton heure et entre dans #ENTRETIEN**
:prime_diamant: **L'équipe PRIME t'attend !**"""),
}
for h in (10, 15, 20):  # heures du Bénin ; Madagascar = +2h
    MODELES[f"Rappel {h}h"] = (OR, "direct_rappel.png", f"""@everyone
## :prime_cloche: L'ENTRETIEN DE {h}H VA COMMENCER !
🇧🇯 **BÉNIN : {h}h**
🇲🇬 **MADAGASCAR : {h + 2}h**
---
:prime_micro: **Rejoignez le vocal maintenant : #ENTRETIEN**
:prime_fleche: **On commence dans 10 minutes, soyez à l'heure !**""")
MODELES["Fin de journée (à demain)"] = (OR, "direct_demain.png", """## :prime_cloche: C'EST FINI POUR AUJOURD'HUI !
:prime_diamant: **Merci à tous ceux qui sont venus**
---
:prime_calendrier: **PROCHAINS ENTRETIENS, DEMAIN :**
🇧🇯 **BÉNIN : 10h • 15h • 20h**
🇲🇬 **MADAGASCAR : 12h • 17h • 22h**
---
:prime_fleche: **Soyez là demain dans #ENTRETIEN !**""")
BOUTONS = dict.fromkeys(("Rappel 10h", "Rappel 15h", "Rappel 20h", "Fin de journée (à demain)"), ("Rejoindre le vocal", "#ENTRETIEN")) | {"Annonce entretiens (dorée)": ("Rejoindre le vocal", "#ENTRETIEN"), "Témoignages (dorée)": ("Passer mon entretien", "#instagram"), "Grille de paiement (dorée)": ("Passer mon entretien", "#instagram"), "Preuves de paie (dorée)": ("Passer mon entretien", "#instagram"), "Entretien Instagram": ("Rejoindre le vocal", "#ENTRETIEN")}

EMOJIS = {}  # nom -> emoji animé d'Estelle, rempli au démarrage
SECOURS = {"prime_micro": "🎙️", "prime_cloche": "🔔", "prime_fleche": "👉", "prime_diamant": "💎", "prime_piece": "🪙", "prime_calendrier": "📅", "prime_courbe": "📈"}
SECOURS |= {n.replace("prime_", "or_"): e for n, e in SECOURS.items()}  # mêmes emojis en doré

async def charger_emojis(client):
    """Donne à Estelle les emojis de images/emojis : ils marchent sur tous les serveurs, sans Nitro."""
    try:
        EMOJIS.update({e.name: str(e) for e in await client.fetch_application_emojis()})
        for f in (IMAGES / "emojis").glob("*.gif"):
            if f.stem not in EMOJIS:
                EMOJIS[f.stem] = str(await client.create_application_emoji(name=f.stem, image=f.read_bytes()))
    except discord.HTTPException as ex:
        print("Emojis:", repr(ex))  # les emojis normaux prennent le relais

def emojis(guild, texte):
    """« :nom: » devient l'emoji d'Estelle ou celui du serveur."""
    serveur = {e.name: str(e) for e in guild.emojis}
    return re.sub(r"(?<!<)(?<!<a):(\w+):", lambda m: EMOJIS.get(m[1]) or serveur.get(m[1]) or SECOURS.get(m[1]) or m[0], texte)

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
        blocs = [b.strip() for b in re.split(r"(?m)^\s*-{3,}\s*$", emojis(self.salon.guild, mentions(self.salon.guild, self.texte))) if b.strip()]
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

async def ouvrir(it, modele, image, salon, couleur_choisie=None):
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
    couleur = COULEURS.get(couleur_choisie, couleur)
    if couleur == OR:
        texte = texte.replace(":prime_", ":or_")
    b = Brouillon(salon or it.channel, couleur, img, texte)
    b.bouton, b.lien = BOUTONS.get(modele, ("", ""))
    await it.response.send_modal(Formulaire(b))
