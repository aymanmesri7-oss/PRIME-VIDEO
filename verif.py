"""Temporaire : dit dans les logs ce que PRIME voit, et donne une fois « en attente » à ceux qui sont déjà sur PRIME | RECRUTEMENT."""
import arrivee, bureau, rangs

def etat(guild, role):
    moi = guild.me
    return f"rôle {role and role.name!r}, gérer les rôles {moi.guild_permissions.manage_roles}, gérer les salons {moi.guild_permissions.manage_channels}, au-dessus {bool(role) and moi.top_role > role}"

async def tout(prime):
    try:
        for nom, bot in (("PRIME", prime), ("Estelle", prime.estelle)):
            for sid, trouve in ((rangs.SERVEUR_ID, arrivee.role_va), (arrivee.RECRUTEMENT_ID, arrivee.role_attente)):
                g = bot.get_guild(sid)
                print("Vérif:", nom, g and g.name, etat(g, trouve(g)) if g else "absent", "membres vus", g and len(g.members), "arrivées vues", bot.intents.members)
        g = prime.get_guild(rangs.SERVEUR_ID)
        for s in prime.estelle.get_guild(rangs.SERVEUR_ID).text_channels:
            if s.name.startswith(("🏠", "📸")):
                gens = [f"{m.name}{' (parti)' if not g.get_member(c.id) else ''}{' admin' if m.guild_permissions.administrator else ''}" if (m := g.get_member(c.id)) else str(c.id) for c in s.overwrites if not hasattr(c, "permissions") or getattr(c, "bot", None) is not None]
                n = [m async for m in s.history(limit=100)]
                print("Vérif bureau:", s.name, "|", s.category and s.category.name, "|", gens, "|", sum(not m.author.bot for m in n), "messages de personnes")
        print("Vérif VA:", [(m.name, any(r == arrivee.role_va(g) for r in m.roles)) for m in g.members if not m.bot])
        r = prime.get_guild(arrivee.RECRUTEMENT_ID)
        if r and (role := arrivee.role_attente(r)):
            for m in list(r.members):
                if not m.bot and not m.guild_permissions.administrator and role not in m.roles:
                    print("Vérif en attente:", m.name, [x.name for x in m.roles[1:]], await arrivee.donner(m, role, "en attente"))
            print("Vérif recrutement:", [(m.name, [x.name for x in m.roles[1:]]) for m in r.members if not m.bot])
        elif r:
            print("Vérif rôles:", [x.name for x in r.roles])
    except Exception as ex:
        print("Vérif:", repr(ex))
