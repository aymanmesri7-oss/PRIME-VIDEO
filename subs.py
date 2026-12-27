"""« VOIR MES SUBS » : chaque VA voit ses abonnés (comptés par PRIME Link) et sa paie. Son lien porte son nom d'utilisateur Discord."""
import asyncio, io, os, re, time
from datetime import datetime, timedelta, timezone
from typing import NamedTuple
from zoneinfo import ZoneInfo
import aiohttp
import discord
import bureau
import carte_subs
import liens
import rangs

PARIS = ZoneInfo("Europe/Paris")
QUINZAINE = timedelta(days=14)
FRAICHEUR = 60  # secondes : 30 VA qui cliquent en même temps ne font qu'une lecture
PALIERS = [(1500, 100), (1000, 90), (800, 80), (700, 70), (500, 60), (0, 50)]  # (à partir de, centimes par sub), comme la grille de paie
memoire, verrou = {}, asyncio.Lock()

class Erreur(Exception):
    """Message à montrer à un admin."""

def cle():
    return os.environ.get("PRIME_LINK_KEY", "").strip()

def prix(n):
    return next(c for seuil, c in PALIERS if n >= seuil)

def dollars(centimes):
    return carte_subs.nombre(centimes // 100) + (f",{centimes % 100:02}" if centimes % 100 else "") + " $"

class Saison(NamedTuple):
    numero: int
    debut: datetime
    fin: datetime

courante = ...  # la Saison du panneau (saisons.py), None s'il n'y en a pas encore, ... tant que PRIME ne l'a pas relue

def saison(maintenant=None):
    """-> la saison en cours, ou la dernière finie tant qu'une autre n'a pas commencé ; None avant la première."""
    if courante is ...:
        raise Erreur("Le bot démarre. Réessaie dans une minute.")
    return courante if courante and courante.debut <= (maintenant or datetime.now(PARIS)) else None

async def lire(depuis=None, jusqua=None):
    """Les subs de chaque lien PRIME Link entre ces deux moments (tous si None). PRIME Link lit sa base : aucun crédit FansAPI."""
    cherche = {k: d.astimezone(timezone.utc).isoformat(timespec="seconds") for k, d in (("from", depuis), ("to", jusqua)) if d}
    async with verrou:
        if (nom := str(cherche)) not in memoire or time.monotonic() - memoire[nom][0] > FRAICHEUR:
            for vieux in [k for k, (lu, _) in memoire.items() if time.monotonic() - lu > FRAICHEUR]:
                del memoire[vieux]
            try:
                async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {cle()}", "User-Agent": "PRIME-VIDEO-bot"}, timeout=aiohttp.ClientTimeout(total=20)) as s:
                    async with s.get(f"{liens.URL}/api/v1/subs", params=cherche) as r:
                        corps = await r.json(content_type=None) if r.status == 200 else None
                        if not isinstance(corps, dict) or "ranking" not in corps:
                            raise Erreur("Clé PRIME Link refusée. Vérifie PRIME_LINK_KEY sur Railway." if r.status == 401 else f"PRIME Link a répondu une erreur {r.status}.")
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as ex:
                raise Erreur(f"PRIME Link ne répond pas ({type(ex).__name__}).")
            memoire[nom] = time.monotonic(), corps
        return memoire[nom][1]

def par_va(corps):
    """-> {nom d'utilisateur: (subs, dont aujourd'hui)}, tous ses liens ensemble."""
    equipe = {}
    for l in corps["ranking"]:
        n, jour = equipe.get(qui := liens.propre(l["name"]), (0, 0))
        equipe[qui] = n + l["subs"], jour + l["today"]
    return equipe

def heure(corps):
    """« il y a 12 minutes », écrit par Discord : le moment où PRIME Link a lu OnlyFans."""
    lu = corps.get("updated_at")
    return f"<t:{int(datetime.fromisoformat(lu.replace('Z', '+00:00')).timestamp())}:R>" if lu else None

def rang(guild, n):
    """-> le plus haut rang atteint avec n subs. Le nombre demandé est lu dans le nom du rôle (« OR III | 600 subs »)."""
    for badge, role_id in rangs.RANGS:  # du plus haut au plus bas
        role = guild.get_role(role_id)
        demande = role and re.search(r"(\d+) subs", role.name)
        if demande and n >= int(demande[1]):
            return badge

async def montrer(it):
    await it.response.defer(ephemeral=True, thinking=True)
    try:
        periode = saison()
        corps = await lire(*(periode[1:] if periode else ()))
        siens = par_va(corps).get(it.user.name.lower())
        if siens:
            try:
                photo = await it.user.display_avatar.replace(size=256, static_format="png", format="png").read()
            except discord.HTTPException:  # photo introuvable : sa première lettre à la place
                photo = None
            image = await asyncio.to_thread(carte_subs.dessiner, bureau.prenom(it.user.display_name, it.user.name).title(), photo, rang(it.guild, siens[0]), *siens, PALIERS, dollars)
    except Exception as ex:  # le VA n'a pas à voir le détail, l'admin a /subs
        print("Subs:", repr(ex))
        return await it.followup.send("❌ Petit souci, réessaie dans quelques minutes.", ephemeral=True)
    if not siens:
        return await it.followup.send("⏳ Ton lien n'est pas encore relié. Écris-le dans ton bureau, on s'en occupe.", ephemeral=True)
    quand = f"Saison {periode.numero}, du {periode.debut:%d/%m} au {periode.fin:%d/%m}. " if periode else ""
    await it.followup.send(f"-# {quand}Mis à jour {heure(corps) or 'il y a peu'}.", file=discord.File(io.BytesIO(image), "mes_subs.webp"), ephemeral=True)

async def etat(it):
    """/subs (admins) : les subs arrivent-ils, et quels liens sont reliés à qui ?"""
    if not await liens.admin(it):
        return
    await it.response.defer(ephemeral=True, thinking=True)
    memoire.clear()
    try:
        periode = saison()
        corps = await lire(*(periode[1:] if periode else ()))
    except Erreur as ex:
        return await it.followup.send(f"❌ {ex}", ephemeral=True)
    membres = {m.name.lower() for m in it.guild.members}
    lignes = [f"❌ {corps['error']}" if corps.get("error") else f"✅ Subs lus {heure(corps)}" if heure(corps) else "⏳ PRIME Link n'a pas encore lu les subs.",
              f"📅 Saison {periode.numero} : du {periode.debut:%d/%m %H:%M} au {periode.fin:%d/%m %H:%M}" if periode else "📅 Aucune saison n'a commencé : je compte tous les subs.",
              f"👥 Total : **{corps['total']}** subs, dont **{corps['today']}** aujourd'hui"]
    for qui, (n, jour) in sorted(par_va(corps).items(), key=lambda x: (-x[1][0], x[0]))[:40]:
        lignes.append(f"{'✅' if qui in membres else '⚠️'} `{qui}` : {n} subs (+{jour})" + ("" if qui in membres else " (aucun membre avec ce nom d'utilisateur)"))
    await it.followup.send("\n".join(lignes)[:1990], ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

class BoutonSubs(discord.ui.Button):
    def __init__(self, emoji=None):
        super().__init__(label="VOIR MES SUBS", style=discord.ButtonStyle.danger, custom_id="prime_subs", emoji=emoji)

    async def callback(self, it):
        await montrer(it)
