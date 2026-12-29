"""« Qui t'a invité » sur PRIME | INSTAGRAM, dans son bureau : le nouveau choisit son parrain, Estelle note le parrainage, PRIME l'ajoute à sa bienvenue."""
import asyncio
import discord
import arrivee
import messages

QUESTION = "qui-t-a-invité"
JOURNAL = "discussion"
verrou = asyncio.Lock()  # double clic : une seule réponse compte

async def demander(guild, va, son_bureau):
    """Estelle pose la question dans le bureau du nouveau : lui seul la voit (avec l'équipe). Elle s'efface quand il a répondu."""
    import prime  # prime.py importe déjà ce fichier
    if guild and son_bureau:
        await prime.poster(guild.get_channel(son_bureau.id) or await guild.fetch_channel(son_bureau.id), "Qui t'a invité")

async def demenager(estelle):
    """Les anciens appels « 👆 @untel dis-nous qui t'a invité », visibles par tout le monde, passent dans le bureau de chacun."""
    guild = estelle.get_guild(arrivee.rangs.SERVEUR_ID)
    salon = guild and messages.trouver(guild, QUESTION)
    if not salon:
        return
    for m in [m async for m in salon.history(limit=200) if m.author.id == estelle.user.id and not m.components and "dis-nous" in m.content]:
        for va in m.mentions:
            await demander(guild, va, arrivee.bureau_de(guild, va.id))
        await m.delete()
        print("Question déplacée dans le bureau de", [va.name for va in m.mentions])

async def repondre(it, parrain):
    """parrain : le membre choisi, ou None s'il est venu tout seul."""
    va = it.user
    chez_lui = it.channel.name.startswith("🏠")
    if chez_lui and arrivee.bureau_de(it.guild, va.id) != it.channel:  # l'équipe voit aussi ce bureau
        return await it.response.send_message("❌ C'est au VA de ce bureau de répondre.", ephemeral=True)
    if parrain and (parrain.bot or parrain.id == va.id):
        return await it.response.send_message("❌ Choisis la personne qui t'a invité, pas toi ni un bot.", ephemeral=True)
    await it.response.defer(ephemeral=True, thinking=True)
    async with verrou:
        try:
            ancien = await arrivee.sa_bienvenue(va)
            if ancien and "invité par <@" in arrivee.bureau.resume(ancien):  # un seul parrain par personne
                if chez_lui:
                    await it.message.delete()
                return await it.followup.send("✅ C'est déjà noté. Une erreur ? Écris-le dans ton bureau.", ephemeral=True)
            if parrain or not ancien:
                await arrivee.souhaiter(va, parrain, ancien)
        except discord.HTTPException as ex:
            await arrivee.alerter(it.guild, f"❌ Bienvenue de {va.mention} pas envoyée ({ex}). PRIME doit pouvoir écrire dans « bienvenue ».")
            return await it.followup.send("❌ Petit souci, réessaie dans 1 minute.", ephemeral=True)
    if parrain:
        try:
            await noter(it.guild, va, parrain)
        except discord.HTTPException as ex:
            await arrivee.alerter(it.guild, f"❌ Parrainage pas noté : {parrain.mention} a invité {va.mention} ({ex}).")
    try:
        if chez_lui:
            await it.message.delete()
    except discord.HTTPException as ex:
        print("Invitation:", repr(ex))
    await it.followup.send("✅ Merci, c'est noté !", ephemeral=True)

async def noter(guild, va, parrain):
    salon = next((s for s in guild.text_channels if JOURNAL in s.name.lower()), None)  # « discussions » marche aussi, jamais un vocal
    if not salon:
        return await arrivee.alerter(guild, f"❌ Salon « {JOURNAL} » introuvable : {parrain.mention} a invité {va.mention}.")
    b = messages.Brouillon(salon, messages.ROUGE, None, f"### :prime_cadeau: {va.mention} a été invité par {parrain.mention}\n:prime_argent: {parrain.mention} gagne **0,10 $** !\nEt si {va.mention} travaille et fait des subs : **1 $** !")
    await salon.send(view=b.message(), allowed_mentions=discord.AllowedMentions(users=[parrain], everyone=False, roles=False))

class ChoixParrain(discord.ui.UserSelect):
    def __init__(self):
        super().__init__(placeholder="Tape ou choisis son pseudo", custom_id="prime_parrain", min_values=1, max_values=1)

    async def callback(self, it):
        await repondre(it, self.values[0])

class Personne(discord.ui.Button):
    def __init__(self):
        super().__init__(label="PERSONNE, JE SUIS VENU SEUL", style=discord.ButtonStyle.secondary, custom_id="prime_parrain_personne")

    async def callback(self, it):
        await repondre(it, None)
