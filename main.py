import os, json, random, sys
import discord
from discord import app_commands
import liens
import messages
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

TEXTE_VIDEO = """## :prime_video: PRENDS TA VIDÉO
:prime_un: Appuie sur **le bouton**
:prime_deux: Télécharge **la vidéo**
:prime_trois: Poste-la sur **tes comptes**
---
:prime_feu: **Plus tu testes, plus tu as de chances de percer !**"""

def panneau_video(salon):
    """-> (message, fichiers) : bannière, étapes et bouton dans le même cadre."""
    b = messages.Brouillon(salon, messages.COULEURS["Rouge"], ("videos.webp", (messages.IMAGES / "videos.webp").read_bytes()), TEXTE_VIDEO)
    vue = b.message()
    vue.children[0].add_item(discord.ui.ActionRow(BoutonVideo(messages.emojis(salon.guild, ":prime_video:"))))
    return vue, b.fichiers()

class Bot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True  # nécessaire pour voir les vidéos du salon stock
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        self.add_view(liens.PanneauLiens())
        self.add_view(discord.ui.View(timeout=None).add_item(BoutonVideo()))  # le bouton marche encore après un redémarrage
        await self.tree.sync()
        await messages.charger_emojis(self)
        self.vocal = vocal.boucle(self)
        self.vocal.start()

bot = Bot()

@bot.tree.command(name="installer_video", description="Poste le panneau vidéo dans ce salon")
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def installer_video(it: discord.Interaction):
    if not await liens.admin(it):
        return
    await it.response.defer(ephemeral=True, thinking=True)
    try:
        anciens = [m async for m in it.channel.history(limit=200) if m.author.id == it.guild.me.id and any('"prime_video"' in json.dumps(c.to_dict()) for c in m.components)]
        vue, fichiers = panneau_video(it.channel)
        await it.channel.send(view=vue, files=fichiers, silent=True)
        for m in anciens:  # le nouveau est en ligne : on enlève l'ancien
            await m.delete()
    except discord.HTTPException as ex:
        print("Panneau vidéo:", repr(ex))
        return await it.followup.send("❌ Discord a refusé. Donne-moi « Voir le salon », « Envoyer des messages », « Joindre des fichiers » et « Voir les anciens messages ».", ephemeral=True)
    await it.followup.send("✅ Panneau installé !", ephemeral=True)

@bot.tree.command(name="installer_liens", description="Crée le salon privé admin avec le bouton CRÉER UN LIEN")
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def installer_liens(it: discord.Interaction):
    await liens.installer(it)

@bot.tree.command(name="envoyer", description="Estelle envoie un message au style PRIME (tu vois l'aperçu avant)")
@app_commands.describe(modele="Un message déjà prêt, ou libre", image="Ta bannière (remplace celle du modèle)", salon="Où l'envoyer (sinon : ici)", couleur="La bande sur le côté")
@app_commands.choices(modele=[app_commands.Choice(name=n, value=n) for n in messages.MODELES], couleur=[app_commands.Choice(name=n, value=n) for n in messages.COULEURS])
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def envoyer(it: discord.Interaction, modele: str, image: discord.Attachment | None = None, salon: discord.TextChannel | None = None, couleur: str | None = None):
    await messages.ouvrir(it, modele, image, salon, couleur)

@bot.tree.command(name="rangs", description="Poste ou met à jour le message des rangs dans les-rangs")
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def commande_rangs(it: discord.Interaction):
    await rangs.commande(it)

if __name__ == "__main__":
    if sys.argv[1:] == ["test"]:
        vids = [{"id": str(i)} for i in range(5)]
        counts = {"0": 3, "1": 3}
        assert all(pick(vids, set(), counts)["id"] in {"2", "3", "4"} for _ in range(50))
        assert pick(vids, {"2", "3", "4"}, counts)["id"] in {"0", "1"}
        assert pick(vids, {"0", "1", "2", "3", "4"}, counts)
        print("test ok")
    else:
        bot.run(os.environ["DISCORD_TOKEN"])
