"""« Qui t'a invité » sur PRIME | INSTAGRAM : le nouveau choisit son parrain, Estelle note le parrainage, PRIME souhaite la bienvenue."""
import asyncio
import discord
import arrivee
import messages

QUESTION = "qui-t-a-invité"
JOURNAL = "parrainage"
verrou = asyncio.Lock()  # double clic : une seule réponse compte

async def demander(guild, va):
    """Estelle appelle le nouveau dans « qui-t-a-invité ». L'appel s'efface quand il a répondu."""
    if guild and (salon := messages.trouver(guild, QUESTION)):
        await salon.send(f"👆 {va.mention} dis-nous **qui t'a invité** juste au-dessus.", allowed_mentions=discord.AllowedMentions(users=[va], everyone=False, roles=False))

async def deja(guild, va):
    """A-t-il déjà eu sa bienvenue ? Discord sert de mémoire : le bot redémarre souvent."""
    salon = messages.trouver(guild, "bienvenue")
    async for m in salon.history(limit=1000):
        if m.author.bot and f"BIENVENUE <@{va.id}>" in str([c.to_dict() for c in m.components]):
            return True
    return False

async def repondre(it, parrain):
    """parrain : le membre choisi, ou None s'il est venu tout seul."""
    va = it.user
    if parrain and (parrain.bot or parrain.id == va.id):
        return await it.response.send_message("❌ Choisis la personne qui t'a invité, pas toi ni un bot.", ephemeral=True)
    await it.response.defer(ephemeral=True, thinking=True)
    async with verrou:
        try:
            if await deja(it.guild, va):
                return await it.followup.send("✅ C'est déjà noté. Une erreur ? Écris-le dans ton bureau.", ephemeral=True)
            place = await arrivee.souhaiter(va, parrain)  # d'abord la bienvenue : c'est elle qui empêche de répondre deux fois
        except discord.HTTPException as ex:
            await arrivee.alerter(it.guild, f"❌ Bienvenue de {va.mention} pas envoyée ({ex}). PRIME doit pouvoir écrire dans « bienvenue ».")
            return await it.followup.send("❌ Petit souci, réessaie dans 1 minute.", ephemeral=True)
    if parrain:
        try:
            await noter(it.guild, va, parrain)
        except discord.HTTPException as ex:
            await arrivee.alerter(it.guild, f"❌ Parrainage pas noté : {parrain.mention} a invité {va.mention} ({ex}).")
    try:
        async for m in it.channel.history(limit=100):
            if m.author.id == it.guild.me.id and va.id in [u.id for u in m.mentions] and not m.components:
                await m.delete()
    except discord.HTTPException as ex:
        print("Invitation:", repr(ex))
    await it.followup.send(f"✅ Merci ! Ta bienvenue t'attend ici : {place.mention}", ephemeral=True)

async def noter(guild, va, parrain):
    salon = messages.trouver(guild, JOURNAL)
    if not salon:
        return await arrivee.alerter(guild, f"❌ Salon « {JOURNAL} » introuvable : {parrain.mention} a invité {va.mention}.")
    b = messages.Brouillon(salon, messages.ROUGE, None, f"### :prime_cadeau: +0,10 $ POUR {parrain.mention}\n**{va.mention} a rejoint l'équipe grâce à toi !**\nS'il travaille et fait des subs, tu gagnes **1 $**.")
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
