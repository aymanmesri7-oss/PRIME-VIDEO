"""Panneau du salon « saison » (admins) : démarrer et arrêter une saison, avec un code à taper.

La saison en cours est écrite dans le message du panneau lui-même : PRIME la relit à chaque démarrage."""
import hmac, os, re
from datetime import datetime, timedelta
import discord
import liens
import messages
import subs

SALON = "saison"
IMAGE = "saisons.webp"
poste = {}  # {"message": le panneau, "etat": ce qu'il affiche}

def code_bon(saisie):
    code = os.environ.get("SAISON_CODE", "").strip()
    return bool(code) and hmac.compare_digest(saisie.strip().encode(), code.encode())

def etat(s, maintenant):
    if not s:
        return "AUCUNE SAISON"
    return f"SAISON {s.numero} " + ("PROGRAMMÉE" if maintenant < s.debut else "EN COURS" if maintenant < s.fin else "TERMINÉE")

def texte(s, maintenant):
    corps = f"""
:prime_fusee: **Début :** <t:{int(s.debut.timestamp())}:f>
:prime_chrono: **Fin :** <t:{int(s.fin.timestamp())}:f>""" if s else "\n:prime_fusee: **Appuie sur DÉMARRER pour lancer la première.**"
    return f"## :prime_trophee: {etat(s, maintenant)}{corps}\n---\n-# :prime_attention: Une saison dure 2 semaines. Ne supprime pas ce message : les dates sont gardées dedans."

def relire(contenu):
    """L'inverse de texte() : le contenu du message -> la saison, ou None."""
    numero, dates = re.search(r"SAISON (\d+) ", contenu), re.findall(r"<t:(\d+):f>", contenu)
    if not numero or len(dates) != 2:
        return None
    return subs.Saison(int(numero[1]), *(datetime.fromtimestamp(int(d), subs.PARIS) for d in dates))

def lire_date(saisie, maintenant):
    """« » -> maintenant ; « 04/01 », « 04/01/2027 » ou « 04/01/2027 18:30 » -> ce moment."""
    if not saisie.strip():
        return maintenant
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:/(\d{4}))?(?:\s+(\d{1,2})[:hH](\d{2})?)?", saisie.strip())
    try:
        j, mois, an, h, mn = (int(x) if x else None for x in m.groups())
        d = datetime(an or maintenant.year, mois, j, h or 0, mn or 0, tzinfo=subs.PARIS)
        # sans l'année, en décembre « 04/01 » veut dire le mois d'après
        return d.replace(year=d.year + 1) if not an and d < maintenant - timedelta(days=180) else d
    except (AttributeError, ValueError):
        raise subs.Erreur("Je ne comprends pas cette date. Écris-la comme `04/01/2027 18:00`, ou laisse vide pour maintenant.")

def demarrer(actuelle, debut, maintenant):
    """-> la nouvelle saison"""
    if actuelle and actuelle.debut <= maintenant:
        if maintenant < actuelle.fin:
            raise subs.Erreur(f"La saison {actuelle.numero} est en cours. Arrête-la d'abord.")
        if debut < actuelle.fin:  # sinon les mêmes subs seraient payés deux fois
            raise subs.Erreur(f"La saison {actuelle.numero} s'est finie le {actuelle.fin:%d/%m à %H:%M}. La suivante doit commencer après.")
        numero = actuelle.numero + 1
    else:
        numero = actuelle.numero if actuelle else 1  # programmée mais pas commencée : on change juste sa date
    return subs.Saison(numero, debut, debut + subs.QUINZAINE)

def arreter(actuelle, fin, maintenant):
    if not actuelle or maintenant < actuelle.debut or maintenant >= actuelle.fin:
        raise subs.Erreur("Aucune saison n'est en cours.")
    if fin < maintenant:
        raise subs.Erreur("Cette date est déjà passée. Laisse vide pour arrêter maintenant.")
    return actuelle._replace(fin=fin)

def panneau(salon, s, maintenant):
    b = messages.Brouillon(salon, messages.ROUGE, (IMAGE, (messages.IMAGES / IMAGE).read_bytes()), texte(s, maintenant))
    vue = b.message()
    vue.children[0].add_item(discord.ui.ActionRow(Demarrer(), Arreter()))
    return vue, b.fichiers()

async def afficher(s, maintenant):
    """Écrit la saison dans le panneau. Tant que Discord n'a pas accepté, rien ne change."""
    vue, fichiers = panneau(poste["message"].channel, s, maintenant)
    await poste["message"].edit(view=vue, attachments=fichiers)
    subs.courante, poste["etat"] = s, etat(s, maintenant)

async def tenir(prime, guild):
    """Au démarrage : relit la saison dans le panneau, ou le poste. Ensuite : change son titre quand elle commence ou finit."""
    maintenant = datetime.now(subs.PARIS)
    if "message" not in poste:
        if not (salon := messages.trouver(guild, SALON)):
            return print("Saisons: pas de salon", SALON)
        async for m in salon.history(limit=200):
            contenu = str([c.to_dict() for c in m.components])
            if m.author.id == prime.user.id and "prime_saison_debut" in contenu:
                subs.courante, poste["message"] = relire(contenu), m
                break
        else:
            vue, fichiers = panneau(salon, None, maintenant)
            poste["message"], poste["etat"] = await salon.send(view=vue, files=fichiers, silent=True), etat(None, maintenant)
            subs.courante = None
    if poste.get("etat") != etat(subs.courante, maintenant):
        await afficher(subs.courante, maintenant)

class Formulaire(discord.ui.Modal):
    quand = discord.ui.TextInput(label="Quand ? (vide = maintenant)", placeholder="04/01/2027 18:00", required=False, max_length=20)
    code = discord.ui.TextInput(label="Ton code secret", max_length=60)

    def __init__(self, titre, action):
        super().__init__(title=titre)
        self.action = action

    async def on_submit(self, it: discord.Interaction):
        if not await liens.admin(it):
            return
        await it.response.defer(ephemeral=True, thinking=True)
        if not os.environ.get("SAISON_CODE", "").strip():
            return await it.followup.send("❌ Ajoute d'abord ton code sur Railway, dans la variable `SAISON_CODE`.", ephemeral=True)
        if not code_bon(self.code.value):
            return await it.followup.send("❌ Mauvais code. Rien n'a changé.", ephemeral=True)
        maintenant = datetime.now(subs.PARIS).replace(second=0, microsecond=0)
        try:
            if "message" not in poste:
                raise subs.Erreur("Le bot démarre. Réessaie dans une minute.")
            s = self.action(subs.courante, lire_date(self.quand.value, maintenant), maintenant)
            await afficher(s, maintenant)
        except subs.Erreur as ex:
            return await it.followup.send(f"❌ {ex}", ephemeral=True)
        except discord.HTTPException as ex:
            print("Saisons:", repr(ex))
            return await it.followup.send("❌ Discord a refusé de changer le panneau. Rien n'a changé, réessaie.", ephemeral=True)
        await it.followup.send(f"✅ **{etat(s, maintenant)}**\nDu <t:{int(s.debut.timestamp())}:f> au <t:{int(s.fin.timestamp())}:f>.\n-# Les images des salons changent dans 2 minutes au plus.", ephemeral=True)

class Demarrer(discord.ui.Button):
    def __init__(self):
        super().__init__(label="DÉMARRER UNE SAISON", style=discord.ButtonStyle.danger, custom_id="prime_saison_debut")

    async def callback(self, it):
        if await liens.admin(it):
            await it.response.send_modal(Formulaire("Démarrer une saison", demarrer))

class Arreter(discord.ui.Button):
    def __init__(self):
        super().__init__(label="ARRÊTER LA SAISON", style=discord.ButtonStyle.secondary, custom_id="prime_saison_fin")

    async def callback(self, it):
        if await liens.admin(it):
            await it.response.send_modal(Formulaire("Arrêter la saison", arreter))
