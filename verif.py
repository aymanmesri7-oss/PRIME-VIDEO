"""Temporaire : ferme l'écriture dans tous les salons, sauf « discussions », « flex » et « général »."""
import asyncio
import discord
import arrivee, rangs

ECRIRE = ["send_messages", "send_messages_in_threads", "create_public_threads", "create_private_threads"]
GERER = ["manage_channels", "manage_roles"]
OUVERTS = {rangs.SERVEUR_ID: [1573994663399137332, 1579223206781386832], arrivee.RECRUTEMENT_ID: [1586374696570454169]}
DIRECTION = [1573994663713706177, 1586139098694029435]  # privé : l'équipe continue d'y écrire

async def tout(prime):
    for sid, ouverts in OUVERTS.items():
        g = prime.get_guild(sid)
        for s in g.channels:
            if isinstance(s, discord.CategoryChannel) or s.category_id in DIRECTION or s.name.startswith(("🏠", "📸")):
                continue
            avant = s.overwrites_for(g.default_role)
            apres = discord.PermissionOverwrite.from_pair(*avant.pair())
            apres.update(**dict.fromkeys(GERER, False), **dict.fromkeys(ECRIRE, None if s.id in ouverts else False))
            try:
                if apres != avant:
                    s = await s.set_permissions(g.default_role, overwrite=apres, reason="Demandé par Ayman") or s
            except discord.HTTPException as ex:
                print("Vérif raté:", s.name, repr(ex))
        await asyncio.sleep(5)
        role = arrivee.role_va(g) if sid == rangs.SERVEUR_ID else arrivee.role_attente(g)
        libres = [s.name for s in g.channels if not isinstance(s, discord.CategoryChannel) and s.permissions_for(role).view_channel and s.permissions_for(role).send_messages]
        gerent = [s.name for s in g.channels if s.permissions_for(role).manage_channels or s.permissions_for(role).manage_roles]
        voient = sum(s.permissions_for(role).view_channel for s in g.channels)
        print("Vérif", g.name, "| rôle", role.name, "| peut écrire :", libres, "| peut gérer :", gerent, "| voit", voient, "salons")
