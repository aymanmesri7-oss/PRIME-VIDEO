import asyncio, os, json, random, sys
import discord
from discord import app_commands
import arrivee
import bureau
import invitation
import liens
import messages
import prime
import subs
import rangs
import vocal

STOCK_ID = int(os.environ.get("STOCK_CHANNEL_ID", "1573994663713706179"))  # salon privé où tu déposes les vidéos
HIST_FILE = "historique.json"
VIDEO_EXT = (".mp4", ".mov", ".m4v", ".webm")

# ponytail: historique en JSON local, remis à zéro si Railway redéploie. Volume Railway si besoin de le garder.
try:
    hist = json.load(open(HIST_FILE))
except Exception:
    hist = {"seen": {}, "counts": {}}

def pick(videos, seen, counts):
    """Vidéo jamais reçue par ce VA, et parmi elles la moins distribuée à l'équipe."""
    fresh = [v for v in videos if v["id"] not in seen] or videos
    low = min(counts.get(v["id"], 0) for v in fresh)
    return random.choice([v for v in fresh if counts.get(v["id"], 0) == low])

async def list_videos(client):
    # ponytail: relit tout le salon à chaque clic, cache si le stock dépasse quelques milliers de vidéos
    ch = client.get_channel(STOCK_ID) or await client.fetch_channel(STOCK_ID)
    vids = []
    async for m in ch.history(limit=None):
        for a in m.attachments:
            if a.filename.lower().endswith(VIDEO_EXT):
                vids.append({"id": f"{m.id}-{a.id}", "att": a})
    return vids

async def donner_video(it: discord.Interaction):
    await it.response.defer(ephemeral=True, thinking=True)
    titre = messages.emojis(it.guild, "# :prime_video: TA VIDÉO À TESTER")
    try:
        videos = await list_videos(it.client)
        if not videos:
            return await it.followup.send("❌ Aucune vidéo dispo pour le moment, reviens plus tard.", ephemeral=True)

        uid = str(it.user.id)
        seen = hist["seen"].setdefault(uid, [])
        if {v["id"] for v in videos} <= set(seen):
            seen.clear()  # il a tout vu → on recommence
        v = pick(videos, set(seen), hist["counts"])
        seen.append(v["id"])
        hist["counts"][v["id"]] = hist["counts"].get(v["id"], 0) + 1
        json.dump(hist, open(HIST_FILE, "w"))

        a = v["att"]
        if a.size < it.guild.filesize_limit:
            await it.followup.send(titre, file=await a.to_file(), ephemeral=True)
        else:  # trop lourde pour être renvoyée par un bot → lien Discord, elle se lit quand même dans le chat
            await it.followup.send(f"{titre}\n{a.url}", ephemeral=True)
    except Exception as ex:
        print("Erreur:", repr(ex))
        await it.followup.send("❌ Petit souci, réessaie dans 1 minute.", ephemeral=True)

class BoutonVideo(discord.ui.Button):
    def __init__(self, emoji=None):
        super().__init__(label="OBTENIR UNE VIDÉO", style=discord.ButtonStyle.danger, custom_id="prime_video", emoji=emoji)

    async def callback(self, it: discord.Interaction):
        await donner_video(it)

# un panneau : (bouton, emoji du bouton, bannière, texte)
PANNEAU_VIDEO = (BoutonVideo, ":prime_video:", "videos.webp", """## :prime_video: PRENDS TA VIDÉO
:prime_un: Appuie sur **le bouton**
:prime_deux: Télécharge **la vidéo**
:prime_trois: Poste-la sur **tes comptes**
---
:prime_feu: **Plus tu testes, plus tu as de chances de percer !**""")
PANNEAU_LIEN = (liens.BoutonLien, ":prime_lien:", "lien.webp", """## :prime_lien: CRÉE LE LIEN D'UN VA
:prime_un: Appuie sur **le bouton**
:prime_deux: Colle **le pseudo du VA**
:prime_trois: Envoie-lui **son lien**""")

def panneau(salon, bouton, emoji, banniere, texte):
    """-> (message, fichiers) : bannière, étapes et bouton dans le même cadre."""
    b = messages.Brouillon(salon, messages.ROUGE, (banniere, (messages.IMAGES / banniere).read_bytes()), texte)
    vue = b.message()
    rangee = discord.ui.ActionRow(bouton(messages.emojis(salon.guild, emoji)))
    if bouton is liens.BoutonLien:
        rangee.add_item(liens.BoutonSupprimer())
    vue.children[0].add_item(rangee)
    return vue, b.fichiers()

async def poser(it, salon, modele):
    """Poste le panneau, puis enlève l'ancien (reconnu à son bouton)."""
    try:
        marque = json.dumps(modele[0]().custom_id)
        anciens = [m async for m in salon.history(limit=200) if m.author.id == it.guild.me.id and any(marque in json.dumps(c.to_dict()) for c in m.components)]
        vue, fichiers = panneau(salon, *modele)
        await salon.send(view=vue, files=fichiers, silent=True)
        for m in anciens:
            await m.delete()
    except discord.HTTPException as ex:
        print("Panneau:", repr(ex))
        return await it.followup.send("❌ Discord a refusé. Donne-moi « Voir le salon », « Envoyer des messages », « Joindre des fichiers » et « Voir les anciens messages ».", ephemeral=True)
    await it.followup.send(f"✅ Panneau installé : {salon.mention}", ephemeral=True)

async def tenir_liens(client):
    """Le panneau des liens déjà posté reçoit ses nouveaux boutons, sans changer de place."""
    for guild in client.guilds:
        if not (salon := messages.trouver(guild, liens.SALON)):
            continue
        try:
            async for m in salon.history(limit=200):
                contenu = json.dumps([c.to_dict() for c in m.components])
                if m.author.id == client.user.id and '"prime_lien"' in contenu and '"prime_lien_supprimer"' not in contenu:
                    vue, fichiers = panneau(salon, *PANNEAU_LIEN)
                    await m.edit(view=vue, attachments=fichiers)
        except discord.HTTPException as ex:
            print("Panneau des liens:", repr(ex))

async def lire_salons(client):
    """Temporaire, lecture seule : écrit dans les journaux ce que contiennent ces 4 salons."""
    if not (guild := client.get_guild(rangs.SERVEUR_ID)):
        return
    for nom in ("nom", "bio", "photo-de-profil", "compte-à-suivre"):
        salon = next((s for s in guild.text_channels if s.name.split("』")[-1].strip("-・ ") == nom), None)
        if not salon:
            print("LECTURE salon introuvable", nom)
            continue
        try:
            async for m in salon.history(limit=200, oldest_first=True):
                print("LECTURE", json.dumps({"salon": nom, "id": salon.id, "msg": m.id, "bot": m.author.bot, "texte": m.content, "embeds": [x.to_dict() for x in m.embeds], "blocs": prime.contenu([c.to_dict() for c in m.components]), "fichiers": [[x.filename, x.content_type, x.width, x.height, x.size] for x in m.attachments]}, ensure_ascii=False), flush=True)
        except discord.HTTPException as ex:
            print("LECTURE", nom, repr(ex))

class Bot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True  # nécessaire pour voir les vidéos du salon stock
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        self.add_view(discord.ui.View(timeout=None).add_item(liens.BoutonLien()).add_item(liens.BoutonSupprimer()).add_item(BoutonVideo()).add_item(prime.BoutonInviter()).add_item(invitation.Personne()).add_item(invitation.ChoixParrain()))  # les boutons marchent encore après un redémarrage
        await self.tree.sync()
        await messages.charger_emojis(self)
        self.vocal = vocal.boucle(self)
        self.vocal.start()

    async def on_ready(self):
        await tenir_liens(self)
        await prime.tenir(self)
        await lire_salons(self)

    async def on_voice_state_update(self, _membre, avant, apres):
        await vocal.mouvement(self, avant, apres)

    async def on_message(self, m):  # secours : le message « X vient d'arriver » de Discord, si PRIME n'a pas le droit de voir les arrivées
        if m.type is discord.MessageType.new_member and bureau.parleur and not bureau.parleur.intents.members and (g := bureau.parleur.get_guild(m.guild.id)):
            va = await g.fetch_member(m.author.id)
            await (arrivee.bienvenue if g.id == arrivee.RECRUTEMENT_ID else arrivee.accueillir)(va)

bot = bureau.estelle = Bot()

@app_commands.command(name="bureaux", description="Met le message d'accueil et ta vidéo à jour dans tous les bureaux")
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def commande_bureaux(it: discord.Interaction):
    await bureau.commande(it)

@app_commands.command(name="bienvenue", description="Envoie la bienvenue d'un membre dans le salon, tout le monde la voit")
@app_commands.describe(membre="Qui accueillir (sinon : toi)")
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def commande_bienvenue(it: discord.Interaction, membre: discord.Member | None = None):
    await arrivee.commande(it, membre or it.user)

@bot.tree.command(name="installer_video", description="Poste le panneau vidéo dans ce salon")
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def installer_video(it: discord.Interaction):
    if not await liens.admin(it):
        return
    await it.response.defer(ephemeral=True, thinking=True)
    await poser(it, it.channel, PANNEAU_VIDEO)

@bot.tree.command(name="installer_liens", description="Crée le salon privé admin avec le bouton CRÉER UN LIEN")
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def installer_liens(it: discord.Interaction):
    if not await liens.admin(it):
        return
    await it.response.defer(ephemeral=True, thinking=True)
    try:
        salon = messages.trouver(it.guild, liens.SALON) or await it.guild.create_text_channel(liens.SALON, overwrites={
            it.guild.default_role: discord.PermissionOverwrite(view_channel=False),  # les admins voient toujours tout
            it.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True)})
    except discord.Forbidden:
        return await it.followup.send("❌ Donne-moi la permission « Gérer les salons », puis retape la commande.", ephemeral=True)
    await poser(it, salon, PANNEAU_LIEN)

@app_commands.command(name="envoyer", description="Le bot envoie un message au style PRIME (tu vois l'aperçu avant)")
@app_commands.describe(modele="Un message déjà prêt, ou libre", image="Ta bannière (remplace celle du modèle)", salon="Où l'envoyer (sinon : ici)", couleur="La bande sur le côté")
@app_commands.choices(modele=[app_commands.Choice(name=n, value=n) for n in messages.MODELES if n not in {*prime.SALONS.values(), *prime.ESTELLE.values()}], couleur=[app_commands.Choice(name=n, value=n) for n in messages.COULEURS])
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def envoyer(it: discord.Interaction, modele: str, image: discord.Attachment | None = None, salon: discord.TextChannel | None = None, couleur: str | None = None):
    await messages.ouvrir(it, modele, image, salon, couleur)

@app_commands.command(name="rangs", description="Poste ou met à jour le message des rangs dans les-rangs")
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def commande_rangs(it: discord.Interaction):
    await rangs.commande(it)

@app_commands.command(name="installer_prime", description="PRIME reprend les salons d'argent : grille, subs, preuves, rangs")
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def installer_prime(it: discord.Interaction):
    await prime.commande(it)

@app_commands.command(name="subs", description="Les subs de chaque VA, et la dernière mise à jour")
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def commande_subs(it: discord.Interaction):
    await subs.etat(it)

PRIME_TOKEN = os.environ.get("PRIME_TOKEN", "").strip()
bot.tree.add_command(envoyer)
if not PRIME_TOKEN:
    bot.tree.add_command(commande_rangs)  # sans PRIME, Estelle garde les rangs
    bot.tree.add_command(commande_bureaux)

async def lancer():
    discord.utils.setup_logging()
    async def allumer_prime():
        try:
            for membres in (True, False):
                try:
                    async with prime.Prime(bot, membres) as p:
                        bureau.parleur = p
                        for c in (envoyer, commande_rangs, installer_prime, commande_bureaux, commande_bienvenue, commande_subs):
                            p.tree.add_command(c)
                        await p.start(PRIME_TOKEN)
                    break
                except discord.PrivilegedIntentsRequired:
                    print("PRIME redémarre sans voir les arrivées." + arrivee.REGLAGE)
        except Exception as ex:  # mauvais token : Estelle continue sans lui
            bureau.parleur = None
            print("PRIME ne démarre pas:", type(ex).__name__, ex)
            await prime.secours(bot)
    async with bot, asyncio.TaskGroup() as g:
        if PRIME_TOKEN:
            g.create_task(allumer_prime())
        else:
            g.create_task(prime.secours(bot))
        await bot.start(os.environ["DISCORD_TOKEN"])

if __name__ == "__main__":
    if sys.argv[1:] == ["test"]:
        vids = [{"id": str(i)} for i in range(5)]
        counts = {"0": 3, "1": 3}
        assert all(pick(vids, set(), counts)["id"] in {"2", "3", "4"} for _ in range(50))
        assert pick(vids, {"2", "3", "4"}, counts)["id"] in {"0", "1"}
        assert pick(vids, {"0", "1", "2", "3", "4"}, counts)
        print("test ok")
    else:
        asyncio.run(lancer())
