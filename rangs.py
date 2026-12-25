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
RANGS = [  # (emoji du serveur, rôle, subs)
    ("emoji_16", "👑・PRIME", "2 500"),
    ("emoji_15", "💎・DIAMANT III", "2 000"),
    ("emoji_14", "💎・DIAMANT II", "1 750"),
    ("emoji_13", "💎・DIAMANT I", "1 500"),
    ("emoji_12", "💠・PLATINE III", "1 200"),
    ("emoji_11", "💠・PLATINE II", "1 000"),
    ("emoji_10", "💠・PLATINE I", "800"),
    ("emoji_9", "🥇・OR III", "600"),
    ("emoji_8", "🥇・OR II", "500"),
    ("emoji_7", "🥇・OR I", "400"),
    ("emoji_6", "🥈・ARGENT III", "250"),
    ("emoji_5", "🥈・ARGENT II", "175"),
    ("emoji_4", "🥈・ARGENT I", "100"),
    ("emoji_3", "🥉・BRONZE III", "50"),
    ("emoji_2", "🥉・BRONZE II", "25"),
    ("emoji_1", "🥉・BRONZE I", "10"),
]
verrou = asyncio.Lock()  # deux /rangs en même temps : un seul message

def texte(guild):
    """-> (texte, problèmes). Noms exacts : le rôle « PRIME » du bot n'est jamais pris pour « 👑・PRIME »."""
    lignes, problemes = [], []
    def unique(genre, liste, nom):
        trouves = [x for x in liste if x.name == nom]
        if len(trouves) != 1:
            problemes.append(f"{genre} « {nom} » " + ("en double" if trouves else "introuvable"))
            return None
        return trouves[0]
    for nom_emoji, nom_role, subs in RANGS:
        emoji, role = unique("emoji", guild.emojis, nom_emoji), unique("rôle", guild.roles, nom_role)
        if emoji and role:
            lignes.append(f"{emoji} {role.mention} **{subs} subs**")
    return f"# 🏆 {TITRE}\n" + "\n".join(lignes) + """
---
## ⚡ Comment monter
1️⃣ Fais des subs avec ton lien
2️⃣ Atteins un palier
3️⃣ Reçois ton rang
-# 🎮 Une saison = 2 semaines. Fais au moins la moitié de ton palier pour garder ton rang.""", problemes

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
