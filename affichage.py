"""Classement, total de la saison et objectif du jour : PRIME poste une image par salon et la change toute seule."""
import asyncio, os
from datetime import datetime, time, timedelta
import discord
from discord.ext import tasks
import bureau
import messages
import rangs
import subs
import tableaux

SALONS = {"classement": 1573994663713706175, "saison": 1579500163590791228, "objectif": 1579223288205283483}
TEXTES = {
    "classement": "## :prime_trophee: QUI SERA DANS LE TOP 10 ?\n:prime_fleche: **Fais des subs et prends ta place !**",
    "saison": "## :prime_feu: ON GAGNE ENSEMBLE\n:prime_diamant: **Chaque sub compte.**\n:prime_cible: **On va chercher l'objectif !**",
    "objectif": "## :prime_eclair: ON LÂCHE RIEN\n:prime_fusee: **Tous ensemble, on explose l'objectif du jour !**",
}
OBJECTIFS = [100, 200, 500, 1000, 2000, 3000, 4000, 5000, 6000, 8000, 10000]  # subs par jour
MOIS = "JANVIER FÉVRIER MARS AVRIL MAI JUIN JUILLET AOÛT SEPTEMBRE OCTOBRE NOVEMBRE DÉCEMBRE".split()
lus, affiche = {}, {}  # {lien: (nombre de subs, fans)} ; {image: ce qu'elle montre}

def viser(fait):
    """L'objectif du jour, d'après les subs de la veille : 10 -> 100, 500 -> 1 000. Une moins bonne journée le fait redescendre."""
    return next((o for o in OBJECTIFS if o > fait), OBJECTIFS[-1])

async def dates(guild):
    """-> {nom d'utilisateur: dates de ses subs}, pour les membres et les VA de PRIME Link."""
    if not subs.cle():  # pas encore de clé : les images s'affichent à zéro
        return {}
    suivi = (await subs.liens_suivi())[1]
    a_qui = await subs.relies(suivi)
    connus = {m.name.lower() for m in guild.members}
    if "prime" in subs.memoire:
        connus |= {(l.get("name") or "").strip().removeprefix("@").lower() for l in subs.memoire["prime"][1]}
    equipe = {}
    async with subs.ouvrir() as s:
        for l in suivi:
            if (qui := a_qui[str(l["id"])]) not in connus:
                continue
            n = l.get("subCount")
            if n is None or lus.get(l["id"], (None,))[0] != n:  # on ne relit que les liens qui ont bougé
                lus[l["id"]] = n, await subs.lire(s, "linkfans", creatorId=l["creatorId"], linkType="TRACKING", linkId=l["id"])
            equipe.setdefault(qui, {}).update({f["fanId"]: subs.date(f["subscribedTime"]) for f in lus[l["id"]][1]})
    return {qui: list(fans.values()) for qui, fans in equipe.items()}

def ordre(equipe, debut, fin):
    """-> [(nom, subs)] du premier au dernier. À égalité, le premier arrivé au score passe devant."""
    compte = {qui: [d for d in ds if debut <= d < fin] for qui, ds in equipe.items()}
    return [(qui, len(ds)) for qui, ds in sorted(compte.items(), key=lambda x: (-len(x[1]), max(x[1], default=fin), x[0])) if ds]

async def photo(membre):
    try:
        return await membre.display_avatar.replace(size=256, static_format="png", format="png").read()
    except discord.HTTPException:
        return None

async def montrer(prime, nom, etat, dessin):
    """Poste l'image, ou remplace la précédente si ce qu'elle montre a changé."""
    if affiche.get(nom) == etat:
        return
    salon = prime.get_channel(SALONS[nom])
    if not salon:
        return print("Affichage: salon introuvable", nom)
    b = messages.Brouillon(salon, messages.ROUGE, (f"prime_{nom}.webp", await dessin()), TEXTES[nom])
    siens = [m async for m in salon.history(limit=200) if m.author.id == prime.user.id and b.image[0] in str([a.filename for a in m.attachments] + [c.to_dict() for c in m.components])]
    garde = next((m for m in siens if m.components), None)
    if garde:
        await garde.edit(view=b.message(), attachments=b.fichiers())
    else:
        await salon.send(view=b.message(), files=b.fichiers(), silent=True)
    for m in siens:  # les images d'avant, sans texte
        if m is not garde:
            await m.delete()
    affiche[nom] = etat

async def actualiser(prime, guild, maintenant=None):
    maintenant = maintenant or datetime.now(subs.PARIS)
    equipe = await dates(guild)
    demain = maintenant + timedelta(days=1)
    debut = (periode := subs.saison(maintenant)) and periode[0] or subs.DEPUIS
    # le classement : l'équipe sans les admins
    joueurs = {m.name.lower(): m for m in guild.members if not m.bot and not m.guild_permissions.administrator}
    va = {qui: ds for qui, ds in equipe.items() if qui in joueurs}
    top = ordre(va, debut, demain)[:10]
    hier = [qui for qui, _ in ordre(va, debut, maintenant - timedelta(days=1))]
    lignes = [(bureau.prenom(joueurs[q].display_name, q).title(), n, subs.rang(guild, n), hier.index(q) - i if q in hier else None) for i, (q, n) in enumerate(top)]
    async def classement():
        photos = [await photo(joueurs[q]) for q, _ in top]
        return await asyncio.to_thread(tableaux.classement, [(l[0], p, *l[1:]) for l, p in zip(lignes, photos)])
    # la saison : tout le monde ensemble
    objectif = int(os.environ.get("OBJECTIF_SAISON", "").strip() or 14000)
    if periode:
        numero = (debut.replace(tzinfo=None) - subs.depart()) // subs.QUINZAINE + 1
        vue = numero, (maintenant.date() - debut.date()).days + 1, sum(n for _, n in ordre(equipe, debut, demain)), objectif
    else:
        d = subs.depart()
        vue = 1, 0, (d.date() - maintenant.date()).days, objectif, f"{'1ER' if d.day == 1 else d.day} {MOIS[d.month - 1]}"
    minuit = datetime.combine(maintenant.date(), time(), subs.PARIS)
    veille = datetime.combine(maintenant.date() - timedelta(days=1), time(), subs.PARIS)
    fait, hier_fait = (sum(n for _, n in ordre(equipe, *bornes)) for bornes in ((minuit, demain), (veille, minuit)))
    jour = fait, viser(hier_fait), hier_fait, viser(fait)
    for nom, etat, dessin in (("classement", [(l, str(joueurs[q].display_avatar)) for l, (q, _) in zip(lignes, top)], classement),
                              ("saison", vue, lambda: asyncio.to_thread(tableaux.saison, *vue)),
                              ("objectif", jour, lambda: asyncio.to_thread(tableaux.objectif, *jour))):
        try:
            await montrer(prime, nom, etat, dessin)
        except discord.HTTPException as ex:  # un salon fermé ne bloque pas les autres
            print("Affichage:", nom, repr(ex))

@tasks.loop(minutes=11)  # les liens Infloww sont gardés 10 minutes
async def boucle(prime):
    guild = prime.get_guild(rangs.SERVEUR_ID)
    if not guild:
        return
    try:
        await actualiser(prime, guild)
    except Exception as ex:  # lecture en panne : les images d'avant restent, on réessaie au tour suivant
        print("Affichage:", repr(ex))
