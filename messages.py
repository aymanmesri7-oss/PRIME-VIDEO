"""/envoyer (admins) : Estelle poste un message au style PRIME (cadre coloré, bannière, texte, bouton), avec aperçu avant l'envoi."""
import asyncio, collections, io, pathlib, re
import discord
from discord import ui
from PIL import Image, ImageOps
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
    "Grille de paiement (rouge)": (ROUGE, "grille_rouge.webp", GRILLE),
    "Grille de paiement (dorée)": (OR, "paie_or.png", GRILLE),
    "Découvre tes subs": (ROUGE, "subs.png", """## :prime_courbe: Tes subs, c'est ta paie
Chaque abonné qui passe par **ton lien** compte pour toi.
---
:prime_diamant: **Plus tu as de subs, plus ton prix par sub monte**
De **0,50 $** à **1,00 $** par sub.
---
:prime_feu: **Suis tes abonnés et monte de palier !**"""),
    "Inviter un ami": (ROUGE, "ami.webp", """## :prime_cadeau: TON AMI BOSSE, TU GAGNES
:prime_un: Envoie-lui **ce lien** :
https://discord.gg/RdkKa3yHB
:prime_deux: Il rejoint le Discord et passe **son entretien**
:prime_trois: Il choisit ton pseudo dans **son bureau**
---
### :prime_argent: CE QUE TU GAGNES
**Il rejoint l'équipe = 0,10 $**
**Il travaille et fait des subs = 1 $**
---
### :prime_feu: PAS DE LIMITE !
**Invite le plus de monde possible. Plus tu invites, plus tu gagnes !**"""),
    "Qui t'a invité": (ROUGE, "invite.webp", """## :prime_micro: QUI T'A INVITÉ ?
**Choisis son pseudo dans la liste.**
---
:prime_piece: C'est comme ça qu'il reçoit **son argent**.
:prime_attention: Tu ne peux répondre **qu'une seule fois**."""),
    "Parrainage (dorée)": (OR, "parrainage_or.webp", """## :or_diamant: INVITE UN AMI, GAGNE DE L'ARGENT
**1.** Envoie-lui **ce lien** :
https://discord.gg/RdkKa3yHB
**2.** Il rejoint ce Discord et passe **son entretien**
**3.** Une fois pris, il choisit ton pseudo dans **son bureau**, sur PRIME | INSTAGRAM
---
### :or_piece: CE QUE TU GAGNES
**Il rejoint l'équipe = 0,10 $**
**Il travaille et fait des subs = 1 $**
---
### :or_cloche: POUR RECEVOIR TON ARGENT
**Tu dois avoir passé ton entretien chez PRIME.**
---
### :or_courbe: PAS DE LIMITE !
**Plus tu invites, plus tu gagnes !**"""),
    "Champion": (ROUGE, "champion.webp", """## :prime_couronne: QUI SERA LE CHAMPION ?
:prime_trophee: **Finis top 1 de la saison.**
:prime_etoile: **Tu auras le privilège d'avoir ton nom encadré ici !**"""),
    "La roue": (ROUGE, "la_roue.webp", """## :prime_cadeau: FAIS TOURNER LA ROUE
:prime_trophee: **Finis dans le top 3 de la saison.**
:prime_diamant: **Tu auras le privilège de tourner la roue !**"""),
    "Challenge": (ROUGE, "challenge.webp", """## :prime_eclair: PRÊT POUR LE CHALLENGE ?
:prime_cible: **Le défi est annoncé ici.**
:prime_trophee: **Tu le gagnes, tu prends la récompense !**"""),
    "Flex": (ROUGE, "flex.webp", """## :prime_feu: C'EST L'HEURE DE FLEXER
:prime_argent: **Poste tes subs, tes paies, tes résultats.**
:prime_trophee: **Montre à l'équipe ce que tu vaux !**"""),
    "Vidéos gagnantes": (ROUGE, "gagnantes.webp", """## :prime_trophee: LES VIDÉOS GAGNANTES
:prime_un: **Télécharge une vidéo.**
:prime_deux: **Poste-la.**
:prime_fusee: **Ce sont celles qui marchent le mieux !**"""),
    "Story": (ROUGE, "story.webp", """## :prime_telephone: TA STORY DU JOUR
:prime_un: **Télécharge une image juste en dessous.**
:prime_deux: **Mets-la en story.**
:prime_feu: **Une story par jour, tous les jours !**"""),
    "Suggestions": (ROUGE, "suggestions.webp", """## :prime_etoile: DONNE TES IDÉES
:prime_micro: **Une idée ? Un problème ? Écris-le ici.**
:prime_diamant: **On lit tout, et les bonnes idées, on les fait !**"""),
    "Texte lien": (ROUGE, "texte_lien.webp", """## :prime_lien: METS TON LIEN EN STORY
:prime_un: **Mets ton image en story.**
:prime_deux: **Ajoute le sticker « Lien » et colle ton lien.**
:prime_trois: **Appuie sur « Personnaliser le texte du sticker ».**
:prime_fleche: **Copie un texte en dessous et colle-le.**
---
:prime_video: **Regarde la vidéo, je te montre comment faire.**"""),
    "Preuves de paie (rouge)": (ROUGE, "preuves.png", PREUVES),
    "Preuves de paie (dorée)": (OR, "preuves_or.png", PREUVES),
    "Bienvenue chez PRIME": (OR, "bienvenue.png", """# :prime_diamant: PRIME, c'est nous
On a fait partie des **meilleures agences OFM de France**. On a revu **toute notre stratégie**, et on est **de retour dans le game** pour **tout défoncer**. 🔥
---
## :prime_courbe: Notre but
Maintenant, on vise plus haut : devenir **une des meilleures agences OFM au monde**.
## :prime_micro: Une équipe, pas des numéros
Nos VA sont au Bénin 🇧🇯 et à Madagascar 🇲🇬. Ici, tu parles **direct avec les boss**.
## :prime_piece: Zéro scam : tu bosses, tu es payé
**Jusqu'à 1 $ par sub**, toutes les 2 semaines. Tout est dans #grille-de-paie-va
---
### :prime_fleche: Regarde la vidéo en dessous, puis viens nous voir
-# PRIME. Prochaine étape : le sommet."""),
    "Annonce entretiens (dorée)": (OR, "annonce_or.png", """@everyone
# :prime_cloche: PASSE TON ENTRETIEN
**C'est en vocal, sur ce serveur. Choisis une heure et viens.**
---
# 🇧🇯 14h • 19h
# 🇲🇬 16h • 21h
---
## :prime_fleche: À L'HEURE, APPUIE SUR LE BOUTON"""),
    "Témoignages (dorée)": (OR, "temoignages_or.png", """## :prime_micro: ILS BOSSENT AVEC NOUS
**Ici, nos VA te racontent comment ça se passe.**
---
:prime_fleche: **Lis leurs messages juste en dessous**
:prime_diamant: **Le prochain témoignage, c'est peut-être le tien !**"""),
    "Entretien Instagram": (ROUGE, "instagram.png", """## :prime_micro: REJOINS-NOUS SUR INSTAGRAM
**Viens passer ton entretien, y'en a 2 par jour !**
---
### :prime_cloche: LES HORAIRES
🇧🇯 **14h • 19h** au Bénin
🇲🇬 **16h • 21h** à Madagascar
---
:prime_fleche: **Choisis ton heure et entre dans #ENTRETIEN**
:prime_diamant: **L'équipe PRIME t'attend !**"""),
}
for h in (14, 19):  # heures du Bénin ; Madagascar = +2h
    MODELES[f"Rappel {h}h"] = (OR, "direct_rappel.png", f"""@everyone
# :prime_cloche: ENTRETIEN DANS 10 MIN
**Tu veux rejoindre l'équipe PRIME ? C'est maintenant.**
---
# 🇧🇯 {h}h  •  🇲🇬 {h + 2}h
---
## :prime_fleche: APPUIE ICI POUR ENTRER""")
MODELES["On est en entretien"] = (OR, "direct_cours.png", """# :prime_micro: ON EST EN ENTRETIEN
**Ça se passe en vocal, en ce moment. Tu peux encore venir !**
---
## :prime_fleche: APPUIE ICI POUR ENTRER""")
MODELES["Fin de journée (à demain)"] = (OR, "direct_demain.png", """# :prime_cloche: FINI POUR AUJOURD'HUI
**Tu l'as raté ? Reviens demain, il y en a 2 :**
---
# 🇧🇯 14h • 19h
# 🇲🇬 16h • 21h""")
# formation : salon -> (titre, phrase). La vidéo est en bas du cadre ; emplacement.mp4 = vidéo noire en attendant la vraie.
ETAPES = {"créer-un-compte": "CRÉE TON COMPTE", "activer-la-2fa": "ACTIVE LA 2FA", "le-warm-up": "LE WARM-UP", "la-publication": "LA PUBLICATION", "le-secret": "LE SECRET"}
for i, (salon, nom) in enumerate(ETAPES.items(), 1):
    suite = [*ETAPES, None][i]
    fin = f":prime_fleche: **C'est fait ? Passe à l'étape {i + 1} :** #{suite}" if suite else ":prime_trophee: **Tu as tout vu. Maintenant, à toi de jouer !**"
    MODELES[f"Étape {i}"] = (ROUGE, f"etape_{i}.webp", f"""## :prime_fusee: ÉTAPE {i} : {nom}
:prime_video: **{"On commence ici" if i == 1 else f"Tu es à l'étape {i}"}. Regarde cette vidéo.**
{fin}""")
# envoyés un par un sous « Texte lien » : un appui long suffit pour en copier un seul
TEXTES_LIEN = ["come say hiii 💕", "come chat with meee 🎀", "don’t be shyyy 🥺", "text meee 💌", "come talkkk 🤭", "hiii youuu 💕", "dm meee 🎀", "let’s chattt 💬", "heyyy cutieee 🥰", "come hereee 🤭", "say hiii babeee 💕", "message meee 💌", "come chillll 🧸"]
VOCAL = ("🎙️ REJOINDRE LE VOCAL", "#ENTRETIEN")
BOUTONS = dict.fromkeys(("Annonce entretiens (dorée)", "Rappel 14h", "Rappel 19h", "On est en entretien"), VOCAL) | {"Bienvenue chez PRIME": ("Passer mon entretien", "#instagram"), "Témoignages (dorée)": ("Passer mon entretien", "#instagram"), "Grille de paiement (dorée)": ("Passer mon entretien", "#instagram"), "Preuves de paie (dorée)": ("Passer mon entretien", "#instagram"), "Entretien Instagram": ("Rejoindre le vocal", "#ENTRETIEN")}

VIDEOS = {"Bienvenue chez PRIME": "bienvenue_v4.mp4"} | {f"Étape {i}": "emplacement.mp4" for i in range(1, 6)} | {"Texte lien": "emplacement.mp4"}  # tout en bas du cadre

EMOJIS = collections.defaultdict(dict)  # id du bot -> {nom: emoji animé} : chaque bot a les siens, remplis au démarrage
SECOURS = {"prime_micro": "🎙️", "prime_cloche": "🔔", "prime_fleche": "👉", "prime_diamant": "💎", "prime_piece": "🪙", "prime_calendrier": "📅", "prime_courbe": "📈"}
SECOURS |= {n.replace("prime_", "or_"): e for n, e in SECOURS.items()}  # mêmes emojis en doré
SECOURS |= {"prime_video": "🎬", "prime_feu": "🔥", "prime_un": "1️⃣", "prime_deux": "2️⃣", "prime_trois": "3️⃣", "prime_trophee": "🏆", "prime_eclair": "⚡", "prime_chrono": "⏱️", "prime_lien": "🔗", "prime_attention": "⚠️", "prime_cadeau": "🎁", "prime_argent": "💵", "prime_cible": "🎯", "prime_fusee": "🚀", "prime_couronne": "👑", "prime_etoile": "⭐", "prime_telephone": "📱"}  # seulement en rouge

async def charger_emojis(client):
    """Donne au bot les emojis de images/emojis : ils marchent sur tous les serveurs, sans Nitro."""
    siens = EMOJIS[client.user.id]
    try:
        siens.update({e.name: str(e) for e in await client.fetch_application_emojis()})
        for f in (IMAGES / "emojis").glob("*.gif"):
            if f.stem not in siens:
                siens[f.stem] = str(await client.create_application_emoji(name=f.stem, image=f.read_bytes()))
    except discord.HTTPException as ex:
        print("Emojis:", repr(ex))  # les emojis normaux prennent le relais

def emojis(guild, texte):
    """« :nom: » devient l'emoji du bot ou celui du serveur."""
    serveur = {e.name: str(e) for e in guild.emojis}
    return re.sub(r"(?<!<)(?<!<a):(\w+):", lambda m: EMOJIS[guild.me.id].get(m[1]) or serveur.get(m[1]) or SECOURS.get(m[1]) or m[0], texte)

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
        self.video = None  # (nom, contenu)
        self.photos = []  # [(nom, contenu)] : envoyées juste en dessous du cadre, comme les stories

    def fichiers(self):
        return [discord.File(io.BytesIO(contenu), nom) for nom, contenu in filter(None, (self.image, self.video))]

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
        if self.video:
            c.add_item(ui.MediaGallery(discord.MediaGalleryItem(f"attachment://{self.video[0]}")))
        return c

    def message(self):
        return ui.LayoutView(timeout=None).add_item(self.cadre())

    def vide(self):
        """Juste des photos : ni texte, ni bannière, ni vidéo."""
        return not (self.texte.strip(" \n-") or self.image or self.video)

    def grilles(self):
        """Les photos par 6 : Discord les range en 3 colonnes, comme dans « story »."""
        return [[discord.File(io.BytesIO(contenu), nom) for nom, contenu in self.photos[i:i + 6]] for i in range(0, len(self.photos), 6)]

class Apercu(ui.LayoutView):
    def __init__(self, b):
        super().__init__(timeout=840)  # Discord coupe un aperçu privé au bout de 15 minutes
        self.b, self.parti = b, False
        self.add_item(ui.TextDisplay(f"-# 👀 Aperçu, toi seul le vois. Il partira dans {b.salon.mention}"))
        if not b.vide():
            self.add_item(b.cadre())
        if montrees := b.photos[:10 - len(b.fichiers())]:  # 10 fichiers au plus par message
            self.add_item(ui.MediaGallery(*(discord.MediaGalleryItem(f"attachment://{nom}") for nom, _ in montrees)))
            if len(montrees) < len(b.photos):
                self.add_item(ui.TextDisplay(f"-# + {len(b.photos) - len(montrees)} photo(s) en plus à l'envoi"))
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
            m = None
            if not self.b.vide():
                m = await self.b.salon.send(view=self.b.message(), files=self.b.fichiers(), allowed_mentions=discord.AllowedMentions.all())
            fin = "✅ Envoyé"
            try:
                for grille in self.b.grilles():
                    m = await self.b.salon.send(files=grille, silent=True)
            except discord.HTTPException as ex:
                if not m:
                    raise
                print("Envoi des photos:", repr(ex))  # le début est déjà parti : on ne renvoie pas tout
                fin = "⚠️ Le message est parti, mais pas toutes les photos. Renvoie celles qui manquent"
            fin += f" : {m.jump_url}"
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
        self.texte = ui.TextInput(style=discord.TextStyle.paragraph, default=b.texte, max_length=3000, required=False)
        self.banniere = ui.FileUpload(required=False, min_values=0, max_values=1)
        self.photos = ui.FileUpload(required=False, min_values=0, max_values=10)
        self.bouton = ui.TextInput(placeholder="Aller à l'entretien", default=b.bouton, required=False, max_length=80)
        self.lien = ui.TextInput(placeholder="#nom-du-salon ou https://...", default=b.lien, required=False, max_length=400)
        haut = "Il y en a déjà une. Mets-en une autre pour la remplacer." if b.image else "La grande image tout en haut du message."
        bas = f"Tu en as déjà {len(b.photos)}. En remettre les remplace toutes." if b.photos else "Elles partent en dessous, en grille, comme dans story."
        for nom, champ, detail in (("Texte (--- fait un trait)", self.texte, None), ("🖼️ BANNIÈRE (1 seule)", self.banniere, haut), ("📸 PHOTOS / CONTENU (jusqu'à 10)", self.photos, bas), ("Bouton (facultatif)", self.bouton, None), ("Le bouton mène où ?", self.lien, None)):
            self.add_item(ui.Label(text=nom, component=champ, description=detail))

    async def on_submit(self, it):
        b = self.b
        b.texte, b.bouton, b.lien = self.texte.value, self.bouton.value.strip(), self.lien.value.strip()
        alertes = []
        if bool(b.bouton) != bool(b.lien) or (b.lien and not adresse(it.guild, b.lien)):
            alertes.append("⚠️ J'ai enlevé le bouton : il faut son texte **et** un salon qui existe (#nom) ou un lien https://")
            b.bouton = b.lien = ""
        if b.vide() and not (b.photos or self.photos.values or self.banniere.values):
            return await it.response.send_message("❌ Mets un texte ou des photos.", ephemeral=True)
        # on répond d'abord à Discord : télécharger plusieurs images peut prendre plus de 3 secondes
        await (it.response.defer() if it.message else it.response.defer(ephemeral=True, thinking=True))
        photos, rates = await telecharger([*self.banniere.values, *self.photos.values], it.guild.filesize_limit)
        if rates:
            alertes.append(f"⚠️ Pas ajouté : {', '.join(rates)}. Il faut des images png, jpg, gif ou webp, pas trop lourdes.")
        if self.banniere.values and photos and photos[0][0].startswith("prime_1."):
            nom, contenu = photos.pop(0)
            b.image = nom.replace("prime_1", "banniere"), contenu
        b.photos = photos or b.photos
        if b.vide() and not b.photos:
            return await it.followup.send("\n".join(alertes), ephemeral=True)
        if b.vide() and b.bouton:
            alertes.append("⚠️ J'ai enlevé le bouton : il lui faut un texte ou une bannière.")
            b.bouton = b.lien = ""
        if it.message:  # ouvert depuis « Modifier » : on remplace l'aperçu
            await it.edit_original_response(view=Apercu(b), attachments=b.fichiers(), allowed_mentions=discord.AllowedMentions.none())
        else:
            await it.followup.send(view=Apercu(b), files=b.fichiers(), ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
        if alertes:
            await it.followup.send("\n".join(alertes), ephemeral=True)

TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp"}

def extension(piece):
    return TYPES.get((piece.content_type or "").split(";")[0])

def alleger(contenu):
    """En jpg, pour que les VA puissent la remettre directement sur Instagram."""
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(contenu))).convert("RGBA")
    im.thumbnail((2000, 2600))
    fond = Image.new("RGBA", im.size, "white")
    fond.alpha_composite(im)
    f = io.BytesIO()
    fond.convert("RGB").save(f, "JPEG", quality=92)
    return f.getvalue()

async def telecharger(pieces, limite):
    """-> ([(nom, contenu)], [noms refusés]). Plusieurs grosses photos ensemble dépasseraient la limite de Discord : on les allège."""
    async def une(i, p):
        if not (ext := extension(p)):
            return None
        try:
            contenu = await p.read()
            if ext != "gif" and len(contenu) > limite // 8:
                contenu, ext = await asyncio.to_thread(alleger, contenu), "jpg"
        except (discord.HTTPException, OSError) as ex:
            print("Image:", p.filename, repr(ex))
            return None
        return (f"prime_{i}.{ext}", contenu)
    photos, rates, total = [], [], 0
    for p, lue in zip(pieces, await asyncio.gather(*(une(i, p) for i, p in enumerate(pieces, 1)))):
        if lue and total + len(lue[1]) <= limite * 2:
            photos.append(lue)
            total += len(lue[1])
        else:
            rates.append(p.filename)
    return photos, rates

async def ouvrir(it, modele, salon, couleur_choisie=None):
    if not await liens.admin(it):
        return
    couleur, banniere, texte = MODELES[modele]
    img = (banniere, (IMAGES / banniere).read_bytes()) if banniere else None
    couleur = COULEURS.get(couleur_choisie, couleur)
    if couleur == OR:
        texte = texte.replace(":prime_", ":or_")
    b = Brouillon(salon or it.channel, couleur, img, texte)
    if modele in VIDEOS:
        b.video = (VIDEOS[modele], (IMAGES / VIDEOS[modele]).read_bytes())
    b.bouton, b.lien = BOUTONS.get(modele, ("", ""))
    await it.response.send_modal(Formulaire(b))
