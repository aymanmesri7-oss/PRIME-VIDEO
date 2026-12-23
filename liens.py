"""Bouton « CRÉER UN LIEN » (admins) : copie la page modèle de PRIME Link au nom du VA."""
import asyncio, os, re
import aiohttp
import discord

URL = os.environ.get("PRIME_LINK_URL", "https://app.heyyybio.com").rstrip("/")
MODELE = os.environ.get("MODELE", "stella1")  # alias de la page à dupliquer (lien « arza57 »)
DESTINATION = os.environ.get("DESTINATION", "https://onlyfans.com/stellaaprivate/c1")
SALON = "🔗・créer-un-lien"
PREFIXE = MODELE.rstrip("0123456789")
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

async def creer_lien(saisie):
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
            statut, lien = await api(s, "POST", {"from": MODELE, "alias": alias_suivant(data["links"]), "name": pseudo, "destination": DESTINATION})
            if statut != 201:
                raise Erreur(lien.get("error") or f"PRIME Link a répondu une erreur {statut}.")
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
    return f"# {nom}\n```{lien['url']}```" + ("" if nouveau else "\n⚠️ Il avait déjà ce lien.")

async def admin(it):
    if it.permissions.administrator:
        return True
    await it.response.send_message("⛔ Réservé aux admins.", ephemeral=True)
    return False

class Formulaire(discord.ui.Modal, title="Créer un lien"):
    pseudo = discord.ui.TextInput(label="Colle le pseudo du VA", max_length=33)

    async def on_submit(self, it: discord.Interaction):
        if await admin(it):
            await it.response.defer(thinking=True)
            await it.followup.send(await reponse(self.pseudo.value), allowed_mentions=discord.AllowedMentions.none())

class PanneauLiens(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🔗   CRÉER UN LIEN   🔗", style=discord.ButtonStyle.danger, custom_id="prime_lien")
    async def creer(self, it: discord.Interaction, _):
        if await admin(it):
            await it.response.send_modal(Formulaire())

async def installer(it: discord.Interaction):
    if not await admin(it):
        return
    await it.response.defer(ephemeral=True)
    try:
        salon = discord.utils.get(it.guild.text_channels, name=SALON) or await it.guild.create_text_channel(SALON, overwrites={
            it.guild.default_role: discord.PermissionOverwrite(view_channel=False),  # les admins voient toujours tout
            it.guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True)})
        await salon.send("# APPUIE SUR LE BOUTON EN BAS POUR CRÉER UN LIEN 👇", view=PanneauLiens())
    except discord.Forbidden:
        return await it.followup.send("❌ Donne-moi la permission « Gérer les salons », puis retape la commande.", ephemeral=True)
    await it.followup.send(f"✅ C'est prêt : {salon.mention}", ephemeral=True)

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
