import os, json, random, sys
import discord
from discord import app_commands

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

class Panneau(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🎬   OBTENIR UNE VIDÉO   🎬", style=discord.ButtonStyle.danger, custom_id="prime_video")
    async def obtenir(self, it: discord.Interaction, _):
        await it.response.defer(ephemeral=True, thinking=True)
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
            e = discord.Embed(
                title="💎  TA VIDÉO EST PRÊTE",
                description=("**Poste-la sur plusieurs comptes.**\n"
                             "Elle marche pas ? Reviens cliquer pour en avoir une autre 🔁"),
                color=0xE11D2E)
            e.set_image(url="attachment://ta_video.png")
            files = [discord.File("ta_video.png")]
            if a.size < it.guild.filesize_limit - 400_000:  # marge pour la bannière
                files.append(await a.to_file())
                await it.followup.send(embed=e, files=files, ephemeral=True)
            else:  # trop lourde pour être renvoyée par un bot → lien Discord, elle se lit quand même dans le chat
                await it.followup.send(embed=e, files=files, ephemeral=True)
                await it.followup.send(a.url, ephemeral=True)
        except Exception as ex:
            print("Erreur:", repr(ex))
            await it.followup.send("❌ Petit souci, réessaie dans 1 minute.", ephemeral=True)

class Bot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True  # nécessaire pour voir les vidéos du salon stock
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        self.add_view(Panneau())  # le bouton marche encore après un redémarrage
        await self.tree.sync()

bot = Bot()

@bot.tree.command(name="installer_video", description="Poste le panneau vidéo dans ce salon")
@app_commands.default_permissions(administrator=True)
async def installer_video(it: discord.Interaction):
    e = discord.Embed(
        title="💎  VIDÉO À TESTER",
        description=(
            "**1.** Appuie sur le bouton 👇 tu reçois une vidéo\n"
            "**2.** Poste-la sur **plusieurs comptes**\n"
            "**3.** Elle marche ? 🔥 Elle passe dans **#vidéo-gagnante** → tu n'as plus qu'à la reprendre\n"
            "**4.** Elle marche pas ? 🔁 Reviens ici et prends-en une autre\n\n"
            "🎯 Objectif : **trouver la gagnante et faire un max de subs**\n"
            "🔒 Toi seul vois ta vidéo."),
        color=0xE11D2E)
    e.set_image(url="attachment://banner.png")
    await it.channel.send(embed=e, view=Panneau(), file=discord.File("banner.png"))
    await it.response.send_message("✅ Panneau installé !", ephemeral=True)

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
