"""python test_vocal.py : sans Discord."""
import asyncio
from types import SimpleNamespace as N
from unittest.mock import AsyncMock
import vocal

async def test():
    g = N(me=N(voice=None), change_voice_state=AsyncMock())
    s = N(id=vocal.VOCAL_ID, guild=g, permissions_for=lambda m: N(connect=True))
    c = N(get_channel=lambda i: s)
    await vocal.rejoindre(c)
    g.change_voice_state.assert_awaited_once_with(channel=s, self_mute=False, self_deaf=True)
    g.me.voice = N(channel=s, self_mute=False, self_deaf=True)
    await vocal.rejoindre(c)
    assert g.change_voice_state.await_count == 1  # déjà là : on ne touche à rien
    g.me.voice = N(channel=N(id=5), self_mute=False, self_deaf=True)
    await vocal.rejoindre(c)
    assert g.change_voice_state.await_count == 2  # déplacée : elle revient
    s.permissions_for = lambda m: N(connect=False); g.me.voice = None
    await vocal.rejoindre(c)
    await vocal.rejoindre(N(get_channel=lambda i: None))
    assert g.change_voice_state.await_count == 2
asyncio.run(test()); print("test ok")
