"""Szcenárió-konfiguráció: dataklasszok + YAML/JSON betöltés."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class CrashConfig:
    """A krízis (esés) célparaméterei."""

    drop_pct: float          # csúcstól mélypontig esés százalékban (pl. 40)
    horizon_days: int        # ennyi kereskedési nap alatt következik be az esés


@dataclass
class RecoveryConfig:
    """A visszaépülés célparaméterei."""

    days: int                # mélyponttól az eredeti árszint visszaszerzéséig


@dataclass
class PhasesConfig:
    """A teljes pálya fázisainak hossza és a krízis/visszaépülés célok."""

    pre_crash_days: int
    crash: CrashConfig
    recovery: RecoveryConfig
    post_recovery_days: int


@dataclass
class CalibrationConfig:
    lookback_years: int = 5


@dataclass
class JumpsConfig:
    enforce_exact: bool = True   # True => mélyponton/visszaépülés végén pontos cél
    bg_intensity: float = 0.05   # háttér Poisson ugrás-ráta (realizmus)
    bg_jump_sigma: float = 0.02  # háttér ugrások log-méretének szórása


@dataclass
class Scenario:
    """Teljes szcenárió-leírás."""

    ticker: str
    phases: PhasesConfig
    start_price: float | None = None   # None => legutóbbi valós záróár
    seed: int = 42
    start_date: str | None = None      # None => mai naptól indul a pálya
    calibration: CalibrationConfig = field(default_factory=CalibrationConfig)
    jumps: JumpsConfig = field(default_factory=JumpsConfig)

    @property
    def total_days(self) -> int:
        return (
            self.phases.pre_crash_days
            + self.phases.crash.horizon_days
            + self.phases.recovery.days
            + self.phases.post_recovery_days
        )


def _load_raw(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        return json.loads(text)
    return yaml.safe_load(text)


def load_scenario(path: str | Path) -> Scenario:
    """Szcenárió betöltése YAML (.yaml/.yml) vagy JSON (.json) fájlból."""

    raw = _load_raw(path)

    phases_raw = raw["phases"]
    crash = CrashConfig(**phases_raw["crash"])
    recovery = RecoveryConfig(**phases_raw["recovery"])
    phases = PhasesConfig(
        pre_crash_days=phases_raw["pre_crash_days"],
        crash=crash,
        recovery=recovery,
        post_recovery_days=phases_raw["post_recovery_days"],
    )

    calibration = CalibrationConfig(**raw.get("calibration", {}))
    jumps = JumpsConfig(**raw.get("jumps", {}))

    return Scenario(
        ticker=raw["ticker"],
        phases=phases,
        start_price=raw.get("start_price"),
        seed=raw.get("seed", 42),
        start_date=raw.get("start_date"),
        calibration=calibration,
        jumps=jumps,
    )
