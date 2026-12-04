"""
Servicio de integración con NovaStar VNNOX Open Platform API v2 (Europa).
Permite consultar el estado de las pantallas LED y enviar comandos en tiempo real
(Normal / Suspendido) de forma segura desde el backend.
"""
import hashlib
import logging
import os
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Literal

import httpx
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# Cargar .env del directorio backend si existe (nunca se sube a Git)
_BACKEND_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
if _BACKEND_ENV_PATH.exists():
    load_dotenv(_BACKEND_ENV_PATH)


class VnnoxConfigError(Exception):
    """Error cuando faltan credenciales de VNNOX."""


class VnnoxApiError(Exception):
    """Error devuelto por la API de VNNOX."""

    def __init__(self, message: str, status_code: int = 502, details: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.details = details


class VnnoxService:
    """Cliente asíncrono para la API v2 de VNNOX Open Platform."""

    DEFAULT_TIMEOUT = 15.0

    @classmethod
    def _get_config(cls) -> Dict[str, str]:
        base_url = os.getenv("VNNOX_BASE_URL", "https://open-eu.vnnox.com").rstrip("/")
        app_key = os.getenv("VNNOX_APP_KEY", "").strip()
        app_secret = os.getenv("VNNOX_APP_SECRET", "").strip()
        return {
            "base_url": base_url,
            "app_key": app_key,
            "app_secret": app_secret,
        }

    @classmethod
    def is_configured(cls) -> bool:
        cfg = cls._get_config()
        return bool(cfg["app_key"] and cfg["app_secret"])

    @classmethod
    def _build_headers(cls) -> Dict[str, str]:
        cfg = cls._get_config()
        if not cfg["app_key"] or not cfg["app_secret"]:
            raise VnnoxConfigError(
                "VNNOX no está configurado. Define VNNOX_APP_KEY y VNNOX_APP_SECRET en el archivo .env del backend."
            )

        nonce = uuid.uuid4().hex
        cur_time = str(int(time.time()))
        raw_signature = f"{cfg['app_secret']}{nonce}{cur_time}".encode("utf-8")
        checksum = hashlib.sha256(raw_signature).hexdigest()

        return {
            "AppKey": cfg["app_key"],
            "Nonce": nonce,
            "CurTime": cur_time,
            "CheckSum": checksum,
            "Content-Type": "application/json",
        }

    @classmethod
    async def get_players(cls, count: int = 100, start: int = 0) -> Dict[str, Any]:
        """Obtiene la lista de pantallas/reproductores registrados en VNNOX."""
        cfg = cls._get_config()
        headers = cls._build_headers()
        url = f"{cfg['base_url']}/v2/player/list"

        try:
            async with httpx.AsyncClient(timeout=cls.DEFAULT_TIMEOUT) as client:
                response = await client.get(
                    url,
                    params={"count": count, "start": start},
                    headers=headers,
                )
        except httpx.RequestError as exc:
            logger.error("Error de red conectando con VNNOX: %s", exc)
            raise VnnoxApiError(f"No se pudo conectar con VNNOX: {exc}", status_code=502)

        if response.status_code != 200:
            logger.error("VNNOX player/list devolvió HTTP %s: %s", response.status_code, response.text)
            raise VnnoxApiError(
                f"VNNOX devolvió HTTP {response.status_code}",
                status_code=502,
                details=response.text,
            )

        data = response.json()
        rows: List[Dict[str, Any]] = data.get("rows", [])

        players = []
        for row in rows:
            online = row.get("onlineStatus") == 1
            player_type_code = row.get("playerType")
            player_type_label = (
                "Reproductor sincrónico"
                if player_type_code == 1
                else "Reproductor asincrónico"
                if player_type_code == 2
                else f"Tipo {player_type_code}"
            )
            players.append(
                {
                    "player_id": row.get("playerId"),
                    "name": row.get("name", "Sin nombre"),
                    "sn": row.get("sn", ""),
                    "player_type": player_type_code,
                    "player_type_label": player_type_label,
                    "product_name": row.get("productName", ""),
                    "width": row.get("width", ""),
                    "height": row.get("height", ""),
                    "ip": row.get("ip", ""),
                    "version": row.get("version", ""),
                    "online": online,
                    "last_online_time": row.get("lastOnlineTime", ""),
                }
            )

        # Ordenar: primero en línea, luego alfabéticamente por nombre
        players.sort(key=lambda p: (not p["online"], (p["name"] or "").lower()))

        online_count = sum(1 for p in players if p["online"])
        offline_count = len(players) - online_count

        return {
            "total": data.get("total", len(players)),
            "online_count": online_count,
            "offline_count": offline_count,
            "players": players,
        }

    @classmethod
    async def set_screen_status(
        cls,
        player_ids: List[str],
        status: Literal["OPEN", "CLOSE"],
    ) -> Dict[str, Any]:
        """
        Envía comando en tiempo real a una o varias pantallas VNNOX:
        - 'OPEN': Normal (pantalla encendida)
        - 'CLOSE': Suspendido (pantalla apagada / blackout)
        """
        if not player_ids:
            raise VnnoxApiError("Debes seleccionar al menos una pantalla.", status_code=400)

        cfg = cls._get_config()
        headers = cls._build_headers()
        url = f"{cfg['base_url']}/v2/player/real-time-control/screen-status"
        payload = {
            "playerIds": player_ids,
            "status": status,
        }

        try:
            async with httpx.AsyncClient(timeout=cls.DEFAULT_TIMEOUT) as client:
                response = await client.post(url, json=payload, headers=headers)
        except httpx.RequestError as exc:
            logger.error("Error de red enviando screen-status a VNNOX: %s", exc)
            raise VnnoxApiError(f"No se pudo conectar con VNNOX: {exc}", status_code=502)

        try:
            resp_data = response.json()
        except Exception:
            resp_data = {"raw": response.text}

        if response.status_code != 200:
            logger.error(
                "VNNOX screen-status (%s) devolvió HTTP %s: %s",
                status,
                response.status_code,
                resp_data,
            )
            vnnox_err = resp_data.get("error", {}) if isinstance(resp_data, dict) else {}
            err_code = vnnox_err.get("code", "")
            err_msg = vnnox_err.get("message", "")
            if err_code == "INSUFFICIENT_PERMISSIONS":
                friendly_msg = (
                    "VNNOX requiere completar la Autenticación de Empresa (Enterprise Authentication) "
                    "en open-eu.vnnox.com para usar comandos de control en tiempo real."
                )
            elif err_msg:
                friendly_msg = f"VNNOX (HTTP {response.status_code}): {err_msg}"
            else:
                friendly_msg = f"VNNOX rechazó el comando (HTTP {response.status_code})"
            raise VnnoxApiError(
                friendly_msg,
                status_code=403 if response.status_code == 403 else 502,
                details=resp_data,
            )

        logger.info(
            "Comando VNNOX screen-status=%s enviado a %d pantalla(s): %s",
            status,
            len(player_ids),
            resp_data,
        )

        return {
            "status": status,
            "requested_player_ids": player_ids,
            "vnnox_response": resp_data,
        }

    @classmethod
    async def set_scheduled_screen_status(
        cls,
        player_ids: List[str],
        schedules: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Envía un plan de control programado (OPEN / CLOSE por fechas y horas)
        a VNNOX mediante /v2/player/scheduled-control/screen-status.
        """
        if not player_ids:
            raise VnnoxApiError("Debes seleccionar al menos una pantalla.", status_code=400)
        if not schedules:
            raise VnnoxApiError("No hay reglas de programación para enviar.", status_code=400)

        cfg = cls._get_config()
        headers = cls._build_headers()
        url = f"{cfg['base_url']}/v2/player/scheduled-control/screen-status"
        payload = {
            "playerIds": player_ids,
            "schedules": schedules,
        }

        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                response = await client.post(url, json=payload, headers=headers)
        except httpx.RequestError as exc:
            logger.error("Error de red enviando scheduled-control a VNNOX: %s", exc)
            raise VnnoxApiError(f"No se pudo conectar con VNNOX: {exc}", status_code=502)

        try:
            resp_data = response.json()
        except Exception:
            resp_data = {"raw": response.text}

        if response.status_code != 200:
            logger.error(
                "VNNOX scheduled-control devolvió HTTP %s: %s",
                response.status_code,
                resp_data,
            )
            vnnox_err = resp_data.get("error", {}) if isinstance(resp_data, dict) else {}
            err_msg = vnnox_err.get("message", "")
            friendly_msg = (
                f"VNNOX (HTTP {response.status_code}): {err_msg}"
                if err_msg
                else f"VNNOX rechazó la programación (HTTP {response.status_code})"
            )
            raise VnnoxApiError(
                friendly_msg,
                status_code=403 if response.status_code == 403 else 502,
                details=resp_data,
            )

        logger.info(
            "Plan VNNOX scheduled-control (%d reglas) enviado a %d pantalla(s): %s",
            len(schedules),
            len(player_ids),
            resp_data,
        )

        return {
            "schedules_count": len(schedules),
            "requested_player_ids": player_ids,
            "vnnox_response": resp_data,
        }

    @classmethod
    async def sync_ntp_time(
        cls,
        player_ids: List[str],
        server: str = "ntp1.aliyun.com",
        enable: bool = True,
    ) -> Dict[str, Any]:
        """
        Activa y fuerza la sincronización horaria NTP en las pantallas LED mediante
        /v2/player/real-time-control/ntp.
        Nota: VNNOX API v2 exige 'ntp1.aliyun.com' o 'us.ntp.org.cn'.
        NTP sincroniza en UTC universal y cada reproductor aplica su zona horaria (Europe/Madrid).
        """
        if not player_ids:
            raise VnnoxApiError("Debes seleccionar al menos una pantalla.", status_code=400)

        allowed_servers = {"ntp1.aliyun.com", "us.ntp.org.cn"}
        if server not in allowed_servers:
            server = "ntp1.aliyun.com"

        cfg = cls._get_config()
        headers = cls._build_headers()
        url = f"{cfg['base_url']}/v2/player/real-time-control/ntp"
        payload = {
            "playerIds": player_ids,
            "server": server,
            "enable": enable,
        }

        try:
            async with httpx.AsyncClient(timeout=cls.DEFAULT_TIMEOUT) as client:
                response = await client.post(url, json=payload, headers=headers)
        except httpx.RequestError as exc:
            logger.error("Error de red enviando sincronización NTP a VNNOX: %s", exc)
            raise VnnoxApiError(f"No se pudo conectar con VNNOX: {exc}", status_code=502)

        try:
            resp_data = response.json()
        except Exception:
            resp_data = {"raw": response.text}

        if response.status_code != 200:
            logger.error("VNNOX NTP sync devolvió HTTP %s: %s", response.status_code, resp_data)
            vnnox_err = resp_data.get("error", {}) if isinstance(resp_data, dict) else {}
            err_msg = vnnox_err.get("message", "") or f"HTTP {response.status_code}"
            raise VnnoxApiError(
                f"VNNOX rechazó la sincronización NTP ({err_msg})",
                status_code=403 if response.status_code == 403 else 502,
                details=resp_data,
            )

        logger.info(
            "Sincronización NTP (%s) enviada a %d pantalla(s): %s",
            server,
            len(player_ids),
            resp_data,
        )
        return {
            "server": server,
            "enable": enable,
            "requested_player_ids": player_ids,
            "vnnox_response": resp_data,
        }

    @classmethod
    async def set_brightness(
        cls,
        player_ids: List[str],
        value: int,
    ) -> Dict[str, Any]:
        """
        Ajusta el brillo en tiempo real (0-100%) en una o varias pantallas LED
        mediante /v2/player/real-time-control/brightness.
        """
        if not player_ids:
            raise VnnoxApiError("Debes seleccionar al menos una pantalla.", status_code=400)
        if not (0 <= value <= 100):
            raise VnnoxApiError("El brillo debe estar entre 0 y 100.", status_code=400)

        cfg = cls._get_config()
        headers = cls._build_headers()
        url = f"{cfg['base_url']}/v2/player/real-time-control/brightness"
        payload = {
            "playerIds": player_ids,
            "value": int(value),
        }

        try:
            async with httpx.AsyncClient(timeout=cls.DEFAULT_TIMEOUT) as client:
                response = await client.post(url, json=payload, headers=headers)
        except httpx.RequestError as exc:
            logger.error("Error de red enviando brillo en tiempo real a VNNOX: %s", exc)
            raise VnnoxApiError(f"No se pudo conectar con VNNOX: {exc}", status_code=502)

        try:
            resp_data = response.json()
        except Exception:
            resp_data = {"raw": response.text}

        if response.status_code != 200:
            logger.error("VNNOX brightness realtime devolvió HTTP %s: %s", response.status_code, resp_data)
            vnnox_err = resp_data.get("error", {}) if isinstance(resp_data, dict) else {}
            err_msg = vnnox_err.get("message", "") or f"HTTP {response.status_code}"
            raise VnnoxApiError(
                f"VNNOX rechazó el ajuste de brillo ({err_msg})",
                status_code=403 if response.status_code == 403 else 502,
                details=resp_data,
            )

        logger.info("Brillo %d%% enviado en tiempo real a %d pantalla(s)", value, len(player_ids))
        return {
            "value": value,
            "requested_player_ids": player_ids,
            "vnnox_response": resp_data,
        }

    @classmethod
    async def set_scheduled_brightness(
        cls,
        player_ids: List[str],
        schedules: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Envía la programación diaria de brillo (Día / Tarde / Noche) a VNNOX
        mediante /v2/player/scheduled-control/brightness.
        """
        if not player_ids:
            raise VnnoxApiError("Debes seleccionar al menos una pantalla.", status_code=400)
        if not schedules:
            raise VnnoxApiError("Debes activar al menos una franja de brillo.", status_code=400)

        cfg = cls._get_config()
        headers = cls._build_headers()
        url = f"{cfg['base_url']}/v2/player/scheduled-control/brightness"
        payload = {
            "playerIds": player_ids,
            "schedules": schedules,
            "autoProfile": {
                "failValue": 50,
                "segments": [
                    {"environmentBrightness": 500, "screenBrightness": 20, "id": 0},
                    {"environmentBrightness": 1200, "screenBrightness": 30, "id": 1},
                    {"environmentBrightness": 2000, "screenBrightness": 40, "id": 2},
                    {"environmentBrightness": 5000, "screenBrightness": 60, "id": 3},
                    {"environmentBrightness": 8000, "screenBrightness": 80, "id": 4},
                    {"environmentBrightness": 12000, "screenBrightness": 90, "id": 5},
                    {"environmentBrightness": 30000, "screenBrightness": 100, "id": 6},
                ],
            },
        }

        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                response = await client.post(url, json=payload, headers=headers)
        except httpx.RequestError as exc:
            logger.error("Error de red enviando brillo programado a VNNOX: %s", exc)
            raise VnnoxApiError(f"No se pudo conectar con VNNOX: {exc}", status_code=502)

        try:
            resp_data = response.json()
        except Exception:
            resp_data = {"raw": response.text}

        if response.status_code != 200:
            logger.error("VNNOX scheduled brightness devolvió HTTP %s: %s", response.status_code, resp_data)
            vnnox_err = resp_data.get("error", {}) if isinstance(resp_data, dict) else {}
            err_msg = vnnox_err.get("message", "") or f"HTTP {response.status_code}"
            raise VnnoxApiError(
                f"VNNOX rechazó la programación de brillo ({err_msg})",
                status_code=403 if response.status_code == 403 else 502,
                details=resp_data,
            )

        logger.info("Programación de brillo (%d franjas) enviada a %d pantalla(s)", len(schedules), len(player_ids))
        return {
            "schedules_count": len(schedules),
            "requested_player_ids": player_ids,
            "vnnox_response": resp_data,
        }
