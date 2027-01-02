"""Corrige les messages déjà postés sur PRIME | RECRUTEMENT quand les heures d'entretien changent. Ne notifie personne, rejouable sans risque."""
import re

import discord

import arrivee
import messages
import prime

CHANGEMENTS = [(r"10h • 15h • 20h", "14h • 19h"), (r"12h • 17h • 22h", "16h • 21h"), (r"y'en a 3 par jour", "y'en a 2 par jour"), (r"il y en a 3\b", "il y en a 2"), (r"\b3 (ENTRETIENS|entretiens|fois) (PAR JOUR|par jour)", r"2 \1 \2")]
VIDEOS = {"bienvenue.mp4", "bienvenue_14h.mp4", "bienvenue_v3.mp4", "bienvenue_v4.mp4", "recrutement.mp4"}  # anciennes vidéos
RESTE = re.compile(r"\b(10|15|20) ?h\b.*\b(15|20) ?h\b", re.S)  # une heure d'avant, écrite autrement

def video(nom, texte):
    """La vidéo d'aujourd'hui : motivation dans le salon PRIME, recrutement partout ailleurs."""
    return nom if nom not in VIDEOS else "motivation.mp4" if prime.PRESENTATION[1] in texte else "recrutement_v2.mp4"

def neuf(texte):
    for avant, apres in CHANGEMENTS:
        texte = re.sub(avant, apres, texte)
    return texte

async def corriger(bot, m):
    """-> True si le message a été changé"""
    if len(m.components) != 1:
        return False
    cadre = m.components[0].to_dict()
    blocs = cadre.get("components", [])
    medias = [i for c in blocs if c["type"] == 12 for i in c["items"]]
    if not any(neuf(c.get("content", "")) != c.get("content", "") for c in blocs) and not any(prime.nom_fichier(i) in VIDEOS for i in medias):
        return False
    if {c["type"] for c in blocs} - {1, 10, 12, 14} or any(len(c["components"]) != 1 or "url" not in c["components"][0] for c in blocs if c["type"] == 1):
        print("Horaires: à refaire à la main", m.jump_url)
        return False
    fichiers = {}
    for i in medias:
        nom = prime.nom_fichier(i)
        local = messages.IMAGES / video(nom, str(blocs))
        fichiers[nom] = local.read_bytes() if local.exists() else await bot.http.get_from_cdn(i["media"]["url"])
    b = prime.copie(m.channel, m, fichiers)
    b.texte = neuf(b.texte)
    if b.image and "ENTRETIENS PAR JOUR" in b.texte:  # son ancienne bannière disait « 3 fois par jour »
        print("Horaires: bannière remplacée", b.image[0])
        b.image = ("annonce_or.png", (messages.IMAGES / "annonce_or.png").read_bytes())
    if b.video:
        b.video = (video(b.video[0], str(blocs)), b.video[1])
    await m.edit(view=b.message(), attachments=b.fichiers(), allowed_mentions=discord.AllowedMentions.none())
    return True

async def tout_corriger(bot):
    guild = bot.get_guild(arrivee.RECRUTEMENT_ID)
    for salon in guild.text_channels if guild else []:
        try:
            async for m in salon.history(limit=200):
                if m.author.id == bot.user.id:
                    if await corriger(bot, m):
                        print("Horaires: corrigé", salon.name, m.jump_url)
                elif RESTE.search(m.content or ""):
                    print("Horaires: écrit par", m.author.name, "dans", salon.name, m.jump_url)
        except discord.HTTPException as ex:
            print("Horaires:", salon.name, repr(ex))

async def sans_video(prime_bot):
    """Les bienvenues déjà postées sur PRIME | INSTAGRAM perdent leur vidéo noire et la ligne qui en parle."""
    guild = prime_bot.get_guild(arrivee.rangs.SERVEUR_ID)
    salon = guild and messages.trouver(guild, "bienvenue")
    if not salon:
        return
    async for m in salon.history(limit=200):
        if m.author.id != prime_bot.user.id or len(m.components) != 1 or "Regarde cette vidéo.**" not in str(cadre := m.components[0].to_dict()):
            continue
        try:
            medias = [i for c in cadre["components"] if c["type"] == 12 for i in c["items"]]
            b = prime.copie(salon, m, {prime.nom_fichier(i): await prime_bot.http.get_from_cdn(i["media"]["url"]) for i in medias})
            b.video = None
            b.texte = re.sub(r"(?m)^.*Regarde cette vidéo\.\*\*\n?", "", b.texte).replace("Ensuite, descends", "Descends")
            await m.edit(view=b.message(), attachments=b.fichiers(), allowed_mentions=discord.AllowedMentions.none())
            print("Bienvenue sans vidéo:", m.jump_url)
        except discord.HTTPException as ex:
            print("Bienvenue sans vidéo:", m.jump_url, repr(ex))
