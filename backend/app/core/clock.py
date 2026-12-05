"""Relógio único do sistema: datas sempre geradas no servidor, em UTC."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.core.config import get_settings


def agora() -> datetime:
    return datetime.now(UTC)


def fuso() -> ZoneInfo:
    return ZoneInfo(get_settings().timezone)


def periodo_utc(inicio: date, fim: date) -> tuple[datetime, datetime]:
    """Converte um período de datas locais [inicio, fim] em intervalo UTC semiaberto."""
    tz = fuso()
    ini = datetime.combine(inicio, time.min, tz).astimezone(UTC)
    end = datetime.combine(fim + timedelta(days=1), time.min, tz).astimezone(UTC)
    return ini, end
