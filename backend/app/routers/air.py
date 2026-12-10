"""Moniteur de toxicité (#14) : flux temps réel du taux de soufre. Repris du serveur de mamad.

  WS   /ws/air          → {"type": "init", "hist": [...], ...} puis {sulfur, alert, threshold} toutes les 1,25 s
  POST /api/air/spike   → simule une éruption (Utilisateur+)
  POST /api/air/vent    → ventile les galeries (Utilisateur+)
Éruptions et ventilations : 6 par compte toutes les 10 minutes (sinon le journal se remplit en boucle).
Flux : au plus MAX_CLIENTS écrans branchés en même temps (au-delà, fermeture 1013 « réessayez plus tard »).

Les mesures sont GÉNÉRÉES CÔTÉ PYTHON (consigne PDF) : random.gauss() autour d'un retour vers 45 ppm.
Au-dessus de 75 ppm : « Alerte rouge », inscrite dans le journal. Tout le monde voit le même air.
"""
import asyncio
import logging
import random

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from app.core import ratelimit as rl
from app.core.deps import require_role
from app.core.roles import Role
from app.models import User
from app.services import journal

logger = logging.getLogger("cendres")
router = APIRouter(tags=["air"])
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
        """Boucle infinie lancée au démarrage de l'application (voir main.py)."""
        while True:
            try:
                await self.tick()
            except Exception:  # noqa: BLE001 — une mesure ratée ne doit pas arrêter le moniteur
                logger.exception("Moniteur d'air : mesure ignorée")
            await asyncio.sleep(TICK)


monitor = AirMonitor()
MAX_CLIENTS = 200


@router.websocket("/ws/air")
async def air_stream(ws: WebSocket):
    """Flux public (le moniteur est visible par les invités)."""
    await ws.accept()
    if len(monitor.clients) >= MAX_CLIENTS:
        await ws.close(code=1013)  # trop d'écrans branchés : on protège la diffusion des autres
        return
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
def spike(user: User = Depends(require_role(Role.USER))):
    rl.enforce(rl.AIR_ACTION_USER, str(user.id), "trop de manœuvres sur l'air")
    monitor.spike_left = 5
    journal.log(user.display_name, "a déclenché une simulation d'éruption.", "alert", user.id)
    return monitor.snapshot()


@router.post("/api/air/vent")
def vent(user: User = Depends(require_role(Role.USER))):
    rl.enforce(rl.AIR_ACTION_USER, str(user.id), "trop de manœuvres sur l'air")
    monitor.spike_left = 0
    monitor.sulfur = min(monitor.sulfur, 40.0)
    journal.log(user.display_name, "a lancé la ventilation des galeries.", "ok", user.id)
    return monitor.snapshot()
