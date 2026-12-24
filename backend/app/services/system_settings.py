"""Ajustes globales de la simulación, editables por un administrador."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import SystemSetting
from app.schemas.system import SimulationSettings


def load_settings(db: Session) -> SimulationSettings:
    names = SimulationSettings.model_fields.keys()
    rows = db.execute(
        select(SystemSetting.setting_name, SystemSetting.setting_value).where(
            SystemSetting.setting_name.in_(names)
        )
    )
    return SimulationSettings.model_validate({name: value for name, value in rows}, strict=False)


def save_settings(db: Session, values: SimulationSettings) -> None:
    existing = {s.setting_name: s for s in db.scalars(select(SystemSetting))}
    for name, value in values.model_dump(mode="json").items():
        if name in existing:
            existing[name].setting_value = str(value)
        else:
            db.add(SystemSetting(setting_name=name, setting_value=str(value)))
