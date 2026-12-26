"""Bouton « CRÉER UN LIEN » (admins) : copie la page modèle de PRIME Link au nom du VA."""
import asyncio, os, re
import aiohttp
import discord

URL = os.environ.get("PRIME_LINK_URL", "https://app.heyyybio.com").rstrip("/")
MODELE = os.environ.get("MODELE", "stella1")  # alias de la page à dupliquer (lien « arza57 »)
DESTINATION = os.environ.get("DESTINATION", "https://onlyfans.com/stellaaprivate/c1")
SALON = "créer-un-lien"
PREFIXE = MODELE.rstrip("0123456789")
STOCK = re.compile(r"va[ _-]?\d+", re.I)  # liens de suivi préparés dans Infloww : va1, va2, va3...
verrou = asyncio.Lock()  # un lien à la fois : deux clics en même temps ne prennent pas le même numéro

class Erreur(Exception):
    """Message à montrer tel quel."""

def alias_suivant(liens):
    # ponytail: plus grand numéro + 1 ; si le dernier lien est supprimé, son numéro resservira
    nums = [int(m[1]) for l in liens if (m := re.fullmatch(re.escape(PREFIXE) + r"([0-9]+)", l["alias"]))]
    return f"{PREFIXE}{max([1, *nums]) + 1}"

async def api(session, methode, corps=None):
    async with session.request(methode, f"{URL}/api/v1/links", json=corps) as r:
        try:
            data = await r.json(content_type=None)
        except ValueError:
            data = None
        return r.status, data if isinstance(data, dict) else {}

def code(adresse):
    """« https://onlyfans.com/stellaaprivate/c12 » -> « stellaaprivate/c12 » : le lien de suivi OnlyFans derrière un lien PRIME Link."""
    m = re.search(r"onlyfans\.com/([^/?#\s]+)/(c\d+)", adresse or "", re.I)
    return f"{m[1]}/{m[2]}".lower() if m else None

async def destination(deja, colle=""):
    """Le lien OnlyFans collé par l'admin, sinon le premier lien de suivi du stock que personne n'utilise : chaque VA a le sien, donc ses subs sont comptés."""
    import subs
    if colle.strip():
        if not (c := code(colle)):
            raise Erreur("Ce lien OnlyFans n'est pas bon. Il doit ressembler à `https://onlyfans.com/stellaaprivate/c3`.")
        if prises := [l for l in deja if code(l.get("destination")) == c]:
            raise Erreur(f"Ce lien OnlyFans est déjà celui de **{discord.utils.escape_markdown(prises[0]['name'] or prises[0]['alias'])}**. Il en faut un par VA, sinon leurs subs se mélangent.")
        return f"https://onlyfans.com/{c}"
    if not subs.cle():
        return DESTINATION
    try:
        suivis = (await subs.liens_suivi())[1]
    except subs.Erreur as ex:
        raise Erreur(str(ex))
    pris = {code(l.get("destination")) for l in deja}
    libres = [l for l in suivis if STOCK.fullmatch((l.get("name") or "").strip()) and l["adresse"] and code(l["adresse"]) not in pris]
    if not libres:
        raise Erreur("Il manque son lien OnlyFans. Dans Infloww : **Growth**, **Tracking Links**, **Create link**, copie le lien, puis recommence et colle-le dans la 2e case.")
    return min(libres, key=lambda l: int(re.search(r"\d+", l["name"])[0]))["adresse"]

async def tous():
    """Tous les liens PRIME Link."""
    entetes = {"Authorization": f"Bearer {os.environ.get('PRIME_LINK_KEY', '').strip()}", "User-Agent": "PRIME-VIDEO-bot"}
    async with aiohttp.ClientSession(headers=entetes, timeout=aiohttp.ClientTimeout(total=20)) as s:
        statut, data = await api(s, "GET")
    if statut != 200 or "links" not in data:
        raise Erreur(f"PRIME Link a répondu une erreur {statut}.")
    return data["links"]

async def creer_lien(saisie, colle=""):
    """-> (lien, nouveau)"""
    pseudo = saisie.strip().removeprefix("@").strip()
    if not pseudo:
        raise Erreur("Colle le pseudo du VA.")
    cle = os.environ.get("PRIME_LINK_KEY", "").strip()
    if not cle:
        raise Erreur("Il manque la variable PRIME_LINK_KEY sur Railway.")
    entetes = {"Authorization": f"Bearer {cle}", "User-Agent": "PRIME-VIDEO-bot"}
    try:
        async with verrou, aiohttp.ClientSession(headers=entetes, timeout=aiohttp.ClientTimeout(total=20)) as s:
            statut, data = await api(s, "GET")
            if statut == 401:
                raise Erreur("Clé PRIME Link refusée. Vérifie PRIME_LINK_KEY sur Railway.")
            if statut != 200 or "links" not in data:
                raise Erreur(f"PRIME Link a répondu une erreur {statut}.")
            for lien in data["links"]:
                if (lien["name"] or "").lower() == pseudo.lower():
                    return lien, False
            statut, lien = await api(s, "POST", {"from": MODELE, "alias": alias_suivant(data["links"]), "name": pseudo, "destination": await destination(data["links"], colle)})
            if statut != 201:
                raise Erreur(lien.get("error") or f"PRIME Link a répondu une erreur {statut}.")
            import subs
            subs.memoire.pop("prime", None)  # le VA peut voir ses subs tout de suite
            return lien, True
    except (aiohttp.ClientError, asyncio.TimeoutError) as ex:
        print("PRIME Link:", repr(ex))
        raise Erreur("PRIME Link ne répond pas. Réessaie dans une minute.")

async def reponse(saisie, colle=""):
    try:
        lien, nouveau = await creer_lien(saisie, colle)
    except Erreur as ex:
        return f"❌ {ex}"
    nom = discord.utils.escape_markdown(lien["name"] or lien["alias"])
    return f"# {nom}\n```{lien['url']}```" + ("" if nouveau else "\n⚠️ Il avait déjà ce lien.") + ("\n❌ Il mène encore au lien commun : ses subs ne sont pas comptés. Supprime-le dans PRIME Link, puis recrée-le ici." if not nouveau and os.environ.get("INFLOWW_TOKEN") and code(lien.get("destination")) == code(DESTINATION) else "")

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
    onlyfans = discord.ui.TextInput(label="Colle son lien OnlyFans (créé dans Infloww)", placeholder="https://onlyfans.com/stellaaprivate/c3", required=False, max_length=200)

    async def on_submit(self, it: discord.Interaction):
        if await admin(it):
            await it.response.defer(thinking=True)
            va = qui(it.guild, self.pseudo.value)
            texte = await reponse(va.name if va else self.pseudo.value, self.onlyfans.value)
            if not texte.startswith("❌"):  # le lien porte le nom d'utilisateur Discord : c'est lui qui relie les subs au VA
                texte += f"\n✅ Relié à {va.mention}" if va else "\n⚠️ Personne avec ce nom ici : il ne pourra pas voir ses subs. Mets son nom d'utilisateur Discord."
            await it.followup.send(texte, allowed_mentions=discord.AllowedMentions.none())

class BoutonLien(discord.ui.Button):
    def __init__(self, emoji=None):
        super().__init__(label="CRÉER UN LIEN", style=discord.ButtonStyle.danger, custom_id="prime_lien", emoji=emoji)

    async def callback(self, it: discord.Interaction):
        if await admin(it):
            await it.response.send_modal(Formulaire())

if __name__ == "__main__":  # test : PRIME_LINK_URL et PRIME_LINK_KEY d'un PRIME Link de test, jamais le vrai
    assert alias_suivant([]) == "stella2"
    assert alias_suivant([{"alias": a} for a in ("stella1", "stella9", "stella10", "stella_x", "autre99")]) == "stella11"
    async def essai():
        assert "stella2```" in await reponse(" @lucas_229 ")
        assert "stella2```\n⚠️" in await reponse("Lucas_229")
        assert "# jean.va\n" in (r := await reponse("jean.va")) and "stella3" in r
        a, b, c = await asyncio.gather(reponse("va_a"), reponse("va_b"), reponse("va_a"))
        assert "stella4" in a and "stella5" in b and "stella4```\n⚠️" in c
        assert "stella1```" in await reponse("arza57")
        lien, _ = await creer_lien("lucas_229")
        assert (lien["type"], lien["destination"], lien["group"]) == ("landing", DESTINATION, "PRIME INSTAGRAM")
        assert "Colle le pseudo" in await reponse(" @ ")
        os.environ["PRIME_LINK_KEY"] = "fausse"
        assert "refusée" in await reponse("x")
        os.environ["PRIME_LINK_KEY"] = ""
        assert "Il manque" in await reponse("x")
    if URL.startswith("http://127.0.0.1"):
        asyncio.run(essai())
    print("test ok")
