"""Temporaire : retire « en attente » aux BOSS et note les numéros des bureaux dans les logs."""
import arrivee, rangs

async def tout(prime):
    try:
        r = prime.get_guild(arrivee.RECRUTEMENT_ID); role = arrivee.role_attente(r)
        for m in list(role.members):
            if any(x.name == "BOSS" for x in m.roles):
                await m.remove_roles(role); print("Vérif: retiré à", m.name)
        print("Vérif en attente:", [m.name for m in role.members])
        for s in prime.estelle.get_guild(rangs.SERVEUR_ID).text_channels:
            if s.name.startswith(("🏠", "📸")):
                print("Vérif bureau:", s.id, s.name)
    except Exception as ex:
        print("Vérif:", repr(ex))
