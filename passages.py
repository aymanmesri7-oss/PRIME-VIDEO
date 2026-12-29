"""Dans « discussion » : PRIME annonce chaque passage de rang tout de suite, et les nouveaux subs une fois par heure."""
import asyncio, io, re
from datetime import datetime, timedelta
import discord
from PIL import Image, ImageDraw
import bureau
import messages
import rangs
import subs
from carte_subs import BLANC, SOMBRE, arrondi, ecrire, large, nombre, police
from tableaux import relief, sortir

SALON = "discussion"
TITRE_HEURE = "NOUVEAUX SUBS"
RATTRAPAGE = timedelta(minutes=15)  # après un redémarrage, on regarde aussi ce qui s'est passé juste avant
vu = {}  # {"saison": numéro, "subs": {qui: n}, "heure": la dernière heure annoncée}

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

async def tenir(prime, guild, maintenant=None):
    maintenant = maintenant or datetime.now(subs.PARIS)
    salon = next((s for s in guild.text_channels if SALON in s.name.lower()), None)
    if not salon:
        return print("Passages: salon", SALON, "introuvable")
    joueurs = {m.name.lower(): m for m in guild.members if not m.bot and not m.guild_permissions.administrator}
    scores = lambda corps: {q: n for q, (n, _) in subs.par_va(corps).items() if q in joueurs}
    periode = subs.saison(maintenant)
    apres, numero = scores(await subs.lire(*(periode[1:] if periode else ()))), periode and periode.numero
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
    await heure(prime, guild, salon, joueurs, scores, periode if periode and maintenant < periode.fin else None, apres, maintenant)

async def heure(prime, guild, salon, joueurs, scores, periode, apres, maintenant):
    pile = maintenant.replace(minute=0, second=0, microsecond=0)
    if vu.get("heure") == pile:
        return
    faits = scores(await subs.lire(pile - timedelta(hours=1), pile))
    faits = sorted(((q, n) for q, n in faits.items() if n > 0), key=lambda x: (-x[1], x[0]))[:25]
    if faits and not any(TITRE_HEURE in e for e in await deja(prime, salon, pile)):
        lignes = []
        for q, n in faits:
            badge = subs.rang(guild, apres.get(q, 0))
            total = f" · {nombre(apres.get(q, 0))} cette saison" if periode else ""
            lignes.append(f":{badge or 'prime_diamant'}: {joueurs[q].mention} **+{pluriel(n)}{total}**")
        b = messages.Brouillon(salon, messages.ROUGE, None, f"### :prime_feu: {TITRE_HEURE}\n" + "\n".join(lignes))
        await salon.send(view=b.message(), allowed_mentions=discord.AllowedMentions.none(), silent=True)
    vu["heure"] = pile
