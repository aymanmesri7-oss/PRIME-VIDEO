"""python test_vocal.py : sans Discord."""
import asyncio
from types import SimpleNamespace as N
from unittest.mock import AsyncMock
import vocal

async def test():
    gens = {1: N(bot=True), 2: N(bot=False)}
    g = N(me=N(voice=None), get_member=gens.get, change_voice_state=AsyncMock())
    s = N(id=vocal.VOCAL_ID, voice_states={1: 0}, guild=g, permissions_for=lambda m: N(connect=True))
    c = N(get_channel=lambda i: s)
    await vocal.rejoindre(c)
    g.change_voice_state.assert_awaited_once_with(channel=s, self_mute=False, self_deaf=False)
    g.me.voice = N(channel=s, self_mute=False, self_deaf=False)
    await vocal.rejoindre(c)
    assert g.change_voice_state.await_count == 1  # déjà là : on ne touche à rien
    g.me.voice = N(channel=N(id=5), self_mute=False, self_deaf=False)
    await vocal.rejoindre(c)
    assert g.change_voice_state.await_count == 2  # déplacée : elle revient
    g.me.voice = N(channel=s, self_mute=False, self_deaf=True)
    await vocal.rejoindre(c); assert g.change_voice_state.await_count == 3  # casque coupé : elle le rouvre
    g.me.voice = N(channel=s, self_mute=False, self_deaf=False); vocal.PAUSE = 0
    await vocal.rejoindre(c, relancer=True)  # chaque heure : sort puis revient
    assert [x.kwargs["channel"] for x in g.change_voice_state.await_args_list[3:]] == [None, s]
    # quelqu'un entre : casque coupé, et pas de sortie horaire pendant qu'il est là
    f = g.change_voice_state; f.reset_mock(); dehors, dedans = N(channel=None), N(channel=s)
    s.voice_states = {1: 0, 2: 0}; await vocal.mouvement(c, dehors, dedans); f.assert_awaited_once_with(channel=s, self_mute=False, self_deaf=True)
    g.me.voice = N(channel=s, self_mute=False, self_deaf=True); await vocal.rejoindre(c, relancer=True); assert f.await_count == 1
    s.voice_states = {1: 0, 99: 0}; assert vocal.quelqu_un(s)  # membre pas en mémoire : compté quand même
    s.voice_states = {1: 0}; await vocal.mouvement(c, dedans, dehors); assert f.await_count == 2 and f.await_args.kwargs["self_deaf"] is False
    await vocal.mouvement(c, dehors, N(channel=N(id=5))); await vocal.mouvement(c, dedans, dedans); assert f.await_count == 2  # autre vocal, ou simple micro coupé
    s.permissions_for = lambda m: N(connect=False); g.me.voice = None
    await vocal.rejoindre(c)
    await vocal.rejoindre(N(get_channel=lambda i: None))
    assert g.change_voice_state.await_count == 2
asyncio.run(test()); print("test ok")

# la boucle : relance seulement au 120e tour
async def horaire():
    vus = []
    async def faux(client, relancer=False): vus.append(relancer)
    vrai, vocal.rejoindre = vocal.rejoindre, faux
    t = vocal.boucle(N(wait_until_ready=AsyncMock())); t.change_interval(seconds=0); t.start()
    while len(vus) < 242: await asyncio.sleep(0)
    t.cancel(); vocal.rejoindre = vrai
    assert [i for i, v in enumerate(vus) if v] == [120, 240]
asyncio.run(horaire()); print("chaque heure ok")
