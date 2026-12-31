"""Dans « discussion » : PRIME annonce chaque passage de rang tout de suite, et donne le rôle."""
import asyncio, io, re
from datetime import datetime, timedelta
import discord
from PIL import Image, ImageDraw
import arrivee
import bureau
import messages
import rangs
import subs
from carte_subs import BLANC, SOMBRE, arrondi, ecrire, large, nombre, police
from tableaux import relief, sortir

SALON = "discussion"
RATTRAPAGE = timedelta(minutes=15)  # après un redémarrage, on regarde aussi ce qui s'est passé juste avant
vu = {}  # {"saison": numéro, "subs": {qui: n}}

def pluriel(n):
    return f"{nombre(n)} sub{'s' * (n > 1)}"

def echelle(guild):
    """-> [(subs demandés, badge)] du plus bas au plus haut, d'après les noms des rôles, comme subs.rang."""
    marches = []
    for badge, role_id in rangs.RANGS:
        role = guild.get_role(role_id)
        if m := role and re.search(r"(\d+) subs?\b", role.name):
            marches.append((int(m[1]), badge))
    return sorted(marches, key=lambda x: x[0])

def nom(badge):
    metal, _, niveau = badge.removeprefix("rang_").partition("_")
    return f"{metal.upper()} {'I' * int(niveau or 0)}".strip()

def dessiner(prenom, badge, n):
    im = Image.open(messages.IMAGES / "passages" / f"{badge}.webp").convert("RGB")
    relief(im, 1222, 222, f"{prenom} PASSE".upper(), 114, 800, -3, 11, 3)
    texte, p = pluriel(n), police("Inter-ExtraBold", 42)
    l = large(texte, p) + 90
    arrondi(im, (1222 - l / 2, 494, 1222 + l / 2, 570), 38, BLANC)
    ecrire(ImageDraw.Draw(im), 1222, 532, [(texte, SOMBRE)], p, centre=True)
    return sortir(im)

def texte_rang(membre, badge, n, suivant, en_saison):
    fin = f"\n:prime_fleche: **Prochain rang :** :{suivant[1]}: **{nom(suivant[1])}, à {pluriel(suivant[0])}**" if suivant else "\n:prime_couronne: **Le plus haut rang de PRIME !**"
    return f"## :{badge}: {membre.mention} PASSE {nom(badge)} !\n:prime_feu: **Vient d'atteindre {pluriel(n)}{' cette saison' if en_saison else ''} !**{fin}"

def montees(marches, avant, apres):
    """-> {qui: (subs demandés, badge, marche suivante ou None)} : un seul message, même s'il saute plusieurs rangs."""
    resultat = {}
    for qui, n in apres.items():
        atteints = [i for i, (seuil, _) in enumerate(marches) if avant.get(qui, 0) < seuil <= n]
        if atteints:
            i = atteints[-1]
            resultat[qui] = *marches[i], marches[i + 1] if i + 1 < len(marches) else None
    return resultat

async def deja(prime, salon, depuis):
    """Ce que PRIME a écrit dans le salon depuis ce moment : après un redémarrage, pas de doublon."""
    return [str([c.to_dict() for c in m.components]) async for m in salon.history(limit=200, after=depuis) if m.author.id == prime.user.id]

averti = set()  # un seul message aux admins par rôle qui coince

async def attribuer(guild, joueurs, scores):
    """Chaque VA porte le rôle de son rang, et un seul. Une nouvelle saison repart de zéro : le rôle suit."""
    tous = dict(rangs.RANGS)
    for qui, n in scores.items():
        va, badge = joueurs[qui], subs.rang(guild, n)
        role = guild.get_role(tous[badge]) if badge else None
        anciens = [r for r in va.roles if r.id in tous.values() and r != role]
        try:
            if role and role not in va.roles:
                await va.add_roles(role, reason=f"{pluriel(n)}")
                print("Rang donné:", va.name, role.name)
            if anciens:
                await va.remove_roles(*anciens, reason="Nouveau rang")
        except discord.HTTPException as ex:
            print("Rang pas donné:", va.name, repr(ex))
            if badge not in averti:
                averti.add(badge)
                await arrivee.alerter(guild, f"❌ Je n'arrive pas à changer le rang de {va.mention}. Mets le rôle de PRIME au-dessus des rôles de rang, avec « Gérer les rôles ».")

async def tenir(prime, guild, maintenant=None):
    maintenant = maintenant or datetime.now(subs.PARIS)
    salon = next((s for s in guild.text_channels if SALON in s.name.lower()), None)
    if not salon:
        return print("Passages: salon", SALON, "introuvable")
    joueurs = {m.name.lower(): m for m in guild.members if not m.bot and not m.guild_permissions.administrator}
    scores = lambda corps: {q: n for q, (n, _) in subs.par_va(corps).items() if q in joueurs}
    periode = subs.saison(maintenant)
    apres, numero = scores(await subs.lire(*(periode[1:] if periode else ()))), periode and periode.numero
    await attribuer(guild, joueurs, apres)
    if "subs" not in vu:  # démarrage
        debut = maintenant - RATTRAPAGE
        if not periode:
            avant = apres
        else:
            avant = scores(await subs.lire(periode.debut, min(debut, periode.fin))) if debut > periode.debut else {}
        ecrits = await deja(prime, salon, debut)
    else:  # une nouvelle saison repart de zéro
        avant, ecrits = vu["subs"] if vu["saison"] == numero else {} if periode else apres, []
    for qui, (n, badge, suivant) in montees(echelle(guild), avant, apres).items():
        va = joueurs[qui]
        if any(f"{va.mention} PASSE {nom(badge)} !" in e for e in ecrits):
            continue
        image = await asyncio.to_thread(dessiner, bureau.prenom(va.display_name, va.name), badge, n)
        b = messages.Brouillon(salon, messages.ROUGE, ("rang.webp", image), texte_rang(va, badge, n, suivant, bool(periode)))
        await salon.send(view=b.message(), files=b.fichiers(), allowed_mentions=discord.AllowedMentions(users=[va], everyone=False, roles=False))
        avant = avant | {qui: apres[qui]}
        if "subs" in vu:  # si un envoi suivant échoue, celui-ci ne repart pas
            vu["subs"] = {**vu["subs"], qui: apres[qui]} if vu["saison"] == numero else avant
            vu["saison"] = numero
    vu.update(saison=numero, subs=apres)

async def essai(prime, guild, pseudo="lej5708", badge="rang_bronze_1"):
    """Test demandé par Ayman le 31/12 : le vrai message, une seule fois, sans toucher aux rôles."""
    salon = next((s for s in guild.text_channels if SALON in s.name.lower()), None)
    tous = [m for g in (guild, *(g for g in prime.guilds if g != guild)) for m in g.members if not m.bot]
    va = next((m for m in tous if m.name.lower() == pseudo), None) or next((m for m in tous if "minata" in m.display_name.lower()), None)
    if va and va.guild != guild:
        print("Essai de rang:", va.name, "n'est que sur", va.guild.name)
    if not va:
        print("Essai de rang: membres vus", [(g.name, [m.name for m in g.members if not m.bot]) for g in prime.guilds])
    marches = echelle(guild)
    i = next((i for i, (_, b) in enumerate(marches) if b == badge), None)
    if not salon or not va or i is None:
        return print("Essai de rang: introuvable", bool(salon), bool(va), i)
    if any("Simulation, juste pour tester" in str([c.to_dict() for c in m.components]) for m in [m async for m in salon.history(limit=100)]):
        return
    n = marches[i][0]
    image = await asyncio.to_thread(dessiner, bureau.prenom(va.display_name, va.name), badge, n)
    b = messages.Brouillon(salon, messages.ROUGE, ("rang.webp", image), texte_rang(va, badge, n, marches[i + 1] if i + 1 < len(marches) else None, True) + "\n-# Simulation, juste pour tester")
    m = await salon.send(view=b.message(), files=b.fichiers(), allowed_mentions=discord.AllowedMentions(users=[va], everyone=False, roles=False))
    print("Essai de rang: envoyé", m.jump_url)
