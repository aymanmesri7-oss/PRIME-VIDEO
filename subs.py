"""« VOIR MES SUBS » : chaque VA voit ses abonnés (lus dans Infloww) et sa paie. Son lien de suivi OnlyFans porte son nom d'utilisateur Discord."""
import asyncio, io, os, re, time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import aiohttp
import discord
import bureau
import carte_subs
import liens
import rangs

URL = os.environ.get("INFLOWW_URL", "https://openapi.infloww.com/v1").rstrip("/")
PARIS = ZoneInfo("Europe/Paris")
DEPUIS = datetime(2026, 6, 1, tzinfo=timezone.utc)  # liens de suivi créés avant : ignorés
QUINZAINE = timedelta(days=14)
FRAICHEUR = 600  # secondes : 30 VA qui cliquent en même temps ne relancent pas 30 lectures
PALIERS = [(1500, 100), (1000, 90), (800, 80), (700, 70), (500, 60), (0, 50)]  # (à partir de, centimes par sub), comme la grille de paie
memoire, verrou = {}, asyncio.Lock()

class Erreur(Exception):
    """Message à montrer à un admin."""

def cle():
    return (os.environ.get("INFLOWW_KEY") or os.environ.get("INFLOWW_TOKEN") or "").strip().lstrip("=").strip()

def oid():
    """L'Agency OID : la variable, sinon les 16 chiffres au début de la clé (st_ifw_<oid>...)."""
    trouve = re.match(r"st_ifw_(\d{16})", cle())
    return os.environ.get("INFLOWW_OID", "").strip() or (trouve[1] if trouve else "")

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

def date(brut):
    """Infloww écrit ses dates en millisecondes ou en texte, selon les cas."""
    brut = str(brut)
    if brut.isdigit():
        return datetime.fromtimestamp(int(brut) / 1000, timezone.utc)
    d = datetime.fromisoformat(brut.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)

async def lire(session, chemin, **params):
    """Toutes les pages d'une liste."""
    trouve, cursor = [], None
    while True:
        async with session.get(f"{URL}/{chemin}", params={**params, "limit": 100, **({"cursor": cursor} if cursor else {})}) as r:
            if r.status == 401:
                raise Erreur("Clé Infloww refusée. Vérifie INFLOWW_TOKEN sur Railway, et ajoute INFLOWW_OID (ton « Agency OID »).")
            if r.status == 403:
                raise Erreur("Infloww bloque le bot : mets la clé en « Unrestricted » et coche les deux cases « Tracking links ».")
            if r.status == 429:
                await asyncio.sleep(2)
                continue
            try:
                corps = await r.json(content_type=None)
            except ValueError:
                corps = {}
            if r.status != 200:
                raise Erreur(f"Infloww a répondu une erreur {r.status} : {(corps or {}).get('errorMessage')}")
        trouve += (corps.get("data") or {}).get("list") or []
        suivant = corps.get("cursor")
        if not corps.get("hasMore") or not suivant or suivant == cursor:
            return trouve
        cursor = suivant

def ouvrir():
    if not cle() or not oid():
        raise Erreur("Il manque INFLOWW_TOKEN ou INFLOWW_OID sur Railway.")
    return aiohttp.ClientSession(headers={"Authorization": cle(), "x-oid": oid()}, timeout=aiohttp.ClientTimeout(total=60))

async def garder(nom, lecture):
    """Réponse de moins de 10 minutes : on ne redemande pas à Infloww."""
    async with verrou:
        if nom not in memoire or time.monotonic() - memoire[nom][0] > FRAICHEUR:
            try:
                memoire[nom] = time.monotonic(), await lecture()
            except (aiohttp.ClientError, asyncio.TimeoutError) as ex:
                raise Erreur(f"Infloww ne répond pas ({type(ex).__name__}).")
        return memoire[nom][1]

async def liens_suivi():
    """-> (modèles connectés, liens de suivi)"""
    async def lecture():
        async with ouvrir() as s:
            modeles, trouves, fin = await lire(s, "creators"), {}, datetime.now(timezone.utc)
            for modele in modeles:
                debut = DEPUIS
                while debut < fin:  # 31 jours au plus par demande
                    borne = min(debut + timedelta(days=30), fin)
                    for l in await lire(s, "links", creatorId=modele["id"], linkType="TRACKING", startTime=int(debut.timestamp() * 1000), endTime=int(borne.timestamp() * 1000)):
                        c, pseudo = str(l.get("code") or "").lower().lstrip("c"), modele.get("userName")
                        trouves[str(l["id"])] = {**l, "creatorId": modele["id"], "adresse": f"https://onlyfans.com/{pseudo}/c{c}" if c and pseudo else None}
                    debut = borne
            return modeles, list(trouves.values())
    return await garder("liens", lecture)

def nom(lien):
    return (lien.get("name") or "").strip().removeprefix("@").lower()

async def relies(suivi):
    """-> {id du lien de suivi: nom d'utilisateur du VA}, d'après PRIME Link, sinon d'après le nom du lien de suivi."""
    lien_prime = {}
    if os.environ.get("PRIME_LINK_KEY", "").strip():
        try:
            lien_prime = {liens.code(l.get("destination")): (l.get("name") or "").strip().removeprefix("@").lower() for l in await garder("prime", liens.tous)}
        except liens.Erreur as ex:
            raise Erreur(str(ex))
    return {str(l["id"]): (l["adresse"] and lien_prime.get(liens.code(l["adresse"]))) or nom(l) for l in suivi}

async def compter(pseudo, periode):
    """-> dates des subs du VA sur la période (tous si None), ou None s'il n'a pas de lien."""
    suivi = (await liens_suivi())[1]
    a_qui = await relies(suivi)
    siens = [l for l in suivi if a_qui[str(l["id"])] == pseudo.lower()]
    if not siens:
        return None
    async def lecture():
        async with ouvrir() as s:
            return [f for l in siens for f in await lire(s, "linkfans", creatorId=l["creatorId"], linkType="TRACKING", linkId=l["id"])]
    fans = await garder(f"fans {pseudo.lower()}", lecture)
    # un fan parti puis revenu peut apparaître deux fois : il compte une fois
    dates = {f["fanId"]: date(f["subscribedTime"]) for f in fans if not periode or periode[0] <= date(f["subscribedTime"]) < periode[1]}
    return list(dates.values())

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
        dates = await compter(it.user.name, periode)
        if dates is not None:
            n, jour = len(dates), datetime.now(PARIS).date()
            try:
                photo = await it.user.display_avatar.replace(size=256, static_format="png", format="png").read()
            except discord.HTTPException:  # photo introuvable : sa première lettre à la place
                photo = None
            image = await asyncio.to_thread(carte_subs.dessiner, bureau.prenom(it.user.display_name, it.user.name).title(), photo, rang(it.guild, n), n,
                                            sum(d.astimezone(PARIS).date() == jour for d in dates), PALIERS, dollars)
    except Exception as ex:  # le VA n'a pas à voir le détail, l'admin a /infloww
        print("Infloww:", repr(ex))
        return await it.followup.send("❌ Petit souci, réessaie dans quelques minutes.", ephemeral=True)
    if dates is None:
        return await it.followup.send("⏳ Ton lien n'est pas encore relié. Écris-le dans ton bureau, on s'en occupe.", ephemeral=True)
    quand = f"Du {periode[0]:%d/%m} au {periode[1] - timedelta(days=1):%d/%m}. " if periode else ""
    await it.followup.send(f"-# {quand}Un nouveau sub peut mettre quelques heures à s'afficher.", file=discord.File(io.BytesIO(image), "mes_subs.webp"), ephemeral=True)

async def etat(it):
    """/infloww (admins) : la connexion marche-t-elle, et quels liens sont reliés à qui ?"""
    if not await liens.admin(it):
        return
    await it.response.defer(ephemeral=True, thinking=True)
    memoire.clear()
    try:
        modeles, suivi = await liens_suivi()
        periode, a_qui = saison(), await relies(suivi)
    except Erreur as ex:
        return await it.followup.send(f"❌ {ex}", ephemeral=True)
    if not modeles:
        return await it.followup.send("✅ La clé marche.\n❌ Mais aucun compte OnlyFans n'est connecté à Infloww.", ephemeral=True)
    membres = {m.name.lower() for m in it.guild.members}
    lignes = [f"✅ La clé marche. Compte connecté : **{', '.join(m.get('userName') or m.get('name') or '?' for m in modeles)}**",
              f"📅 Quinzaine : du {periode[0]:%d/%m} au {periode[1] - timedelta(days=1):%d/%m}" if periode else f"📅 La saison 1 démarre le {depart():%d/%m}. D'ici là, je compte tous les subs."]
    stock = [l for l in suivi if liens.STOCK.fullmatch(a_qui[str(l["id"])])]
    lignes.append(f"🔗 Liens de suivi libres pour les prochains VA : **{len(stock)}**")
    for l in sorted((l for l in suivi if l not in stock), key=lambda l: -(l.get("subCount") or 0))[:40]:
        qui = a_qui[str(l["id"])]
        lignes.append(f"{'✅' if qui in membres else '⚠️'} `{qui}` : {l.get('subCount') or 0} subs" + ("" if qui in membres else " (aucun membre avec ce nom d'utilisateur)"))
    if not suivi:
        lignes.append("❌ Aucun lien de suivi trouvé.")
    await it.followup.send("\n".join(lignes)[:1990], ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

class BoutonSubs(discord.ui.Button):
    def __init__(self, emoji=None):
        super().__init__(label="VOIR MES SUBS", style=discord.ButtonStyle.danger, custom_id="prime_subs", emoji=emoji)

    async def callback(self, it):
        await montrer(it)
