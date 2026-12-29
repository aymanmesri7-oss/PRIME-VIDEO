"""Temporaire : supprime les 11 bureaux confirmés par Ayman, puis écrit dans les logs les droits de chaque salon."""
import discord
import arrivee, rangs

BUREAUX = [1586386240586907668, 1586206351426588702, 1586152421518872658, 1583844248275525772, 1579905327585955984, 1576600196408811741, 1575924557125263570, 1575924522551615650, 1575195345766584410, 1574726832010559521, 1574726824770936832]
DROITS = ["send_messages", "send_messages_in_threads", "create_public_threads", "create_private_threads", "manage_channels", "manage_roles"]

async def tout(prime):
    try:
        g = prime.get_guild(rangs.SERVEUR_ID)
        for i in BUREAUX:
            if (s := g.get_channel(i)) and s.name.startswith(("🏠", "📸")):
                try:
                    await s.delete(reason="Demandé par Ayman"); print("Vérif supprimé:", s.name)
                except discord.HTTPException as ex:
                    print("Vérif pas supprimé:", s.name, repr(ex))
        for sid in (rangs.SERVEUR_ID, arrivee.RECRUTEMENT_ID):
            g = prime.get_guild(sid)
            print("Vérif", g.name, "everyone:", [d for d in DROITS if getattr(g.default_role.permissions, d)], "bots:", [(m.name, m.guild_permissions.administrator) for m in g.members if m.bot])
            print("Vérif rôles:", [(r.name, "ADMIN" if r.permissions.administrator else [d for d in DROITS if getattr(r.permissions, d)], len(r.members)) for r in g.roles[1:]])
            for s in sorted(g.channels, key=lambda s: (s.category.position if s.category else -1, s.position)):
                regles = {(c.name if hasattr(c, "name") else c.id): {d: v for d in DROITS + ["view_channel"] if (v := getattr(o, d)) is not None} for c, o in s.overwrites.items()}
                print("Vérif salon:", s.id, s.type, s.name, {k: v for k, v in regles.items() if v})
    except Exception as ex:
        print("Vérif:", repr(ex))
