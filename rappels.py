"""Estelle rappelle en privé l'entretien à ceux qui sont encore « en attente » sur PRIME | RECRUTEMENT : une fois par jour, dès le lendemain de l'arrivée, tant qu'ils y sont.
Rien n'est gardé en mémoire : la date d'arrivée donne le jour, et ses anciens messages privés disent ce qui est déjà parti."""
import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo
import discord
from discord import ui
from discord.ext import tasks
import arrivee
import bureau
import messages
import rangs

BENIN = ZoneInfo("Africa/Porto-Novo")
DEBUT, FIN = 12, 14  # envoi à midi au Bénin ; après une panne, on rattrape jusqu'au premier entretien
HEURES = "🇧🇯 **14h • 19h**\n🇲🇬 **16h • 21h**"
JOURS = [("TON ENTRETIEN T'ATTEND", "Tu as rejoint PRIME, mais tu n'es pas encore passé.", "C'est en vocal, et on t'explique tout."),
         ("IL TE RESTE UNE ÉTAPE", "Tu veux gagner de l'argent avec nous ? Passe ton entretien.", "C'est en vocal, et on te forme."),
         ("C'EST AUJOURD'HUI", "Il n'y a que 2 entretiens par jour, choisis ton heure.", "C'est en vocal, et tu poses tes questions."),
         ("ON T'ATTEND", "Tu n'as jamais fait ça ? Pas grave, viens quand même.", "C'est en vocal, et c'est simple."),
         ("NE RATE PAS TA CHANCE", "Tu veux toujours rejoindre PRIME ? Viens aujourd'hui.", "C'est en vocal, et on t'explique tout.")]
STOP = "je ne t'enverrai plus de rappel"
refuses = set()  # messages privés fermés : on ne réessaie pas à chaque minute

class Arreter(ui.Button):
    def __init__(self):
        super().__init__(label="Ne plus me rappeler", style=discord.ButtonStyle.secondary, custom_id="rappel_stop")

    async def callback(self, it):
        await it.response.edit_message(view=ui.LayoutView(timeout=None).add_item(ui.TextDisplay(f"✅ **C'est noté, {STOP}.**\nTu peux toujours passer ton entretien quand tu veux.\n{HEURES}")))

def message(va, jour, guild):
    titre, phrase, fin = JOURS[(jour - 1) % len(JOURS)]
    prenom = bureau.prenom(va.display_name, va.name)
    b = messages.Brouillon(guild.text_channels[0], messages.OR, None, f"# 🔔 {prenom}, {titre}\n**{phrase}**\n{HEURES}\n**{fin}**\n👉 **Clique ici :** #instagram")
    b.bouton, b.lien = "REJOINDRE LE VOCAL", "#entretien"
    vue = b.message()
    next(c for c in vue.children[0].children if isinstance(c, ui.ActionRow)).add_item(Arreter())
    return vue

async def envoyer(estelle, maintenant=None):
    maintenant = maintenant or datetime.now(BENIN)
    prime = bureau.parleur  # Estelle ne voit pas la liste des membres : PRIME la lui donne
    guild, chez_estelle = prime and prime.get_guild(arrivee.RECRUTEMENT_ID), estelle.get_guild(arrivee.RECRUTEMENT_ID)
    if not DEBUT <= maintenant.hour < FIN or not guild or not chez_estelle or not (role := arrivee.role_attente(guild)):
        return
    insta = prime.get_guild(rangs.SERVEUR_ID)
    equipe = {m.id async for m in insta.fetch_members(limit=None)} if insta else set()
    for va in [m async for m in guild.fetch_members(limit=None)]:
        jour = (maintenant.date() - va.joined_at.astimezone(BENIN).date()).days if va.joined_at else 0
        if va.bot or va.guild_permissions.administrator or va.id in equipe or jour < 1 or (va.id, maintenant.date()) in refuses or role.id not in [r.id for r in va.roles]:
            continue
        try:
            prive = await (estelle.get_user(va.id) or await estelle.fetch_user(va.id)).create_dm()
            siens = [m async for m in prive.history(limit=20, after=va.joined_at, oldest_first=False) if m.author.id == estelle.user.id]
            if any(STOP in bureau.resume(m) or ("rappel_stop" in bureau.resume(m) and m.created_at.astimezone(BENIN).date() == maintenant.date()) for m in siens):
                refuses.add((va.id, maintenant.date()))  # déjà fait, ou il n'en veut plus
                continue
            await prive.send(view=message(va, jour, chez_estelle))
            print(f"Rappel: {va.name}, jour {jour}")
        except discord.HTTPException as ex:
            print("Rappel pas envoyé:", va.name, repr(ex))
        refuses.add((va.id, maintenant.date()))
        await asyncio.sleep(3)  # doucement : Discord n'aime pas les messages privés en rafale

@tasks.loop(minutes=2)
async def boucle(estelle):
    try:
        await envoyer(estelle)
    except Exception as ex:  # on réessaie au tour suivant
        print("Rappels:", repr(ex))
