# app/engine/analyzers/house_system_router.py
from __future__ import annotations

from typing import Literal, Optional, Dict, Any, List
from pydantic import BaseModel, Field

CRITICAL_LATITUDE: float = 60.0

AUTO_SWITCH_REASON: str = (
    "Широта рождения превышает 60°. Для сохранения психологической точности "
    "система домов автоматически переключена на Полнознаковую (Whole Sign)."
)

SYSTEM_NAMES: Dict[str, str] = {
    "P": "Placidus",
    "R": "Regiomontanus",
    "W": "Whole Sign",
    "E": "Equal",
}


class HouseSystemConfig(BaseModel):
    house_system_code: Literal['P', 'R', 'W', 'E']
    system_name: str
    is_auto_switched: bool
    reason: str | None = None


class UserChartData(BaseModel):
    house_system_used: str = Field(
        ..., 
        description="Название использованной системы домов ('Placidus', 'Regiomontanus', 'Whole Sign' или 'Equal')"
    )
    is_system_auto_switched: bool = Field(
        ..., 
        description="Флаг принудительного переключения системы домов из-за экстремальной широты"
    )
    house_system_reason: Optional[str] = Field(
        default=None, 
        description="Пояснение для пользователя/фронтенда при автоматическом переключении"
    )
    house_system_code: Optional[Literal['P', 'R', 'W', 'E']] = Field(
        default='P', 
        description="Однобуквенный код системы домов ('P', 'R', 'W' или 'E')"
    )
    meta: Optional[Dict[str, Any]] = None
    planets: Optional[List[Dict[str, Any]]] = None
    houses: Optional[List[Dict[str, Any]]] = None
    aspects: Optional[List[Dict[str, Any]]] = None

    model_config = {
        "extra": "allow",
        "from_attributes": True
    }


class HouseSystemRouter:
    CRITICAL_LATITUDE: float = CRITICAL_LATITUDE
    REASON_TEXT: str = AUTO_SWITCH_REASON

    @classmethod
    def normalize_preferred(cls, preferred_system: str | None) -> Literal['P', 'R', 'W', 'E']:
        if not preferred_system:
            return 'P'
        norm = str(preferred_system).strip().upper()
        if norm.startswith('W') or norm == 'WHOLE SIGN' or norm == 'WHOLE_SIGN':
            return 'W'
        if norm == 'E' or norm == 'A' or norm.startswith('EQUAL'):
            return 'E'
        if norm == 'R' or norm.startswith('REGIO'):
            return 'R'
        return 'P'

    @classmethod
    def determine_house_system(
        cls, 
        latitude: float, 
        preferred_system: str = 'P'
    ) -> HouseSystemConfig:
        try:
            lat_val = float(latitude)
        except (ValueError, TypeError):
            lat_val = 0.0

        pref_code = cls.normalize_preferred(preferred_system)
        is_polar_or_subpolar = abs(lat_val) >= cls.CRITICAL_LATITUDE

        if is_polar_or_subpolar:
            if pref_code == 'E':
                return HouseSystemConfig(
                    house_system_code='E',
                    system_name=SYSTEM_NAMES['E'],
                    is_auto_switched=False,
                    reason=None,
                )
            is_switched = (pref_code != 'W')
            return HouseSystemConfig(
                house_system_code='W',
                system_name=SYSTEM_NAMES['W'],
                is_auto_switched=is_switched,
                reason=cls.REASON_TEXT if is_switched else None
            )

        chosen_code: Literal['P', 'R', 'W', 'E'] = pref_code
        return HouseSystemConfig(
            house_system_code=chosen_code,
            system_name=SYSTEM_NAMES.get(chosen_code, "Placidus"),
            is_auto_switched=False,
            reason=None
        )


def determine_house_system(latitude: float, preferred_system: str = 'P') -> HouseSystemConfig:
    return HouseSystemRouter.determine_house_system(latitude, preferred_system)

