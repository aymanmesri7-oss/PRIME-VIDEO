"""Bouton « CRÉER UN LIEN » (admins) : copie au hasard une des pages modèles de PRIME Link au nom du VA."""
import asyncio, os, random, re
from urllib.parse import quote
import aiohttp
import discord

URL = os.environ.get("PRIME_LINK_URL", "https://app.heyyybio.com").rstrip("/")
MODELES = ("stella1", "eaTT3k", "UD4pqb", "v51xXm", "jByUDy")  # pages 1 à 5, en test : chacune a la même chance
SALON = "créer-un-lien"
PREFIXE = "stella"
SUIVI = re.compile(r"https://onlyfans\.com/[^/?#\s]+/c\d+", re.I)
verrou = asyncio.Lock()  # un lien à la fois : deux clics en même temps ne prennent pas le même numéro

class Erreur(Exception):
    """Message à montrer tel quel."""

def alias_suivant(liens):
    # ponytail: plus grand numéro + 1 ; si le dernier lien est supprimé, son numéro resservira
    nums = [int(m[1]) for l in liens if (m := re.fullmatch(re.escape(PREFIXE) + r"([0-9]+)", l["alias"]))]
    return f"{PREFIXE}{max([1, *nums]) + 1}"

async def api(session, methode, corps=None, suite=""):
    async with session.request(methode, f"{URL}/api/v1/links{suite}", json=corps) as r:
        try:
            data = await r.json(content_type=None)
        except ValueError:
            data = None
        return r.status, data if isinstance(data, dict) else {}

def propre(nom):
    """Pour comparer deux noms : « @Lucas_229 » et « lucas_229 » sont le même VA."""
    return (nom or "").strip().removeprefix("@").strip().lower()

async def appeler(methode, corps=None, suite=""):
    cle = os.environ.get("PRIME_LINK_KEY", "").strip()
    try:
        async with aiohttp.ClientSession(headers={"Authorization": f"Bearer {cle}", "User-Agent": "PRIME-VIDEO-bot"}, timeout=aiohttp.ClientTimeout(total=120)) as s:
            return await api(s, methode, corps, suite)
    except (aiohttp.ClientError, asyncio.TimeoutError) as ex:
        print("PRIME Link:", repr(ex))
        raise Erreur("PRIME Link ne répond pas. Réessaie dans une minute.")

async def chercher(nom):
    """-> les pages qui portent exactement ce nom. Jamais une page modèle."""
    if not propre(nom):
        raise Erreur("Écris le nom du VA.")
    statut, data = await appeler("GET")
    if statut != 200 or "links" not in data:
        raise Erreur(f"PRIME Link a répondu une erreur {statut}.")
    pages = [l for l in data["links"] if propre(l["name"]) == propre(nom)]
    if not pages:
        raise Erreur(f"Aucun lien au nom de **{discord.utils.escape_markdown(nom.strip())}**. Écris-le comme à la création.")
    if any(l["alias"] in MODELES for l in pages):
        raise Erreur("C'est une de tes 5 pages modèles. Je n'y touche pas.")
    return pages

async def supprimer(page):
    """Le lien de suivi OnlyFans puis la page, faits par PRIME Link. S'il échoue, rien n'est supprimé."""
    import subs
    async with verrou:
        statut, data = await appeler("DELETE", suite=f"/{quote(page['alias'], safe='')}?tracking=1")
    subs.memoire.clear()
    if statut == 200:
        return "✅ Page supprimée" + (", et son lien de suivi OnlyFans aussi." if data.get("tracking_deleted") else ". Elle n'avait pas de lien de suivi à elle.")
    if statut == 204:  # PRIME Link pas encore à jour
        return "⚠️ Page supprimée, mais pas son lien de suivi : enlève-le sur OnlyFans."
    raise Erreur("Cette page est déjà supprimée." if statut == 404 else data.get("error") or f"PRIME Link a répondu une erreur {statut}.")

async def creer_lien(saisie):
    """-> (lien, nouveau)"""
    pseudo = saisie.strip()
    if not propre(pseudo):
        raise Erreur("Colle le pseudo du VA.")
    cle = os.environ.get("PRIME_LINK_KEY", "").strip()
    if not cle:
        raise Erreur("Il manque la variable PRIME_LINK_KEY sur Railway.")
    entetes = {"Authorization": f"Bearer {cle}", "User-Agent": "PRIME-VIDEO-bot"}
    try:
        async with verrou, aiohttp.ClientSession(headers=entetes, timeout=aiohttp.ClientTimeout(total=90)) as s:  # PRIME Link attend OnlyFans avant de répondre
            statut, data = await api(s, "GET")
            if statut == 401:
                raise Erreur("Clé PRIME Link refusée. Vérifie PRIME_LINK_KEY sur Railway.")
            if statut != 200 or "links" not in data:
                raise Erreur(f"PRIME Link a répondu une erreur {statut}.")
            for lien in data["links"]:
                if propre(lien["name"]) == propre(pseudo):
                    return lien, False
            statut, lien = await api(s, "POST", {"from": random.choice(MODELES), "alias": alias_suivant(data["links"]), "name": pseudo})
            if statut != 201:
                raise Erreur(lien.get("error") or f"PRIME Link a répondu une erreur {statut}.")
            import subs
            subs.memoire.clear()  # le VA peut voir ses subs tout de suite
            return lien, True
    except (aiohttp.ClientError, asyncio.TimeoutError) as ex:
        print("PRIME Link:", repr(ex))
        raise Erreur("PRIME Link ne répond pas. Réessaie dans une minute.")

async def reponse(saisie):
    try:
        lien, nouveau = await creer_lien(saisie)
    except Erreur as ex:
        return f"❌ {ex}"
    nom = discord.utils.escape_markdown(lien["name"] or lien["alias"])
    texte = f"# {nom}\n```{lien['url']}```" + ("" if nouveau else "\n⚠️ Il avait déjà ce lien.")
    if nouveau and (lien.get("warning") or not SUIVI.fullmatch(lien.get("destination") or "")):
        texte += f"\n⚠️ **La page est créée, mais sans lien de suivi OnlyFans.** Ne la recrée pas.\n{lien.get('warning') or 'Adresse reçue : ' + str(lien.get('destination'))}"
    return texte

async def admin(it):
    if it.permissions.administrator:
        return True
    await it.response.send_message("⛔ Réservé aux admins.", ephemeral=True)
    return False

def qui(guild, saisie):
    """Le membre Discord derrière ce qu'a tapé l'admin : mention, nom d'utilisateur, ou nom affiché s'il est seul à le porter."""
    import bureau
    guild = (bureau.parleur and bureau.parleur.get_guild(guild.id)) or guild  # PRIME voit tous les membres, pas Estelle
    cherche = saisie.strip().strip("<@!>").strip().lower()
    membres = [m for m in guild.members if not m.bot]
    if exact := [m for m in membres if cherche in (m.name.lower(), str(m.id))]:
        return exact[0]
    affiches = [m for m in membres if m.display_name.lower().strip() == cherche]
    return affiches[0] if len(affiches) == 1 else None

class Formulaire(discord.ui.Modal, title="Créer un lien"):
    pseudo = discord.ui.TextInput(label="Colle le pseudo du VA", max_length=33)

    async def on_submit(self, it: discord.Interaction):
        if await admin(it):
            await it.response.defer(ephemeral=True, thinking=True)
            va = qui(it.guild, self.pseudo.value)
            texte = await reponse(self.pseudo.value)
            if not texte.startswith("❌"):  # c'est le nom d'utilisateur Discord qui relie les subs au VA
                if va and va.name.lower() == propre(self.pseudo.value):
                    texte += f"\n✅ Relié à {va.mention}"
                elif va:
                    texte += f"\n⚠️ Son nom d'utilisateur Discord est `{va.name}` : avec ce nom de lien, {va.mention} ne pourra pas voir ses subs."
                else:
                    texte += "\n⚠️ Personne avec ce nom ici : il ne pourra pas voir ses subs. Mets son nom d'utilisateur Discord."
            await it.followup.send(texte, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())

class BoutonLien(discord.ui.Button):
    def __init__(self, emoji=None):
        super().__init__(label="CRÉER UN LIEN", style=discord.ButtonStyle.danger, custom_id="prime_lien", emoji=emoji)

    async def callback(self, it: discord.Interaction):
        if await admin(it):
            await it.response.send_modal(Formulaire())

class Confirmer(discord.ui.View):
    def __init__(self, pages):
        super().__init__(timeout=120)
        self.pages = pages

    @discord.ui.button(label="OUI, SUPPRIMER", style=discord.ButtonStyle.danger)
    async def oui(self, it: discord.Interaction, _bouton):
        if self.is_finished() or not await admin(it):
            return
        self.stop()  # un deuxième clic ne relance rien
        await it.response.edit_message(content="⏳ Je supprime…", view=None)
        faits = []
        for page in self.pages:
            try:
                faits.append(await supprimer(page) + f"\n-# {page['url']}")
            except Erreur as ex:
                faits.append(f"❌ {ex}\n-# {page['url']}")
        await it.edit_original_response(content="\n".join(faits)[:1990])

    @discord.ui.button(label="ANNULER", style=discord.ButtonStyle.secondary)
    async def non(self, it: discord.Interaction, _bouton):
        self.stop()
        await it.response.edit_message(content="Rien n'est supprimé.", view=None)

class FormulaireSupprimer(discord.ui.Modal, title="Supprimer un lien"):
    nom = discord.ui.TextInput(label="Le nom du VA, comme à la création", max_length=100)

    async def on_submit(self, it: discord.Interaction):
        if not await admin(it):
            return
        await it.response.defer(ephemeral=True, thinking=True)
        import subs
        try:
            pages = await chercher(self.nom.value)
            n = subs.par_va(await subs.lire()).get(propre(self.nom.value), (0, 0))[0]
        except (Erreur, subs.Erreur) as ex:
            return await it.followup.send(f"❌ {ex}", ephemeral=True)
        nom = discord.utils.escape_markdown(pages[0]["name"])
        await it.followup.send(f"# Supprimer {nom} ?\n" + "\n".join(p["url"] for p in pages) + f"\n**{n} subs** seront effacés avec : paie-le avant.\n-# C'est définitif : sa page et son lien de suivi OnlyFans.", view=Confirmer(pages), ephemeral=True, suppress_embeds=True, allowed_mentions=discord.AllowedMentions.none())

class BoutonSupprimer(discord.ui.Button):
    def __init__(self):
        super().__init__(label="SUPPRIMER UN LIEN", style=discord.ButtonStyle.secondary, custom_id="prime_lien_supprimer")

    async def callback(self, it: discord.Interaction):
        if await admin(it):
            await it.response.send_modal(FormulaireSupprimer())
