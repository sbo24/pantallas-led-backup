"""
Router de administración para control de pantallas LED mediante VNNOX Open API
y planificación automática de encendido/suspensión basada en espectáculos.
"""
import asyncio
import logging
import re
import time as time_mod
from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated, Any, Dict, List, Literal, Optional, Tuple
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import func

from app.database.session import SessionLocal, get_db
from app.dependencies import get_current_active_user, get_current_admin_user
from app.models.event import ScheduledEvent
from app.models.settings import GlobalSettings
from app.models.show import Show
from app.services.config_service import ConfigService
from app.services.vnnox_service import VnnoxApiError, VnnoxConfigError, VnnoxService

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/admin/vnnox",
    tags=["VNNOX"],
    dependencies=[Depends(get_current_active_user)],
)

SCHEDULE_PLAN_KEY = "vnnox_schedule_plan"
TIME_SYNC_CONFIG_KEY = "vnnox_time_sync_config"
BRIGHTNESS_CONFIG_KEY = "vnnox_brightness_config"
ROTATION_AUTO_SUSPEND_KEY = "vnnox_rotation_auto_suspend"

DEFAULT_BRIGHTNESS_CONFIG: Dict[str, Any] = {
    "scope": "all_online",  # "all_online" | "plan_only"
    "slots": [
        {"id": "day", "label": "Día (Mañana)", "enabled": True, "time": "09:00", "value": 85},
        {"id": "afternoon", "label": "Tarde (Atardecer)", "enabled": True, "time": "18:30", "value": 50},
        {"id": "night", "label": "Noche (El Sueño de Toledo)", "enabled": True, "time": "21:00", "value": 25},
    ],
    "last_applied_at": None,
    "last_applied_count": 0,
    "last_applied_by": None,
    "last_realtime_value": None,
    "last_realtime_at": None,
}

DEFAULT_TIME_SYNC_CONFIG: Dict[str, Any] = {
    "enabled": True,
    "sync_time": "06:00",
    "server": "ntp1.aliyun.com",
    "scope": "all_online",  # "all_online" | "plan_only"
    "last_synced_at": None,
    "last_synced_date": None,
    "last_synced_count": 0,
    "last_synced_by": None,
}

DEFAULT_SCHEDULE_PLAN: Dict[str, Any] = {
    "auto_sync_enabled": True,
    "auto_sync_time": "00:05",
    "player_ids": [],
    "open_mode": "before_first_show",  # "before_first_show" | "fixed"
    "open_before_minutes": 60,
    "open_fixed_time": "09:00",
    "min_open_time": "07:30",
    "close_mode": "after_last_show",  # "after_last_show" | "fixed"
    "close_after_minutes": 30,
    "close_fixed_time": "22:00",
    "suspend_closed_days": True,
    "closed_day_suspend_time": "00:05",
    "permanently_suspended_ids": [],
    "day_overrides": {},  # {"YYYY-MM-DD": {"active": bool, "open_time": "HH:MM", "close_time": "HH:MM"}}
    "last_applied_date": None,
    "last_applied_at": None,
    "last_applied_by": None,
    "last_applied_summary": None,
}

MADRID_TZ = ZoneInfo("Europe/Madrid")

WEEKDAY_NAMES_ES = [
    "Lunes",
    "Martes",
    "Miércoles",
    "Jueves",
    "Viernes",
    "Sábado",
    "Domingo",
]

PDF_API_BASE_URL = "https://api.mobile.puydufouespana.com/nagios"
_PDF_CACHE_TTL_SECONDS = 300  # 5 minutos de caché en memoria por fecha
_pdf_day_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}

_EVENT_BLOCK_RE = re.compile(
    r'array\(8\)\s*\{\s*\["Gh_date"\]=>.*?\["Gh_etat"\]=>.*?\}',
    re.DOTALL,
)
_FIELD_NAME_RE = re.compile(r'\["Gh_evenement"\]=>\s*string\(\d+\)\s*"([^"]+)"')
_FIELD_TYPE_RE = re.compile(r'\["Gh_type"\]=>\s*string\(\d+\)\s*"([^"]*)"')
_FIELD_START_RE = re.compile(r'\["Gh_heuredebut"\]=>\s*string\(\d+\)\s*"(\d{4})"')
_FIELD_END_RE = re.compile(r'\["Gh_heurefin"\]=>\s*string\(\d+\)\s*"([^"]*)"')
_FIELD_DUR_RE = re.compile(r'\["Gh_duree"\]=>\s*string\(\d+\)\s*"([^"]*)"')


def _parse_pdf_schedule_html(html_text: str) -> Dict[str, Any]:
    """Extrae los espectáculos (Gh_type == 'Show') de la respuesta de la API de Puy du Fou."""
    start_marker = "=> Check PuyDuFou DB Content for table V_GrilleHoraire"
    end_marker = "=> Check Local DB Opening date"
    start_pos = html_text.find(start_marker)
    if start_pos == -1:
        return {"shows": [], "park_open": None, "park_close": None}

    end_pos = html_text.find(end_marker, start_pos)
    relevant = html_text[start_pos : end_pos if end_pos != -1 else len(html_text)]
    blocks = _EVENT_BLOCK_RE.findall(relevant)

    shows: List[Dict[str, Any]] = []
    park_open: Optional[str] = None
    park_close: Optional[str] = None

    for block in blocks:
        m_name = _FIELD_NAME_RE.search(block)
        m_type = _FIELD_TYPE_RE.search(block)
        m_start = _FIELD_START_RE.search(block)
        m_end = _FIELD_END_RE.search(block)
        m_dur = _FIELD_DUR_RE.search(block)

        if not m_name or not m_start:
            continue

        ev_name = m_name.group(1).strip()
        ev_type = (m_type.group(1).strip() if m_type else "").lower()
        raw_start = m_start.group(1)
        start_hhmm = f"{raw_start[:2]}:{raw_start[2:]}"
        start_mins = int(raw_start[:2]) * 60 + int(raw_start[2:])

        if "apertura" in ev_type or ev_name.lower() == "apertura":
            park_open = start_hhmm
            continue
        if "cierre" in ev_type or ev_name.lower() == "cierre":
            park_close = start_hhmm
            continue
        if ev_type != "show":
            continue

        raw_end = (m_end.group(1).strip() if m_end else "")
        try:
            dur_mins = int(m_dur.group(1).strip()) if m_dur and m_dur.group(1).strip() else 30
        except ValueError:
            dur_mins = 30

        if len(raw_end) == 4 and raw_end.isdigit():
            end_mins = int(raw_end[:2]) * 60 + int(raw_end[2:])
        else:
            end_mins = start_mins + dur_mins

        shows.append(
            {
                "show_name": ev_name,
                "start_time": start_hhmm,
                "start_mins": start_mins,
                "end_mins": end_mins,
                "duration_minutes": dur_mins,
            }
        )

    shows.sort(key=lambda x: x["start_mins"])
    return {"shows": shows, "park_open": park_open, "park_close": park_close}


async def _fetch_pdf_day(
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
    day_str: str,
) -> Tuple[str, Optional[Dict[str, Any]]]:
    """Consulta un día concreto en la API de Puy du Fou con caché en memoria."""
    now_ts = time_mod.time()
    cached = _pdf_day_cache.get(day_str)
    if cached and (now_ts - cached[0]) < _PDF_CACHE_TTL_SECONDS:
        return day_str, cached[1]

    url = f"{PDF_API_BASE_URL}?debug&date={day_str}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    async with sem:
        try:
            resp = await client.get(url, headers=headers)
            resp.raise_for_status()
            parsed = _parse_pdf_schedule_html(resp.text)
            _pdf_day_cache[day_str] = (now_ts, parsed)
            return day_str, parsed
        except Exception as exc:
            logger.warning("No se pudo consultar la API de Puy du Fou para %s: %s", day_str, exc)
            return day_str, None


def _extract_username(current_user: Any) -> str:
    return getattr(current_user, "username", None) or (
        current_user.get("username") if isinstance(current_user, dict) else "operator"
    )


def _time_to_minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def _str_to_minutes(s: str, fallback: int) -> int:
    try:
        parts = s.strip().split(":")
        return max(0, min(23 * 60 + 59, int(parts[0]) * 60 + int(parts[1])))
    except Exception:
        return fallback


def _minutes_to_hhmm(total_minutes: int) -> str:
    clamped = max(0, min(23 * 60 + 55, total_minutes))
    return f"{clamped // 60:02d}:{clamped % 60:02d}"


def _ensure_hhmmss(time_str: str) -> str:
    parts = time_str.strip().split(":")
    if len(parts) == 2:
        return f"{int(parts[0]):02d}:{int(parts[1]):02d}:00"
    if len(parts) >= 3:
        return f"{int(parts[0]):02d}:{int(parts[1]):02d}:{int(parts[2]):02d}"
    raise ValueError(f"Formato de hora inválido: {time_str}")


async def _load_plan(db: AsyncSession) -> Dict[str, Any]:
    result = await db.execute(
        select(GlobalSettings).where(GlobalSettings.key == SCHEDULE_PLAN_KEY)
    )
    setting = result.scalar_one_or_none()
    if not setting or not isinstance(setting.value, dict):
        return dict(DEFAULT_SCHEDULE_PLAN)
    merged = dict(DEFAULT_SCHEDULE_PLAN)
    merged.update(setting.value)
    if not isinstance(merged.get("day_overrides"), dict):
        merged["day_overrides"] = {}
    if not isinstance(merged.get("player_ids"), list):
        merged["player_ids"] = []
    if not isinstance(merged.get("permanently_suspended_ids"), list):
        merged["permanently_suspended_ids"] = []
    return merged


async def _save_plan(db: AsyncSession, plan_data: Dict[str, Any], updated_by: str) -> Dict[str, Any]:
    result = await db.execute(
        select(GlobalSettings).where(GlobalSettings.key == SCHEDULE_PLAN_KEY)
    )
    setting = result.scalar_one_or_none()
    if setting:
        setting.value = plan_data
        setting.updated_by = updated_by
        setting.updated_at = func.now()
    else:
        setting = GlobalSettings(
            key=SCHEDULE_PLAN_KEY,
            value=plan_data,
            description="Plan de encendido y suspensión automática de pantallas VNNOX basado en espectáculos",
            updated_by=updated_by,
        )
        db.add(setting)
    await db.commit()
    return plan_data


class ScreenStatusRequest(BaseModel):
    player_ids: List[str] = Field(..., min_length=1, description="IDs de reproductores VNNOX")
    status: Literal["OPEN", "CLOSE"] = Field(
        ...,
        description="OPEN = Normal (encendida), CLOSE = Suspendido (apagada/blackout)",
    )


class PermanentSuspendRequest(BaseModel):
    player_ids: List[str] = Field(..., min_length=1, description="IDs de reproductores VNNOX a apagar permanentemente")


class NtpSyncRequest(BaseModel):
    player_ids: List[str] = Field(..., min_length=1, description="IDs de reproductores VNNOX a sincronizar por NTP")
    server: str = Field("ntp1.aliyun.com", description="Servidor NTP admitido por VNNOX (ntp1.aliyun.com o us.ntp.org.cn)")
    enable: bool = Field(True, description="Activar sincronización NTP automática en el reproductor")


class TimeSyncConfigRequest(BaseModel):
    enabled: bool = Field(True, description="Activar sincronización horaria automática diaria")
    sync_time: str = Field("06:00", pattern=r"^\d{2}:\d{2}$", description="Hora diaria HH:MM (Europe/Madrid)")
    server: Literal["ntp1.aliyun.com", "us.ntp.org.cn"] = Field("ntp1.aliyun.com")
    scope: Literal["all_online", "plan_only"] = Field("all_online")


class BrightnessSlotItem(BaseModel):
    id: str
    label: str
    enabled: bool = True
    time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    value: int = Field(..., ge=0, le=100)


class BrightnessConfigRequest(BaseModel):
    scope: Literal["all_online", "plan_only"] = Field("all_online")
    slots: List[BrightnessSlotItem] = Field(..., min_length=1)


class BrightnessRealtimeRequest(BaseModel):
    value: int = Field(..., ge=0, le=100)
    scope: Literal["all_online", "plan_only"] = Field("all_online")
    player_ids: Optional[List[str]] = None


async def _load_brightness_config(db: AsyncSession) -> Dict[str, Any]:
    stmt = select(GlobalSettings).where(GlobalSettings.key == BRIGHTNESS_CONFIG_KEY)
    res = await db.execute(stmt)
    setting = res.scalar_one_or_none()
    merged = {
        **DEFAULT_BRIGHTNESS_CONFIG,
        "slots": [dict(s) for s in DEFAULT_BRIGHTNESS_CONFIG["slots"]],
    }
    if setting and isinstance(setting.value, dict):
        merged.update(setting.value)
    return merged


async def _save_brightness_config(db: AsyncSession, data: Dict[str, Any], updated_by: str) -> Dict[str, Any]:
    stmt = select(GlobalSettings).where(GlobalSettings.key == BRIGHTNESS_CONFIG_KEY)
    res = await db.execute(stmt)
    setting = res.scalar_one_or_none()
    if setting:
        setting.value = data
        setting.updated_by = updated_by
        setting.updated_at = func.now()
    else:
        setting = GlobalSettings(
            key=BRIGHTNESS_CONFIG_KEY,
            value=data,
            description="Configuración de brillo automático Día/Tarde/Noche en pantallas VNNOX",
            updated_by=updated_by,
        )
        db.add(setting)
    await db.commit()
    return data


async def _resolve_target_players_by_scope(db: AsyncSession, scope: str, explicit_ids: Optional[List[str]] = None) -> List[str]:
    if explicit_ids:
        return list(explicit_ids)
    players_data = await VnnoxService.get_players(start=0, count=100)
    online_ids = [p["player_id"] for p in players_data.get("players", []) if p.get("online")]
    if scope == "plan_only":
        plan = await _load_plan(db)
        plan_ids = set(plan.get("player_ids") or [])
        return [pid for pid in online_ids if pid in plan_ids]
    return online_ids


async def _load_time_sync_config(db: AsyncSession) -> Dict[str, Any]:
    stmt = select(GlobalSettings).where(GlobalSettings.key == TIME_SYNC_CONFIG_KEY)
    res = await db.execute(stmt)
    setting = res.scalar_one_or_none()
    merged = dict(DEFAULT_TIME_SYNC_CONFIG)
    if setting and isinstance(setting.value, dict):
        merged.update(setting.value)
    return merged


async def _save_time_sync_config(db: AsyncSession, data: Dict[str, Any], updated_by: str) -> Dict[str, Any]:
    stmt = select(GlobalSettings).where(GlobalSettings.key == TIME_SYNC_CONFIG_KEY)
    res = await db.execute(stmt)
    setting = res.scalar_one_or_none()
    if setting:
        setting.value = data
        setting.updated_by = updated_by
        setting.updated_at = func.now()
    else:
        setting = GlobalSettings(
            key=TIME_SYNC_CONFIG_KEY,
            value=data,
            description="Configuración de sincronización horaria NTP automática de pantallas VNNOX",
            updated_by=updated_by,
        )
        db.add(setting)
    await db.commit()
    return data


class DayOverride(BaseModel):
    active: bool = True
    open_time: Optional[str] = None
    close_time: Optional[str] = None


class SchedulePlanUpdate(BaseModel):
    auto_sync_enabled: bool = True
    auto_sync_time: str = "00:05"
    player_ids: List[str] = Field(default_factory=list)
    open_mode: Literal["before_first_show", "fixed"] = "before_first_show"
    open_before_minutes: int = Field(default=60, ge=0, le=360)
    open_fixed_time: str = "09:00"
    min_open_time: str = "07:30"
    close_mode: Literal["after_last_show", "fixed"] = "after_last_show"
    close_after_minutes: int = Field(default=30, ge=0, le=360)
    close_fixed_time: str = "22:00"
    suspend_closed_days: bool = True
    closed_day_suspend_time: str = "00:05"
    day_overrides: Dict[str, DayOverride] = Field(default_factory=dict)


class ApplyScheduleDay(BaseModel):
    date: str
    active: bool
    open_time: Optional[str] = None
    close_time: Optional[str] = None


class ApplyScheduleRequest(BaseModel):
    player_ids: List[str] = Field(..., min_length=1)
    days: Optional[List[ApplyScheduleDay]] = None
    suspend_closed_days: bool = True
    closed_day_suspend_time: str = "00:05"
    plan_config: Optional[SchedulePlanUpdate] = None


@router.get("/players")
async def list_vnnox_players(
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[dict, Depends(get_current_active_user)] = None,
):
    """Lista todas las pantallas registradas en VNNOX y su estado de conexión."""
    try:
        data = await VnnoxService.get_players()
        plan = await _load_plan(db)
        perm_set = set(plan.get("permanently_suspended_ids") or [])
        for p in data.get("players", []):
            p["permanently_suspended"] = p.get("player_id") in perm_set
        return {
            "success": True,
            "configured": True,
            **data,
        }
    except VnnoxConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    except VnnoxApiError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=str(exc),
        )


@router.post("/screen-status")
async def control_vnnox_screen_status(
    request: ScreenStatusRequest,
    current_user: Annotated[dict, Depends(get_current_active_user)],
):
    """Envía comando en tiempo real Normal (OPEN) o Suspendido (CLOSE) a pantallas VNNOX."""
    username = _extract_username(current_user)
    logger.info(
        "[VNNOX] Usuario '%s' solicitó screen-status=%s para %d pantalla(s): %s",
        username,
        request.status,
        len(request.player_ids),
        request.player_ids,
    )

    try:
        result = await VnnoxService.set_screen_status(
            player_ids=request.player_ids,
            status=request.status,
        )
        action_label = "encendidas (Normal)" if request.status == "OPEN" else "suspendidas temporalmente"
        return {
            "success": True,
            "message": f"Comando enviado: {len(request.player_ids)} pantalla(s) {action_label}",
            **result,
        }
    except VnnoxConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )
    except VnnoxApiError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=str(exc),
        )


@router.post("/screen-status-permanent")
async def permanent_suspend_vnnox_screens(
    request: PermanentSuspendRequest,
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[dict, Depends(get_current_active_user)] = None,
):
    """
    Apaga permanentemente una o varias pantallas:
    1. Envía CLOSE inmediato en tiempo real.
    2. Sobrescribe su Control Programado en VNNOX dejando solo CLOSE 00:05 todos los días (sin OPEN).
    3. Las excluye del Plan de Pantallas automático hasta que el operador vuelva a enviarles el plan.
    """
    username = _extract_username(current_user)
    logger.info(
        "[VNNOX] Usuario '%s' solicitó APAGADO PERMANENTE para %d pantalla(s): %s",
        username,
        len(request.player_ids),
        request.player_ids,
    )

    try:
        rt_result = await VnnoxService.set_screen_status(
            player_ids=request.player_ids,
            status="CLOSE",
        )
        perm_schedule = [
            {
                "startDate": "2026-01-01",
                "endDate": "2035-12-31",
                "weekDays": [0, 1, 2, 3, 4, 5, 6],
                "execTime": "00:05:00",
                "status": "CLOSE",
            }
        ]
        sched_result = await VnnoxService.set_scheduled_screen_status(
            player_ids=request.player_ids,
            schedules=perm_schedule,
        )
    except VnnoxConfigError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except VnnoxApiError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))

    # Excluir estas pantallas del plan automático para que a las 00:05 no vuelvan a recibir OPEN
    plan = await _load_plan(db)
    target_set = set(request.player_ids)
    plan["player_ids"] = [pid for pid in (plan.get("player_ids") or []) if pid not in target_set]
    existing_perm = set(plan.get("permanently_suspended_ids") or [])
    plan["permanently_suspended_ids"] = sorted(existing_perm | target_set)
    await _save_plan(db, plan, username)

    return {
        "success": True,
        "message": (
            f"Apagado permanente aplicado a {len(request.player_ids)} pantalla(s). "
            "No se encenderán solas hasta volver a incluirlas en Plan de Pantallas."
        ),
        "realtime_response": rt_result.get("vnnox_response"),
        "scheduled_response": sched_result.get("vnnox_response"),
    }


@router.post("/sync-time")
async def sync_vnnox_screens_time(
    request: NtpSyncRequest,
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[dict, Depends(get_current_active_user)] = None,
):
    """
    Activa y fuerza la sincronización horaria NTP (ntp1.aliyun.com) en las pantallas seleccionadas.
    """
    username = _extract_username(current_user)
    logger.info(
        "[VNNOX] Usuario '%s' solicitó sincronización NTP (%s) para %d pantalla(s)",
        username,
        request.server,
        len(request.player_ids),
    )
    try:
        result = await VnnoxService.sync_ntp_time(
            player_ids=request.player_ids,
            server=request.server,
            enable=request.enable,
        )
        # Registrar última sincronización en configuración
        cfg = await _load_time_sync_config(db)
        now_madrid = datetime.now(MADRID_TZ)
        cfg["last_synced_at"] = now_madrid.isoformat()
        cfg["last_synced_date"] = now_madrid.date().isoformat()
        cfg["last_synced_count"] = len(request.player_ids)
        cfg["last_synced_by"] = username
        await _save_time_sync_config(db, cfg, username)

        return {
            "success": True,
            "message": f"Hora sincronizada por NTP (UTC -> zona horaria España) en {len(request.player_ids)} pantalla(s).",
            **result,
        }
    except VnnoxConfigError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except VnnoxApiError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))


@router.get("/time-sync-config")
async def get_vnnox_time_sync_config(
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[dict, Depends(get_current_admin_user)] = None,
):
    """Obtener la configuración de sincronización horaria NTP automática de pantallas VNNOX."""
    cfg = await _load_time_sync_config(db)
    return {"success": True, "config": cfg}


@router.put("/time-sync-config")
async def update_vnnox_time_sync_config(
    request: TimeSyncConfigRequest,
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[dict, Depends(get_current_admin_user)] = None,
):
    """Actualizar la hora y opciones de sincronización horaria NTP automática de pantallas VNNOX."""
    username = _extract_username(current_user)
    cfg = await _load_time_sync_config(db)
    cfg.update(request.model_dump())
    saved = await _save_time_sync_config(db, cfg, username)
    return {
        "success": True,
        "message": f"Sincronización horaria automática guardada ({saved['sync_time']})",
        "config": saved,
    }


@router.get("/brightness-config")
async def get_vnnox_brightness_config(
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[dict, Depends(get_current_admin_user)] = None,
):
    """Obtener la configuración de brillo Día/Tarde/Noche de pantallas VNNOX."""
    cfg = await _load_brightness_config(db)
    return {"success": True, "config": cfg}


@router.put("/brightness-config")
async def update_vnnox_brightness_config(
    request: BrightnessConfigRequest,
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[dict, Depends(get_current_admin_user)] = None,
):
    """Guardar en ShowsTrack la configuración de brillo Día/Tarde/Noche."""
    username = _extract_username(current_user)
    cfg = await _load_brightness_config(db)
    cfg["scope"] = request.scope
    cfg["slots"] = [s.model_dump() for s in request.slots]
    saved = await _save_brightness_config(db, cfg, username)
    return {"success": True, "message": "Configuración de brillo guardada.", "config": saved}


@router.post("/brightness-realtime")
async def apply_vnnox_brightness_realtime(
    request: BrightnessRealtimeRequest,
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[dict, Depends(get_current_active_user)] = None,
):
    """Aplicar un porcentaje de brillo (0-100%) inmediatamente en las pantallas LED."""
    username = _extract_username(current_user)
    try:
        target_ids = await _resolve_target_players_by_scope(db, request.scope, request.player_ids)
        if not target_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No hay pantallas en línea para ajustar el brillo.",
            )
        result = await VnnoxService.set_brightness(player_ids=target_ids, value=request.value)
        cfg = await _load_brightness_config(db)
        cfg["last_realtime_value"] = request.value
        cfg["last_realtime_at"] = datetime.now(MADRID_TZ).isoformat()
        await _save_brightness_config(db, cfg, username)
        return {
            "success": True,
            "message": f"Brillo al {request.value}% aplicado en {len(target_ids)} pantalla(s).",
            "config": cfg,
            **result,
        }
    except VnnoxConfigError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except VnnoxApiError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))


@router.post("/brightness-apply")
async def apply_vnnox_brightness_schedule(
    request: BrightnessConfigRequest,
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[dict, Depends(get_current_admin_user)] = None,
):
    """Guardar y enviar la programación automática Día/Tarde/Noche a VNNOX."""
    username = _extract_username(current_user)
    active_slots = [s for s in request.slots if s.enabled]
    if not active_slots:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Activa al menos una franja horaria de brillo antes de enviar a VNNOX.",
        )

    schedules = [
        {
            "startDate": "2026-01-01",
            "endDate": "2035-12-31",
            "weekDays": [0, 1, 2, 3, 4, 5, 6],
            "execTime": f"{slot.time}:00",
            "type": 1,
            "value": int(slot.value),
        }
        for slot in active_slots
    ]

    try:
        target_ids = await _resolve_target_players_by_scope(db, request.scope)
        if not target_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No hay pantallas en línea para enviar la programación de brillo.",
            )
        result = await VnnoxService.set_scheduled_brightness(player_ids=target_ids, schedules=schedules)
        cfg = await _load_brightness_config(db)
        cfg["scope"] = request.scope
        cfg["slots"] = [s.model_dump() for s in request.slots]
        cfg["last_applied_at"] = datetime.now(MADRID_TZ).isoformat()
        cfg["last_applied_count"] = len(target_ids)
        cfg["last_applied_by"] = username
        saved = await _save_brightness_config(db, cfg, username)
        return {
            "success": True,
            "message": f"Programación de brillo ({len(active_slots)} franjas) enviada a {len(target_ids)} pantalla(s).",
            "config": saved,
            **result,
        }
    except VnnoxConfigError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except VnnoxApiError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))


@router.get("/schedule-plan")
async def get_vnnox_schedule_plan(
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[dict, Depends(get_current_admin_user)] = None,
):
    """Obtiene la configuración guardada del plan de encendido/suspensión VNNOX."""
    plan = await _load_plan(db)
    return {"success": True, "plan": plan}


@router.put("/schedule-plan")
async def save_vnnox_schedule_plan(
    request: SchedulePlanUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[dict, Depends(get_current_admin_user)] = None,
):
    """Guarda las reglas del plan de pantallas y excepciones por día en ShowsTrack."""
    username = _extract_username(current_user)
    existing = await _load_plan(db)
    new_data = request.model_dump()
    new_data["permanently_suspended_ids"] = existing.get("permanently_suspended_ids", [])
    new_data["last_applied_date"] = existing.get("last_applied_date")
    new_data["last_applied_at"] = existing.get("last_applied_at")
    new_data["last_applied_by"] = existing.get("last_applied_by")
    new_data["last_applied_summary"] = existing.get("last_applied_summary")

    saved = await _save_plan(db, new_data, username)
    return {
        "success": True,
        "message": "Reglas del plan guardadas correctamente",
        "plan": saved,
    }


@router.get("/schedule-preview")
async def preview_vnnox_schedule(
    start_date: Optional[date] = Query(default=None, description="Fecha inicio (YYYY-MM-DD)"),
    end_date: Optional[date] = Query(default=None, description="Fecha fin (YYYY-MM-DD)"),
    open_mode: Optional[Literal["before_first_show", "fixed"]] = Query(default=None),
    open_before_minutes: Optional[int] = Query(default=None, ge=0, le=360),
    open_fixed_time: Optional[str] = Query(default=None),
    min_open_time: Optional[str] = Query(default=None),
    close_mode: Optional[Literal["after_last_show", "fixed"]] = Query(default=None),
    close_after_minutes: Optional[int] = Query(default=None, ge=0, le=360),
    close_fixed_time: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[dict, Depends(get_current_admin_user)] = None,
):
    """
    Calcula día a día el horario de encendido y suspensión de pantallas en base a los
    espectáculos programados en ShowsTrack para ese rango de fechas.
    """
    plan = await _load_plan(db)

    # Permitir simular reglas antes de guardarlas
    eff_open_mode = open_mode or plan["open_mode"]
    eff_open_before = open_before_minutes if open_before_minutes is not None else plan["open_before_minutes"]
    eff_open_fixed = open_fixed_time or plan["open_fixed_time"]
    eff_min_open = min_open_time or plan["min_open_time"]
    eff_close_mode = close_mode or plan["close_mode"]
    eff_close_after = close_after_minutes if close_after_minutes is not None else plan["close_after_minutes"]
    eff_close_fixed = close_fixed_time or plan["close_fixed_time"]
    overrides: Dict[str, Any] = plan.get("day_overrides", {})

    today = date.today()
    s_date = start_date or today
    e_date = end_date or (s_date + timedelta(days=13))

    if e_date < s_date:
        raise HTTPException(status_code=400, detail="La fecha fin no puede ser anterior a la fecha inicio.")
    if (e_date - s_date).days > 61:
        raise HTTPException(status_code=400, detail="El rango máximo de planificación es de 62 días.")

    # Consultar días en paralelo directamente desde la API de Puy du Fou España
    date_list: List[date] = []
    c = s_date
    while c <= e_date:
        date_list.append(c)
        c += timedelta(days=1)

    sem = asyncio.Semaphore(8)
    async with httpx.AsyncClient(timeout=12.0) as client:
        fetched_pairs = await asyncio.gather(
            *(_fetch_pdf_day(client, sem, d.isoformat()) for d in date_list)
        )
    api_by_date: Dict[str, Optional[Dict[str, Any]]] = dict(fetched_pairs)

    # Fallback a BD local solo para fechas donde la API externa falló
    failed_dates = [d for d in date_list if api_by_date.get(d.isoformat()) is None]
    db_events_by_date: Dict[str, List[Dict[str, Any]]] = {}
    if failed_dates:
        stmt = (
            select(
                ScheduledEvent.event_date,
                ScheduledEvent.start_time,
                ScheduledEvent.end_time,
                ScheduledEvent.duration_minutes,
                Show.name.label("show_name"),
            )
            .join(Show, ScheduledEvent.show_id == Show.id)
            .where(
                and_(
                    ScheduledEvent.event_date.in_(failed_dates),
                    Show.is_visible == True,  # noqa: E712
                )
            )
            .order_by(ScheduledEvent.event_date.asc(), ScheduledEvent.start_time.asc())
        )
        rows = (await db.execute(stmt)).all()
        for row in rows:
            s_mins = _time_to_minutes(row.start_time)
            e_mins = _time_to_minutes(row.end_time) if row.end_time else s_mins + (row.duration_minutes or 30)
            db_events_by_date.setdefault(row.event_date.isoformat(), []).append(
                {
                    "show_name": row.show_name,
                    "start_time": row.start_time.strftime("%H:%M"),
                    "start_mins": s_mins,
                    "end_mins": e_mins,
                    "duration_minutes": row.duration_minutes or 30,
                }
            )

    min_open_mins = _str_to_minutes(eff_min_open, 7 * 60 + 30)
    days_result: List[Dict[str, Any]] = []

    for cursor in date_list:
        day_str = cursor.isoformat()
        api_day = api_by_date.get(day_str)
        if api_day is not None:
            day_events = api_day["shows"]
            day_source = "puy_du_fou_api"
        else:
            day_events = db_events_by_date.get(day_str, [])
            day_source = "local_db"

        has_shows = len(day_events) > 0
        unique_shows = sorted({e["show_name"] for e in day_events})

        first_show_time: Optional[str] = None
        first_show_name: Optional[str] = None
        last_show_time: Optional[str] = None
        last_show_end_time: Optional[str] = None
        last_show_name: Optional[str] = None

        auto_open: Optional[str] = None
        auto_close: Optional[str] = None

        if has_shows:
            first_ev = day_events[0]
            first_show_time = first_ev["start_time"]
            first_show_name = first_ev["show_name"]

            best_end_mins = -1
            last_ev = day_events[-1]
            for ev in day_events:
                if ev["end_mins"] >= best_end_mins:
                    best_end_mins = ev["end_mins"]
                    last_ev = ev

            last_show_time = last_ev["start_time"]
            last_show_end_time = _minutes_to_hhmm(best_end_mins)
            last_show_name = last_ev["show_name"]

            if eff_open_mode == "before_first_show":
                calc_open = first_ev["start_mins"] - eff_open_before
                auto_open = _minutes_to_hhmm(max(min_open_mins, calc_open))
            else:
                auto_open = eff_open_fixed

            if eff_close_mode == "after_last_show":
                calc_close = best_end_mins + eff_close_after
                auto_close = _minutes_to_hhmm(calc_close)
            else:
                auto_close = eff_close_fixed

        ov = overrides.get(day_str)
        is_manual = ov is not None
        if is_manual:
            active = bool(ov.get("active", has_shows))
            open_time = ov.get("open_time") or auto_open or eff_open_fixed
            close_time = ov.get("close_time") or auto_close or eff_close_fixed
        else:
            active = has_shows
            open_time = auto_open or eff_open_fixed
            close_time = auto_close or eff_close_fixed

        days_result.append(
            {
                "date": day_str,
                "weekday_index": cursor.weekday(),  # 0=Lun .. 6=Dom
                "weekday_name": WEEKDAY_NAMES_ES[cursor.weekday()],
                "is_today": cursor == today,
                "source": day_source,
                "has_shows": has_shows,
                "events_count": len(day_events),
                "shows_count": len(unique_shows),
                "first_show_time": first_show_time,
                "first_show_name": first_show_name,
                "last_show_time": last_show_time,
                "last_show_end_time": last_show_end_time,
                "last_show_name": last_show_name,
                "active": active,
                "open_time": open_time,
                "close_time": close_time,
                "auto_open_time": auto_open,
                "auto_close_time": auto_close,
                "is_manual": is_manual,
            }
        )

    return {
        "success": True,
        "source": "puy_du_fou_api",
        "start_date": s_date.isoformat(),
        "end_date": e_date.isoformat(),
        "days": days_result,
        "plan": plan,
    }


async def _compute_day_schedule(
    db: AsyncSession,
    target_date: date,
    plan: Dict[str, Any],
) -> Dict[str, Any]:
    """Calcula las reglas (active, open_time, close_time) para un día concreto."""
    day_str = target_date.isoformat()
    sem = asyncio.Semaphore(2)
    async with httpx.AsyncClient(timeout=12.0) as client:
        _, api_day = await _fetch_pdf_day(client, sem, day_str)

    if api_day is not None:
        day_events = api_day["shows"]
    else:
        stmt = (
            select(
                ScheduledEvent.start_time,
                ScheduledEvent.end_time,
                ScheduledEvent.duration_minutes,
                Show.name.label("show_name"),
            )
            .join(Show, ScheduledEvent.show_id == Show.id)
            .where(
                and_(
                    ScheduledEvent.event_date == target_date,
                    Show.is_visible == True,  # noqa: E712
                )
            )
            .order_by(ScheduledEvent.start_time.asc())
        )
        rows = (await db.execute(stmt)).all()
        day_events = []
        for row in rows:
            s_mins = _time_to_minutes(row.start_time)
            e_mins = _time_to_minutes(row.end_time) if row.end_time else s_mins + (row.duration_minutes or 30)
            day_events.append(
                {
                    "show_name": row.show_name,
                    "start_time": row.start_time.strftime("%H:%M"),
                    "start_mins": s_mins,
                    "end_mins": e_mins,
                }
            )

    has_shows = len(day_events) > 0
    min_open_mins = _str_to_minutes(plan.get("min_open_time", "07:30"), 7 * 60 + 30)
    auto_open = plan.get("open_fixed_time", "09:00")
    auto_close = plan.get("close_fixed_time", "22:00")

    if has_shows:
        first_ev = day_events[0]
        best_end_mins = max(ev["end_mins"] for ev in day_events)
        if plan.get("open_mode", "before_first_show") == "before_first_show":
            calc_open = first_ev["start_mins"] - int(plan.get("open_before_minutes", 60))
            auto_open = _minutes_to_hhmm(max(min_open_mins, calc_open))
        if plan.get("close_mode", "after_last_show") == "after_last_show":
            calc_close = best_end_mins + int(plan.get("close_after_minutes", 30))
            auto_close = _minutes_to_hhmm(calc_close)

    ov = (plan.get("day_overrides") or {}).get(day_str)
    if ov is not None:
        return {
            "date": day_str,
            "active": bool(ov.get("active", has_shows)),
            "open_time": ov.get("open_time") or auto_open,
            "close_time": ov.get("close_time") or auto_close,
        }

    return {
        "date": day_str,
        "active": has_shows,
        "open_time": auto_open,
        "close_time": auto_close,
    }


VNNOX_WEEKDAY_LABELS = {
    1: "Lun",
    2: "Mar",
    3: "Mié",
    4: "Jue",
    5: "Vie",
    6: "Sáb",
    0: "Dom",
}


def _build_grouped_weekly_schedules(
    day_configs: List[Dict[str, Any]],
    start_date_str: str,
    end_date_str: str,
    suspend_closed_days: bool,
    closed_day_suspend_time: str,
) -> List[Dict[str, Any]]:
    """
    Agrupa una ventana de hasta 7 días en reglas limpias de VNNOX usando weekDays
    (0=Dom, 1=Lun, ..., 6=Sáb), evitando filas duplicadas.
    """
    grouped: Dict[Tuple[str, str], List[int]] = {}

    for day_cfg in day_configs[:7]:
        d_obj = date.fromisoformat(day_cfg["date"])
        vnnox_wd = (d_obj.weekday() + 1) % 7  # Python 0=Lun..6=Dom -> VNNOX 0=Dom,1=Lun..6=Sáb

        if day_cfg.get("active"):
            open_t = _ensure_hhmmss(day_cfg.get("open_time") or "09:00")
            close_t = _ensure_hhmmss(day_cfg.get("close_time") or "22:00")
            grouped.setdefault(("OPEN", open_t), []).append(vnnox_wd)
            grouped.setdefault(("CLOSE", close_t), []).append(vnnox_wd)
        elif suspend_closed_days:
            susp_t = _ensure_hhmmss(closed_day_suspend_time or "00:05")
            grouped.setdefault(("CLOSE", susp_t), []).append(vnnox_wd)

    # Ordenar: primero OPEN por hora, luego CLOSE por hora
    sorted_keys = sorted(
        grouped.keys(),
        key=lambda k: (0 if k[0] == "OPEN" else 1, k[1]),
    )

    schedules: List[Dict[str, Any]] = []
    for status_val, exec_time in sorted_keys:
        # Ordenar días de la semana de Lun(1) a Dom(0) y eliminar duplicados
        unique_wds = sorted(
            set(grouped[(status_val, exec_time)]),
            key=lambda w: 7 if w == 0 else w,
        )
        schedules.append(
            {
                "startDate": start_date_str,
                "endDate": end_date_str,
                "weekDays": unique_wds,
                "execTime": exec_time,
                "status": status_val,
            }
        )

    return schedules


async def sync_weekly_plan_to_vnnox(
    db: AsyncSession,
    triggered_by: str,
    plan_override: Optional[Dict[str, Any]] = None,
    days_override: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Envía a VNNOX una ventana limpia de 7 días (próximos 7 días desde hoy)
    agrupando reglas idénticas por weekDays para evitar filas duplicadas.
    """
    plan = plan_override if plan_override is not None else await _load_plan(db)
    player_ids = plan.get("player_ids") or []
    if not player_ids:
        raise VnnoxApiError("No hay pantallas seleccionadas en el plan.", status_code=400)

    today_madrid = datetime.now(MADRID_TZ).date()
    window_dates = [today_madrid + timedelta(days=i) for i in range(7)]
    start_str = window_dates[0].isoformat()
    end_str = window_dates[-1].isoformat()

    override_map = {d["date"]: d for d in (days_override or []) if d.get("date")}
    day_configs: List[Dict[str, Any]] = []
    for d_obj in window_dates:
        d_str = d_obj.isoformat()
        if d_str in override_map:
            day_configs.append(override_map[d_str])
        else:
            day_configs.append(await _compute_day_schedule(db, d_obj, plan))

    schedules = _build_grouped_weekly_schedules(
        day_configs=day_configs,
        start_date_str=start_str,
        end_date_str=end_str,
        suspend_closed_days=bool(plan.get("suspend_closed_days", True)),
        closed_day_suspend_time=plan.get("closed_day_suspend_time") or "00:05",
    )

    if not schedules:
        raise VnnoxApiError(
            "No hay ninguna regla para programar en los próximos 7 días.",
            status_code=400,
        )

    logger.info(
        "[VNNOX Weekly Sync] '%s' enviando %d regla(s) agrupadas (%s a %s) a %d pantalla(s): %s",
        triggered_by,
        len(schedules),
        start_str,
        end_str,
        len(player_ids),
        [(s["status"], s["execTime"], s["weekDays"]) for s in schedules],
    )

    result = await VnnoxService.set_scheduled_screen_status(
        player_ids=player_ids,
        schedules=schedules,
    )

    vnnox_resp = result.get("vnnox_response", {})
    ok_ids = vnnox_resp.get("success", []) if isinstance(vnnox_resp, dict) else []
    fail_ids = vnnox_resp.get("fail", []) if isinstance(vnnox_resp, dict) else []

    plan_to_save = dict(plan)
    # Al sincronizar el plan con estas pantallas, dejan de estar en apagado permanente
    synced_set = set(player_ids)
    plan_to_save["permanently_suspended_ids"] = [
        pid for pid in (plan.get("permanently_suspended_ids") or []) if pid not in synced_set
    ]
    plan_to_save["last_applied_date"] = start_str
    plan_to_save["last_applied_at"] = datetime.now(timezone.utc).isoformat()
    plan_to_save["last_applied_by"] = triggered_by
    plan_to_save["last_applied_summary"] = {
        "start_date": start_str,
        "end_date": end_str,
        "schedules_count": len(schedules),
        "grouped_rules": [
            {
                "status": s["status"],
                "execTime": s["execTime"],
                "weekDays": s["weekDays"],
                "weekDaysLabels": [VNNOX_WEEKDAY_LABELS[w] for w in s["weekDays"]],
            }
            for s in schedules
        ],
        "success_count": len(ok_ids),
        "fail_count": len(fail_ids),
        "success_ids": ok_ids,
        "fail_ids": fail_ids,
    }
    await _save_plan(db, plan_to_save, triggered_by)

    return {
        "start_date": start_str,
        "end_date": end_str,
        "grouped_rules": schedules,
        "plan": plan_to_save,
        **result,
    }


async def _load_rotation_auto_suspend_state(db: AsyncSession) -> Dict[str, Any]:
    stmt = select(GlobalSettings).where(GlobalSettings.key == ROTATION_AUTO_SUSPEND_KEY)
    res = await db.execute(stmt)
    setting = res.scalar_one_or_none()
    default_state: Dict[str, Any] = {
        "suspended": False,
        "player_ids": [],
        "suspended_at": None,
        "reopened_at": None,
    }
    if setting and isinstance(setting.value, dict):
        default_state.update(setting.value)
    return default_state


async def _save_rotation_auto_suspend_state(db: AsyncSession, data: Dict[str, Any]) -> Dict[str, Any]:
    stmt = select(GlobalSettings).where(GlobalSettings.key == ROTATION_AUTO_SUSPEND_KEY)
    res = await db.execute(stmt)
    setting = res.scalar_one_or_none()
    if setting:
        setting.value = data
        setting.updated_by = "auto-scheduler"
        setting.updated_at = func.now()
    else:
        setting = GlobalSettings(
            key=ROTATION_AUTO_SUSPEND_KEY,
            value=data,
            description="Estado de suspensión automática VNNOX cuando la rotación de diapositivas no tiene contenido activo",
            updated_by="auto-scheduler",
        )
        db.add(setting)
    await db.commit()
    return data


def _is_slide_active_at(slide: Dict[str, Any], now_madrid: datetime) -> bool:
    """Evalúa si una diapositiva (horario o imagen) está activa en la fecha/hora actual (Europe/Madrid)."""
    if not isinstance(slide, dict) or not slide.get("enabled"):
        return False

    weekday_js = (now_madrid.weekday() + 1) % 7  # 0=Dom, 1=Lun, ..., 6=Sáb
    today_str = now_madrid.date().isoformat()
    hhmm = now_madrid.strftime("%H:%M")

    days_mode = slide.get("days_mode") or "all"
    if days_mode == "weekdays":
        active_days = slide.get("active_days")
        if isinstance(active_days, list) and weekday_js not in active_days:
            return False
    elif days_mode == "dates":
        start_date = slide.get("start_date")
        end_date = slide.get("end_date")
        if start_date and today_str < start_date:
            return False
        if end_date and today_str > end_date:
            return False

    if slide.get("all_day"):
        return True

    effective_start = slide.get("start_time")
    effective_end = slide.get("end_time")

    if slide.get("per_day_hours") and isinstance(slide.get("day_schedules"), dict):
        day_sched = slide["day_schedules"].get(str(weekday_js))
        if isinstance(day_sched, dict) and day_sched.get("start_time") and day_sched.get("end_time"):
            effective_start = day_sched["start_time"]
            effective_end = day_sched["end_time"]

    if not effective_start or not effective_end:
        return True

    return effective_start <= hhmm <= effective_end


def _is_rotation_active_at(slides_cfg: Dict[str, Any], now_madrid: datetime) -> bool:
    """Replica exactamente DisplayRotator.isRotationActiveNow() en backend."""
    if not isinstance(slides_cfg, dict) or slides_cfg.get("enabled") is False:
        return False

    mode = slides_cfg.get("rotation_days_mode") or "always"
    if mode == "disabled":
        return False

    if mode == "specific_days":
        weekday_js = (now_madrid.weekday() + 1) % 7
        active_days = slides_cfg.get("rotation_active_days")
        if isinstance(active_days, list) and weekday_js not in active_days:
            return False
        if (
            not slides_cfg.get("rotation_all_day")
            and slides_cfg.get("rotation_start_time")
            and slides_cfg.get("rotation_end_time")
        ):
            hhmm = now_madrid.strftime("%H:%M")
            if hhmm < slides_cfg["rotation_start_time"] or hhmm > slides_cfg["rotation_end_time"]:
                return False

    return True


def _has_active_rotation_content(slides_cfg: Dict[str, Any], now_madrid: datetime) -> bool:
    """
    Devuelve True si hay al menos un elemento activo en la rotación (horario iframe o imagen),
    o si la rotación está pausada manualmente (en cuyo caso se muestra el horario fijo).
    Devuelve False si la rotación está activa pero NO queda ningún elemento programado en esta franja.
    """
    if not _is_rotation_active_at(slides_cfg, now_madrid):
        return True

    items = slides_cfg.get("items")
    if isinstance(items, list) and len(items) > 0:
        return any(_is_slide_active_at(item, now_madrid) for item in items)

    # Fallback a estructura legacy { schedule_slide, slides }
    sched = slides_cfg.get("schedule_slide") or {}
    if sched.get("enabled") is not False and _is_slide_active_at(sched, now_madrid):
        return True
    for s in (slides_cfg.get("slides") or []):
        if _is_slide_active_at(s, now_madrid):
            return True
    return False


async def _is_within_plan_open_window(db: AsyncSession, plan: Dict[str, Any], now_madrid: datetime) -> bool:
    """Comprueba si hoy es día abierto en el Plan de Pantallas y estamos dentro de su horario encendido."""
    day_cfg = await _compute_day_schedule(db, now_madrid.date(), plan)
    if not day_cfg.get("active"):
        return False
    open_t = (day_cfg.get("open_time") or "09:00")[:5]
    close_t = (day_cfg.get("close_time") or "22:00")[:5]
    hhmm = now_madrid.strftime("%H:%M")
    return open_t <= hhmm < close_t


async def _sync_rotation_empty_screen_power(db: AsyncSession, plan: Dict[str, Any], now_madrid: datetime) -> None:
    """
    Si el Plan de Pantallas mantiene las pantallas encendidas pero la rotación de imágenes/horarios
    ya no tiene ningún elemento activo en esta franja, apaga físicamente (CLOSE) las pantallas en VNNOX.
    Cuando vuelva a haber contenido activo dentro del horario del plan, las vuelve a encender (OPEN).
    Nunca enciende pantallas marcadas en apagado permanente.
    """
    plan_player_ids = list(plan.get("player_ids") or [])
    if not plan_player_ids:
        return

    perm_suspended = set(plan.get("permanently_suspended_ids") or [])
    eligible_ids = [pid for pid in plan_player_ids if pid not in perm_suspended]
    if not eligible_ids:
        return

    slides_cfg = await ConfigService(db).get_slides_config()
    has_content = _has_active_rotation_content(slides_cfg, now_madrid)
    in_open_window = await _is_within_plan_open_window(db, plan, now_madrid)
    auto_state = await _load_rotation_auto_suspend_state(db)
    now_hhmm = now_madrid.strftime("%H:%M")

    # Caso 1: Estamos dentro del horario del plan pero no hay ninguna diapositiva ni horario activo -> APAGAR (CLOSE)
    if in_open_window and not has_content and not auto_state.get("suspended"):
        players_data = await VnnoxService.get_players(start=0, count=100)
        online_set = {
            p["player_id"] for p in players_data.get("players", []) if p.get("online")
        }
        targets = [pid for pid in eligible_ids if pid in online_set]
        if targets:
            await VnnoxService.set_screen_status(player_ids=targets, status="CLOSE")
            auto_state["suspended"] = True
            auto_state["player_ids"] = targets
            auto_state["suspended_at"] = now_madrid.isoformat()
            await _save_rotation_auto_suspend_state(db, auto_state)
            logger.info(
                "[VNNOX Scheduler] Rotación sin contenido activo a las %s -> apagando (CLOSE) %d pantalla(s).",
                now_hhmm,
                len(targets),
            )
        return

    # Caso 2: Estaban apagadas automáticamente por falta de contenido y vuelve a haber contenido activo -> ENCENDER (OPEN)
    if auto_state.get("suspended") and has_content:
        if in_open_window:
            players_data = await VnnoxService.get_players(start=0, count=100)
            online_set = {
                p["player_id"] for p in players_data.get("players", []) if p.get("online")
            }
            prev_ids = auto_state.get("player_ids") or eligible_ids
            targets = [
                pid for pid in prev_ids
                if pid in online_set and pid not in perm_suspended
            ]
            if targets:
                await VnnoxService.set_screen_status(player_ids=targets, status="OPEN")
                logger.info(
                    "[VNNOX Scheduler] Rotación vuelve a tener contenido activo a las %s -> encendiendo (OPEN) %d pantalla(s).",
                    now_hhmm,
                    len(targets),
                )
        auto_state["suspended"] = False
        auto_state["player_ids"] = []
        auto_state["reopened_at"] = now_madrid.isoformat()
        await _save_rotation_auto_suspend_state(db, auto_state)
        return

    # Caso 3: Ya salimos del horario del plan (cierre del parque) -> limpiar bandera para el día siguiente
    if auto_state.get("suspended") and not in_open_window:
        auto_state["suspended"] = False
        auto_state["player_ids"] = []
        await _save_rotation_auto_suspend_state(db, auto_state)


async def vnnox_daily_sync_loop():
    """
    Tarea en segundo plano que comprueba cada 60s (hora Europe/Madrid) si ya corresponde
    renovar automáticamente la ventana de los próximos 7 días en VNNOX.
    """
    logger.info("[VNNOX Scheduler] Iniciada tarea de sincronización automática (ventana 7 días)")
    await asyncio.sleep(10)
    while True:
        try:
            if VnnoxService.is_configured():
                now_madrid = datetime.now(MADRID_TZ)
                today_str = now_madrid.date().isoformat()
                now_hhmm = now_madrid.strftime("%H:%M")

                async with SessionLocal() as db:
                    plan = await _load_plan(db)
                    if (
                        plan.get("auto_sync_enabled", True)
                        and plan.get("player_ids")
                        and plan.get("last_applied_date") != today_str
                        and now_hhmm >= (plan.get("auto_sync_time") or "00:05")
                    ):
                        logger.info(
                            "[VNNOX Scheduler] Renovando ventana de 7 días para %s (hora %s)",
                            today_str,
                            now_hhmm,
                        )
                        await sync_weekly_plan_to_vnnox(db, triggered_by="auto-scheduler")

                    # Sincronización horaria NTP diaria configurable independientemente
                    ts_cfg = await _load_time_sync_config(db)
                    if (
                        ts_cfg.get("enabled", True)
                        and ts_cfg.get("last_synced_date") != today_str
                        and now_hhmm >= (ts_cfg.get("sync_time") or "06:00")
                    ):
                        try:
                            scope = ts_cfg.get("scope", "all_online")
                            if scope == "plan_only":
                                target_ids = list(plan.get("player_ids") or [])
                            else:
                                players_data = await VnnoxService.get_players(start=0, count=100)
                                target_ids = [
                                    p["player_id"]
                                    for p in players_data.get("players", [])
                                    if p.get("online")
                                ]
                            if target_ids:
                                await VnnoxService.sync_ntp_time(
                                    player_ids=target_ids,
                                    server=ts_cfg.get("server") or "ntp1.aliyun.com",
                                    enable=True,
                                )
                                ts_cfg["last_synced_at"] = now_madrid.isoformat()
                                ts_cfg["last_synced_date"] = today_str
                                ts_cfg["last_synced_count"] = len(target_ids)
                                ts_cfg["last_synced_by"] = "auto-scheduler"
                                await _save_time_sync_config(db, ts_cfg, "auto-scheduler")
                                logger.info(
                                    "[VNNOX Scheduler] Hora NTP sincronizada en %d pantalla(s) a las %s.",
                                    len(target_ids),
                                    now_hhmm,
                                )
                        except Exception as ntp_exc:
                            logger.warning("[VNNOX Scheduler] Error en sincronización NTP automática: %s", ntp_exc)

                    # Apagado automático VNNOX (CLOSE) si no queda ningún elemento activo en la rotación
                    try:
                        await _sync_rotation_empty_screen_power(db, plan, now_madrid)
                    except Exception as rot_exc:
                        logger.warning("[VNNOX Scheduler] Error comprobando apagado por rotación vacía: %s", rot_exc)
        except Exception as exc:
            logger.error("[VNNOX Scheduler] Error en ciclo automático: %s", exc)

        await asyncio.sleep(60)


@router.post("/schedule-apply")
async def apply_vnnox_schedule(
    request: ApplyScheduleRequest,
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[dict, Depends(get_current_admin_user)] = None,
):
    """
    Guarda el calendario/reglas completo en ShowsTrack y sincroniza en VNNOX
    los próximos 7 días agrupados limpiamente por weekDays.
    """
    username = _extract_username(current_user)
    existing_plan = await _load_plan(db)
    plan_to_use = request.plan_config.model_dump() if request.plan_config else dict(existing_plan)
    plan_to_use["player_ids"] = request.player_ids
    plan_to_use["suspend_closed_days"] = request.suspend_closed_days
    plan_to_use["closed_day_suspend_time"] = request.closed_day_suspend_time

    days_override = [d.model_dump() for d in request.days] if request.days else None

    try:
        sync_res = await sync_weekly_plan_to_vnnox(
            db=db,
            triggered_by=username,
            plan_override=plan_to_use,
            days_override=days_override,
        )
    except VnnoxConfigError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    except VnnoxApiError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc))

    summary = sync_res["plan"]["last_applied_summary"]
    return {
        "success": True,
        "message": (
            f"VNNOX sincronizado ({sync_res['start_date']} a {sync_res['end_date']}): "
            f"{summary['schedules_count']} regla(s) agrupadas "
            f"({summary['success_count']} pantalla(s) OK, {summary['fail_count']} fallo/offline)"
        ),
        **sync_res,
    }
