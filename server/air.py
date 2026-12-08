"""Moniteur de toxicité (#14) : flux temps réel du taux de soufre.

  - les mesures sont GÉNÉRÉES CÔTÉ PYTHON (consigne PDF) : random.gauss()
    autour d'un retour vers 45 ppm, toutes les 1,25 s ;
  - elles sont diffusées à tous les navigateurs connectés : WS /ws/air ;
  - au-dessus de 75 ppm : « Alerte rouge », inscrite dans le journal ;
  - POST /api/air/spike simule une éruption, POST /api/air/vent ventile.
Tout le monde voit le même air : un citoyen qui déclenche une éruption
fait passer TOUS les écrans en alerte rouge.
"""
import asyncio
import random

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

import journal
from security import require

router = APIRouter()
THRESHOLD = 75
HISTORY = 48
TICK = 1.25


class AirMonitor:
    def __init__(self) -> None:
        self.sulfur = 46.0
        self.spike_left = 0  # nombre de mesures d'éruption restantes
        self.hist = [46.0] * HISTORY
        self.alert = False
        self.clients: set[WebSocket] = set()

    def next_value(self) -> float:
        value = self.sulfur + (45 - self.sulfur) * 0.08 + random.gauss(0, 2.6)  # retour vers 45 + bruit gaussien
        if self.spike_left > 0:
            value += 11
            self.spike_left -= 1
        return max(4.0, min(140.0, value))

    def snapshot(self) -> dict:
        return {"sulfur": round(self.sulfur, 1), "alert": self.alert, "threshold": THRESHOLD}

    async def tick(self) -> None:
        self.sulfur = self.next_value()
        self.hist = [*self.hist[-(HISTORY - 1):], round(self.sulfur, 1)]
        was_alert, self.alert = self.alert, self.sulfur > THRESHOLD
        if self.alert and not was_alert:
            await run_in_threadpool(journal.log, "Moniteur", f"ALERTE ROUGE : soufre à {round(self.sulfur)} ppm.", "alert")
        elif was_alert and not self.alert:
            await run_in_threadpool(journal.log, "Moniteur", "Retour à la normale, air respirable.", "ok")
        await self.broadcast(self.snapshot())

    async def broadcast(self, data: dict) -> None:
        for client in list(self.clients):
            try:
                await client.send_json(data)
            except Exception:  # noqa: BLE001 — client parti
                self.clients.discard(client)

    async def run(self) -> None:
        """Boucle infinie lancée au démarrage du serveur."""
        while True:
            await self.tick()
            await asyncio.sleep(TICK)


monitor = AirMonitor()


def start() -> None:
    """À appeler au démarrage de l'application (voir main.py)."""
    asyncio.get_event_loop().create_task(monitor.run())


@router.websocket("/ws/air")
async def air_stream(ws: WebSocket):
    """Flux public (le moniteur est visible par les invités)."""
    await ws.accept()
    await ws.send_json({"type": "init", "hist": monitor.hist, **monitor.snapshot()})  # la courbe se remplit tout de suite
    monitor.clients.add(ws)
    try:
        while True:
            await ws.receive_text()  # on attend juste la déconnexion
    except WebSocketDisconnect:
        pass
    finally:
        monitor.clients.discard(ws)


@router.post("/api/air/spike")
def spike(user: dict = Depends(require(1))):
    monitor.spike_left = 5
    journal.log(user["name"], "a déclenché une simulation d’éruption.", "alert", user["id"])
    return monitor.snapshot()


@router.post("/api/air/vent")
def vent(user: dict = Depends(require(1))):
    monitor.spike_left = 0
    monitor.sulfur = min(monitor.sulfur, 40.0)
    journal.log(user["name"], "a lancé la ventilation des galeries.", "ok", user["id"])
    return monitor.snapshot()
