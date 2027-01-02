"""PRIME, le bot de l'agence : il tourne à côté d'Estelle et tient les salons d'argent."""
import asyncio, re
import discord
from discord import app_commands
from discord.ext import tasks
import affichage
import saisons
import arrivee
import invitation
import liens
import horaires
import messages
import rangs
import liens_discord
import protection
import subs

# salon -> modèle de messages.py. « les-rangs » est dans rangs.py.
SALONS = {"grille-de-paie": "Grille de paiement (rouge)", "voir-mes-subs": "Découvre tes subs", "preuves-de-paie": "Preuves de paie (rouge)", "inviter-un-ami": "Inviter un ami", "champion": "Champion", "roue": "La roue", "challenge": "Challenge", "』lien": "Texte lien",
          **{salon: f"Étape {i}" for i, salon in enumerate(messages.ETAPES, 1)}}

PRESENTATION = (1579234985074757772, "meilleures agences OFM de France")  # salon 💎・PRIME de PRIME | RECRUTEMENT, message que PRIME reprend à Estelle

ESTELLE = {1586374815999070208: "Parrainage (dorée)", 1586378355492786328: "Qui t'a invité",
           1579223206781386832: "Flex", 1578497022544191629: "Vidéos gagnantes", 1573994663399137330: "Story", 1579234484618797108: "Suggestions"}  # salons tenus par Estelle, par numéro : Ayman peut les renommer
STORY = 1573994663399137330
INVITATION = "https://discord.gg/RdkKa3yHB"

class BoutonInviter(discord.ui.Button):
    """Répond avec le lien seul : sur téléphone, un appui long suffit pour le copier."""
    def __init__(self, emoji=None):
        super().__init__(label="COPIER LE LIEN", style=discord.ButtonStyle.danger, custom_id="prime_inviter", emoji=emoji)

    async def callback(self, it):
        await it.response.send_message(INVITATION, ephemeral=True, suppress_embeds=True)

class Prime(discord.Client):
    def __init__(self, estelle, membres=True):
        intents = discord.Intents.default()
        intents.members = membres  # à activer aussi sur discord.com/developers, sinon Discord refuse la connexion
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)
        self.estelle = estelle

    async def setup_hook(self):
        self.add_view(discord.ui.View(timeout=None).add_item(BoutonInviter()).add_item(subs.BoutonSubs()).add_item(saisons.Demarrer()).add_item(saisons.Arreter()))
        await self.tree.sync()
        await messages.charger_emojis(self)

    async def on_ready(self):  # au démarrage, PRIME poste ce qui manque
        await self.estelle.wait_until_ready()
        if guild := self.get_guild(rangs.SERVEUR_ID):
            print("PRIME:", await installer(self, guild))
        try:
            print("Présentation:", await reprendre(self, *PRESENTATION))
        except Exception as ex:  # rien n'est perdu : le message d'Estelle reste
            print("Présentation:", repr(ex))
        for bot in (self.estelle, self):
            try:
                await horaires.tout_corriger(bot)
            except Exception as ex:  # ne doit jamais bloquer le démarrage
                print("Horaires:", repr(ex))
        try:
            if guild:
                await rangs.comme_va(guild, arrivee.role_va(guild))
        except Exception as ex:
            print("Permissions des rangs:", repr(ex))
        try:
            await horaires.sans_video(self)
        except Exception as ex:
            print("Bienvenue sans vidéo:", repr(ex))
        if not affichage.boucle.is_running():  # Discord peut rappeler on_ready après une coupure
            affichage.boucle.start(self)

        for sid in liens_discord.SERVEURS:
            try:
                if g := self.get_guild(sid):
                    await liens_discord.sans_everyone(g)
            except Exception as ex:
                print("@everyone:", repr(ex))
        for g in self.estelle.guilds:  # elle surveille les liens : elle doit tout lire
            print("Estelle ne lit pas:", g.name, [s.name for s in [*g.text_channels, *g.voice_channels] if not s.permissions_for(g.me).read_messages])
        if not protection.boucle.is_running():
            protection.boucle.start(self)
        if not self.oublies.is_running():
            self.oublies.start()

    @tasks.loop(minutes=1)
    async def oublies(self):
        try:
            await arrivee.oublies(self)
        except Exception as ex:  # on réessaie à la minute suivante
            print("Arrivées oubliées:", repr(ex))

    async def on_member_join(self, va):
        print("Arrivée signalée:", va.name, "sur", va.guild.name)
        await (arrivee.recrue if va.guild.id == arrivee.RECRUTEMENT_ID else arrivee.accueillir)(va)

    async def on_raw_member_remove(self, depart):
        if guild := self.get_guild(depart.guild_id):
            await arrivee.depart(guild, depart.user.id)

def titre(texte):
    """« ## :emoji: CHAQUE SUB » -> « CHAQUE SUB » : sert à reconnaître un message déjà posté."""
    return re.sub(r"^#+\s*(:\w+:\s*)?", "", texte.split("\n")[0]).strip()

async def trouves(salon, bot_id, marque):
    return [m async for m in salon.history(limit=200) if m.author.id == bot_id and any(marque in str(c.to_dict()) for c in m.components)]

def contenu(composants):
    """Textes, boutons et noms des images d'un message, pour voir s'il a changé."""
    vus = []
    def lire(x):
        if isinstance(x, list):
            for y in x: lire(y)
        elif isinstance(x, dict):
            vus.extend(str(x[k]).strip() for k in ("content", "label") if x.get(k))
            if x.get("media"):
                vus.append(x["media"]["url"].split("?")[0].rsplit("/", 1)[-1])
            lire(x.get("components")); lire(x.get("items"))
    lire(composants)
    return vus

async def poster(salon, modele, ancien=None):
    """Envoie le message, ou met à jour l'ancien s'il a changé."""
    couleur, banniere, texte = messages.MODELES[modele]
    b = messages.Brouillon(salon, couleur, (banniere, (messages.IMAGES / banniere).read_bytes()), texte)
    if modele in messages.VIDEOS:
        b.video = (messages.VIDEOS[modele], (messages.IMAGES / messages.VIDEOS[modele]).read_bytes())
    vue = b.message()
    if modele in ("Inviter un ami", "Parrainage (dorée)"):
        bouton = BoutonInviter(messages.emojis(salon.guild, ":prime_lien:")) if couleur == messages.ROUGE else BoutonInviter("🔗")
        if couleur == messages.OR:
            bouton.style = discord.ButtonStyle.secondary
        vue.children[0].add_item(discord.ui.ActionRow(bouton))
    if modele == "Découvre tes subs" and subs.cle():  # sans la clé PRIME Link, le bouton ne servirait à rien
        vue.children[0].add_item(discord.ui.ActionRow(subs.BoutonSubs(messages.emojis(salon.guild, ":prime_courbe:"))))
    if modele == "Qui t'a invité":
        vue.children[0].add_item(discord.ui.ActionRow(invitation.ChoixParrain())).add_item(discord.ui.ActionRow(invitation.Personne()))
    personne = discord.AllowedMentions.none()
    if not ancien:
        await salon.send(view=vue, files=b.fichiers(), allowed_mentions=personne, silent=True)
    elif contenu([c.to_dict() for c in ancien.components]) != contenu(vue.to_components()):
        await ancien.edit(view=vue, attachments=b.fichiers(), allowed_mentions=personne)

async def stories(salon, bot_id):
    """Remet sous la bannière les images déposées dans le salon par l'équipe, chacune une seule fois. Les originaux restent."""
    siens, images = set(), []
    async for m in salon.history(limit=200, oldest_first=True):
        if m.author.id == bot_id:
            siens |= {a.filename for a in m.attachments}
        elif not m.author.bot:  # une bannière est très large : ce n'est pas une story
            images += [a for a in m.attachments if (a.content_type or "").startswith("image/") and (a.width or 0) < 2 * (a.height or 1)]
    nouvelles = [a for a in images if a.filename not in siens and a.size < salon.guild.filesize_limit]
    for i in range(0, len(nouvelles), 6):
        await salon.send(files=[await a.to_file() for a in nouvelles[i:i + 6]], silent=True)

async def tenir(estelle):
    """Estelle poste ou met à jour ses messages, sur les deux serveurs."""
    async with verrou:
        for numero, modele in ESTELLE.items():
            if not (salon := estelle.get_channel(numero)):
                print("Estelle: salon introuvable", modele)
                continue
            try:
                miens = await trouves(salon, estelle.user.id, titre(messages.MODELES[modele][2]))
                await poster(salon, modele, miens[-1] if miens else None)
                if numero == STORY:
                    await stories(salon, estelle.user.id)
            except discord.HTTPException as ex:
                print("Estelle:", modele, repr(ex))

def copie(salon, message, fichiers):
    """Le même message, réécrit pour un autre bot : chaque bot doit utiliser ses propres emojis. fichiers : {nom: contenu}"""
    cadre = message.components[0].to_dict()
    textes, bouton, medias = [], None, []
    for c in cadre["components"]:
        if c["type"] == 10:
            textes.append(re.sub(r"<a?(:\w+:)\d+>", r"\1", c["content"]))
        elif c["type"] == 1:
            bouton = c["components"][0]
        elif c["type"] == 12:
            medias += [nom_fichier(i) for i in c["items"]]
    b = messages.Brouillon(salon, cadre.get("accent_color"), None, "\n---\n".join(textes))
    image = [n for n in medias if not n.endswith((".mp4", ".mov", ".webm"))]
    video = [n for n in medias if n not in image]
    b.image = (image[0], fichiers[image[0]]) if image else None
    b.video = (video[0], fichiers[video[0]]) if video else None
    if bouton:
        b.bouton, b.lien = bouton["label"], bouton["url"]
    return b

def nom_fichier(item):
    return item["media"]["url"].split("?")[0].rsplit("/", 1)[-1]

async def reprendre(prime, salon_id, marque):
    """PRIME renvoie à l'identique le message d'Estelle, puis elle efface le sien. Sans effet s'il est déjà repris."""
    async with verrou:
        chez_estelle, salon = prime.estelle.get_channel(salon_id), prime.get_channel(salon_id)
        if not chez_estelle or not salon:
            return "salon introuvable"
        siens = await trouves(chez_estelle, prime.estelle.user.id, marque)
        if not siens:
            return "rien à reprendre"
        if not await trouves(salon, prime.user.id, marque):
            medias = [i for c in siens[0].components[0].to_dict()["components"] if c["type"] == 12 for i in c["items"]]
            fichiers = {nom_fichier(i): await prime.http.get_from_cdn(i["media"]["url"]) for i in medias}
            b = copie(salon, siens[0], fichiers)
            await salon.send(view=b.message(), files=b.fichiers(), allowed_mentions=discord.AllowedMentions.none(), silent=True)
        for m in siens:
            await m.delete()
        return "✅ repris par PRIME"

async def secours(estelle):
    """PRIME n'est pas allumé : Estelle poste « inviter-un-ami » en attendant, une seule fois."""
    await estelle.wait_until_ready()
    guild = estelle.get_guild(rangs.SERVEUR_ID)
    salon = guild and messages.trouver(guild, "inviter-un-ami")
    if not salon:
        return print("Inviter un ami: salon introuvable")
    marque = titre(messages.MODELES["Inviter un ami"][2])
    try:
        if not [m async for m in salon.history(limit=200) if any(marque in str(c.to_dict()) for c in m.components)]:
            await poster(salon, "Inviter un ami")
    except discord.HTTPException as ex:
        print("Inviter un ami:", repr(ex))

verrou = asyncio.Lock()  # démarrage et commande en même temps : pas de doublon

async def installer(prime, guild):
    """PRIME poste ce qui manque, puis Estelle efface ses doublons. Rejouable sans risque. -> bilan"""
    async with verrou:
        return await _installer(prime, guild)

async def _installer(prime, guild):
    bilan = []
    for nom, modele in {**SALONS, rangs.SALON: None}.items():
        salon = messages.trouver(guild, nom)
        if not salon:
            bilan.append(f"❌ {nom} : salon introuvable")
            continue
        # une étape change de numéro : c'est le même message, on le met à jour
        marque = rangs.TITRE if not modele else "ÉTAPE " if modele.startswith("Étape ") else titre(messages.MODELES[modele][2])
        try:
            miens = await trouves(salon, prime.user.id, marque)
            if modele:
                await poster(salon, modele, miens[0] if miens else None)
                if modele == "Texte lien":
                    deja = {m.content async for m in salon.history(limit=200) if m.author.id == prime.user.id}
                    for texte in messages.TEXTES_LIEN:
                        if texte not in deja:
                            await salon.send(texte, silent=True)
            elif not miens:
                if (reponse := await rangs.publier(guild)).startswith("❌"):
                    bilan.append(reponse)
                    continue
            # le message de PRIME est en ligne : Estelle enlève le sien
            chez_estelle = prime.estelle.get_channel(salon.id)
            for m in await trouves(chez_estelle, prime.estelle.user.id, marque) if chez_estelle else []:
                await m.delete()
            bilan.append(f"✅ {salon.mention}")
        except discord.HTTPException as ex:
            print("PRIME:", repr(ex))
            bilan.append(f"❌ {salon.mention} : donne-moi « Voir le salon », « Envoyer des messages », « Joindre des fichiers » et « Voir les anciens messages »")
    return "\n".join(bilan)

async def commande(it):
    if not await liens.admin(it):
        return
    if it.guild_id != rangs.SERVEUR_ID:
        return await it.response.send_message("❌ Tape cette commande dans PRIME | INSTAGRAM.", ephemeral=True)
    await it.response.defer(ephemeral=True, thinking=True)
    await it.followup.send(await installer(it.client, it.guild), ephemeral=True)
