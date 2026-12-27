"""« VOIR MES SUBS » : chaque VA voit ses abonnés (comptés par PRIME Link) et sa paie. Son lien porte son nom d'utilisateur Discord."""
import asyncio, io, os, re, time
from datetime import datetime, timedelta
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

def depart():
    """Premier jour de la saison 1 : la variable SAISON_DEBUT (AAAA-MM-JJ), sinon le lundi 4 janvier 2027."""
    try:
        return datetime.fromisoformat(os.environ.get("SAISON_DEBUT", "").strip() or "2027-01-04").replace(tzinfo=None)
    except ValueError:
        raise Erreur("SAISON_DEBUT est mal écrit sur Railway. Il faut une date comme 2027-01-04.")

def saison(maintenant=None):
    """-> (début, fin) de la quinzaine en cours, ou None avant la saison 1."""
    maintenant = (maintenant or datetime.now(PARIS)).astimezone(PARIS).replace(tzinfo=None)
    if maintenant < depart():
        return None
    debut = depart() + (maintenant - depart()) // QUINZAINE * QUINZAINE
    return debut.replace(tzinfo=PARIS), (debut + QUINZAINE).replace(tzinfo=PARIS)

async def lire(depuis=None):
    """Les subs de chaque lien PRIME Link depuis ce jour (tous si None). PRIME Link lit sa base : aucun crédit FansAPI."""
    async with verrou:
        if depuis not in memoire or time.monotonic() - memoire[depuis][0] > FRAICHEUR:
            try:
                async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {cle()}", "User-Agent": "PRIME-VIDEO-bot"}, timeout=aiohttp.ClientTimeout(total=20)) as s:
                    async with s.get(f"{liens.URL}/api/v1/subs", params={"from": f"{depuis:%Y-%m-%d}"} if depuis else {}) as r:
                        corps = await r.json(content_type=None) if r.status == 200 else None
                        if not isinstance(corps, dict) or "ranking" not in corps:
                            raise Erreur("Clé PRIME Link refusée. Vérifie PRIME_LINK_KEY sur Railway." if r.status == 401 else f"PRIME Link a répondu une erreur {r.status}.")
            except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as ex:
                raise Erreur(f"PRIME Link ne répond pas ({type(ex).__name__}).")
            memoire[depuis] = time.monotonic(), corps
        return memoire[depuis][1]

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
        corps = await lire(periode and periode[0].date())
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
    quand = f"Du {periode[0]:%d/%m} au {periode[1] - timedelta(days=1):%d/%m}. " if periode else ""
    await it.followup.send(f"-# {quand}Mis à jour {heure(corps) or 'il y a peu'}.", file=discord.File(io.BytesIO(image), "mes_subs.webp"), ephemeral=True)

async def etat(it):
    """/subs (admins) : les subs arrivent-ils, et quels liens sont reliés à qui ?"""
    if not await liens.admin(it):
        return
    await it.response.defer(ephemeral=True, thinking=True)
    memoire.clear()
    try:
        periode = saison()
        corps = await lire(periode and periode[0].date())
    except Erreur as ex:
        return await it.followup.send(f"❌ {ex}", ephemeral=True)
    membres = {m.name.lower() for m in it.guild.members}
    lignes = [f"❌ {corps['error']}" if corps.get("error") else f"✅ Subs lus {heure(corps)}" if heure(corps) else "⏳ PRIME Link n'a pas encore lu les subs.",
              f"📅 Quinzaine : du {periode[0]:%d/%m} au {periode[1] - timedelta(days=1):%d/%m}" if periode else f"📅 La saison 1 démarre le {depart():%d/%m}. D'ici là, je compte tous les subs.",
              f"👥 Total : **{corps['total']}** subs, dont **{corps['today']}** aujourd'hui"]
    for qui, (n, jour) in sorted(par_va(corps).items(), key=lambda x: (-x[1][0], x[0]))[:40]:
        lignes.append(f"{'✅' if qui in membres else '⚠️'} `{qui}` : {n} subs (+{jour})" + ("" if qui in membres else " (aucun membre avec ce nom d'utilisateur)"))
    await it.followup.send("\n".join(lignes)[:1990], ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

class BoutonSubs(discord.ui.Button):
    def __init__(self, emoji=None):
        super().__init__(label="VOIR MES SUBS", style=discord.ButtonStyle.danger, custom_id="prime_subs", emoji=emoji)

    async def callback(self, it):
        await montrer(it)
