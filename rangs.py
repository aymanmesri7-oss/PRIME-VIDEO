"""/rangs (admins) : Estelle poste le message des rangs dans « les-rangs », ou met à jour celui qui y est déjà."""
import asyncio
import discord
import liens
import messages

SERVEUR_ID = 1573994660412784671
SALON = "les-rangs"
ROUGE = 0xE0142F
BANNIERE = "rangs.webp"
TITRE = "Obtiens ton rang"  # sert aussi à reconnaître le message déjà envoyé
RANGS = [  # (badge animé d'Estelle, id du rôle : on peut renommer le rôle, le nombre de subs est dans son nom)
    ("rang_prime", 1579940811670425732),
    ("rang_diamant_3", 1586157583922634832),
    ("rang_diamant_2", 1586157534320795718),
    ("rang_diamant_1", 1586157384789795006),
    ("rang_platine_3", 1586157292804513915),
    ("rang_platine_2", 1586157200961962065),
    ("rang_platine_1", 1586157058116558909),
    ("rang_or_3", 1586156943884554250),
    ("rang_or_2", 1586154543962525786),
    ("rang_or_1", 1586154630348415127),
    ("rang_argent_3", 1586154124561350768),
    ("rang_argent_2", 1586154304190812181),
    ("rang_argent_1", 1586154381559079002),
    ("rang_bronze_3", 1579940144247480351),
    ("rang_bronze_2", 1579940345616011445),
    ("rang_bronze_1", 1579940629352415403),
]
verrou = asyncio.Lock()  # deux /rangs en même temps : un seul message

def texte(guild):
    """-> (texte, problèmes)"""
    lignes, problemes = [], []
    for badge, role_id in RANGS:
        emoji, role = messages.EMOJIS[guild.me.id].get(badge), guild.get_role(role_id)
        if not emoji:
            problemes.append(f"badge « {badge} » introuvable")
        if not role:
            problemes.append(f"rôle du badge « {badge} » introuvable")
        if emoji and role:
            lignes.append(f"{emoji} {role.mention}")
    return f"## :prime_trophee: {TITRE}\n" + "\n".join(lignes) + """
---
## :prime_eclair: Comment monter
:prime_un: Fais des subs avec **ton lien**
:prime_deux: Atteins **un palier**
:prime_trois: Reçois **ton rang**
-# :prime_chrono: Une saison = 2 semaines. Fais au moins la moitié de ton palier pour garder ton rang.""", problemes

async def publier(guild):
    """-> la réponse à montrer à l'admin."""
    contenu, problemes = texte(guild)
    salon = messages.trouver(guild, SALON)
    if not salon:
        problemes.append(f"salon « {SALON} » introuvable")
    if problemes:
        return "❌ Rien envoyé. Il y a un souci :\n" + "\n".join(f"- {p}" for p in problemes)
    droits = salon.permissions_for(guild.me)
    # sans l'historique, Discord renvoie un salon vide : on enverrait un doublon
    if not (droits.view_channel and droits.send_messages and droits.attach_files and droits.read_message_history):
        return f"❌ Rien envoyé. Dans {salon.mention}, donne-moi « Voir le salon », « Envoyer des messages », « Joindre des fichiers » et « Voir les anciens messages »."
    b = messages.Brouillon(salon, ROUGE, (BANNIERE, (messages.IMAGES / BANNIERE).read_bytes()), contenu)
    personne = discord.AllowedMentions.none()
    async with verrou:
        async for m in salon.history(limit=None):
            if m.author.id == guild.me.id and any(TITRE in str(c.to_dict()) for c in m.components):
                await m.edit(view=b.message(), attachments=b.fichiers(), allowed_mentions=personne)
                return f"✅ Message mis à jour : {m.jump_url}"
        m = await salon.send(view=b.message(), files=b.fichiers(), allowed_mentions=personne, silent=True)
        return f"✅ Envoyé : {m.jump_url}"

async def commande(it):
    if not await liens.admin(it):
        return
    if it.guild_id != SERVEUR_ID:
        return await it.response.send_message("❌ Tape cette commande dans le serveur où se trouve « les-rangs ».", ephemeral=True)
    await it.response.defer(ephemeral=True, thinking=True)
    try:
        reponse = await publier(it.guild)
    except discord.HTTPException as ex:
        print("Rangs:", repr(ex))
        reponse = "❌ Discord a refusé le message. Réessaie dans une minute."
    await it.followup.send(reponse, ephemeral=True)

async def comme_va(guild, va):
    """Les 16 rôles de rang ont les mêmes permissions que le rôle VA, sur le serveur et dans chaque salon."""
    if not va or va.permissions.administrator:
        return print("Permissions des rangs: rôle VA introuvable ou admin, rien changé")
    roles = [r for _, i in RANGS if (r := guild.get_role(i))]
    changes = 0
    for role in roles:
        if role.permissions != va.permissions:
            await role.edit(permissions=va.permissions, reason="Mêmes permissions que VA, demandé par Ayman")
            changes += 1
    for salon in guild.channels:
        if va in salon.overwrites:
            for role in roles:
                if salon.overwrites_for(role) != salon.overwrites_for(va):
                    await salon.set_permissions(role, overwrite=salon.overwrites_for(va), reason="Mêmes permissions que VA")
                    changes += 1
    voit = lambda r: sum(s.permissions_for(r).view_channel for s in guild.channels)
    print(f"Permissions des rangs: {len(roles)} rôles, {changes} changement(s), VA voit {voit(va)} salons, les rangs {sorted({voit(r) for r in roles})}, VA = {[n for n, v in va.permissions if v]}")
