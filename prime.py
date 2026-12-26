"""PRIME, le bot de l'agence : il tourne à côté d'Estelle et tient les salons d'argent."""
import asyncio, re
import discord
from discord import app_commands
import liens
import messages
import rangs

# salon -> modèle de messages.py. « les-rangs » est dans rangs.py.
SALONS = {"grille-de-paie": "Grille de paiement (rouge)", "voir-mes-subs": "Découvre tes subs", "preuves-de-paie": "Preuves de paie (rouge)", "inviter-un-ami": "Inviter un ami"}

class Prime(discord.Client):
    def __init__(self, estelle):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)
        self.estelle = estelle

    async def setup_hook(self):
        await self.tree.sync()
        await messages.charger_emojis(self)

    async def on_ready(self):  # au démarrage, PRIME poste ce qui manque
        await self.estelle.wait_until_ready()
        if guild := self.get_guild(rangs.SERVEUR_ID):
            print("PRIME:", await installer(self, guild))

def titre(texte):
    """« ## :emoji: CHAQUE SUB » -> « CHAQUE SUB » : sert à reconnaître un message déjà posté."""
    return re.sub(r"^#+\s*(:\w+:\s*)?", "", texte.split("\n")[0]).strip()

async def trouves(salon, bot_id, marque):
    return [m async for m in salon.history(limit=200) if m.author.id == bot_id and any(marque in str(c.to_dict()) for c in m.components)]

async def poster(salon, modele):
    couleur, banniere, texte = messages.MODELES[modele]
    b = messages.Brouillon(salon, couleur, (banniere, (messages.IMAGES / banniere).read_bytes()), texte)
    await salon.send(view=b.message(), files=b.fichiers(), allowed_mentions=discord.AllowedMentions.none(), silent=True)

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
        marque = titre(messages.MODELES[modele][2]) if modele else rangs.TITRE
        try:
            if not await trouves(salon, prime.user.id, marque):
                if modele:
                    await poster(salon, modele)
                elif (reponse := await rangs.publier(guild)).startswith("❌"):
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
