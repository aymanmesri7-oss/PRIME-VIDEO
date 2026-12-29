"""Classement, total de la saison et objectif du jour : PRIME poste une image par salon et la change toute seule."""
import asyncio, os
from datetime import datetime, timedelta
import discord
from discord.ext import tasks
import bureau
import messages
import passages
import rangs
import saisons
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
affiche = {}  # {image: ce qu'elle montre}

def viser(fait):
    """L'objectif du jour, d'après les subs de la veille : 10 -> 100, 500 -> 1 000. Une moins bonne journée le fait redescendre."""
    return next((o for o in OBJECTIFS if o > fait), OBJECTIFS[-1])

def ordre(scores):
    """-> les noms du premier au dernier, sans ceux qui sont à zéro."""
    return [qui for qui, n in sorted(scores.items(), key=lambda x: (-x[1], x[0])) if n > 0]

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
    periode, minuit = subs.saison(maintenant), maintenant.replace(hour=0, minute=0, second=0, microsecond=0)
    corps, deux_jours = await subs.lire(*(periode[1:] if periode else ())), await subs.lire(minuit - timedelta(days=1))
    # le classement : l'équipe sans les admins
    joueurs = {m.name.lower(): m for m in guild.members if not m.bot and not m.guild_permissions.administrator}
    va = {qui: x for qui, x in subs.par_va(corps).items() if qui in joueurs}
    top, hier = ordre({q: n for q, (n, _) in va.items()})[:10], ordre({q: n - jour for q, (n, jour) in va.items()})
    lignes = [(bureau.prenom(joueurs[q].display_name, q).title(), va[q][0], subs.rang(guild, va[q][0]), hier.index(q) - i if q in hier else None) for i, q in enumerate(top)]
    async def classement():
        photos = [await photo(joueurs[q]) for q in top]
        return await asyncio.to_thread(tableaux.classement, [(l[0], p, *l[1:]) for l, p in zip(lignes, photos)])
    # la saison : tout le monde ensemble
    objectif = int(os.environ.get("OBJECTIF_SAISON", "").strip() or 14000)
    if periode:
        jour = min((min(maintenant, periode.fin) - periode.debut).days + 1, 14)
        vue = periode.numero, jour, corps["total"], objectif
    elif prochaine := subs.courante:
        d = prochaine.debut
        vue = prochaine.numero, 0, (d.date() - maintenant.date()).days, objectif, f"{'1ER' if d.day == 1 else d.day} {MOIS[d.month - 1]}"
    else:
        vue = 1, 0, None, objectif
    fait = deux_jours["today"]
    hier_fait = deux_jours["total"] - fait
    jour = fait, viser(hier_fait), hier_fait, viser(fait)
    for nom, etat, dessin in (("classement", [(l, str(joueurs[q].display_avatar)) for l, q in zip(lignes, top)], classement),
                              ("saison", vue, lambda: asyncio.to_thread(tableaux.saison, *vue)),
                              ("objectif", jour, lambda: asyncio.to_thread(tableaux.objectif, *jour))):
        try:
            await montrer(prime, nom, etat, dessin)
        except discord.HTTPException as ex:  # un salon fermé ne bloque pas les autres
            print("Affichage:", nom, repr(ex))

@tasks.loop(minutes=2)
async def boucle(prime):
    guild = prime.get_guild(rangs.SERVEUR_ID)
    if not guild:
        return
    try:
        await saisons.tenir(prime, guild)
        if subs.courante is ...:  # pas de salon « saison » : comme s'il n'y en avait pas encore
            subs.courante = None
        await actualiser(prime, guild)
    except Exception as ex:  # lecture en panne : les images d'avant restent, on réessaie au tour suivant
        print("Affichage:", repr(ex))
    try:
        await passages.tenir(prime, guild)
    except Exception as ex:
        print("Passages:", repr(ex))
