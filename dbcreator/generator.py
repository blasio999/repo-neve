"""Jump-diffusion alapú szintetikus árfolyam-pálya generálása.

A pálya négy fázisból áll: nyugodt (pre-crash) -> összeomlás (crash) ->
visszaépülés (recovery) -> nyugodt (post-recovery). A diffúziós zaj a valós
adatból kalibrált volatilitásból jön, a krízis-célokat (esés mértéke/időtávja,
visszaépülési idő) célzott drift + opcionális pontos rászabás biztosítja.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from dbcreator.data import Calibration
from dbcreator.scenario import Scenario


@dataclass
class GeneratedPath:
    """A generálás eredménye: napi záróárak és fázis-címkék."""

    closes: np.ndarray       # a generált (szintetikus) szakasz napi záróárai
    phases: list[str]        # fázis-címke a generált szakasz minden napjához
    p_ref: float             # referencia ár (a valós pre-crash utolsó záróára = s0)
    trough: float            # a mélypont ára (a crash fázis vége)
    calibration: Calibration
    scenario: Scenario


def _phase_log_returns(
    rng: np.random.Generator,
    n: int,
    drift_day: float,
    sigma: float,
    bg_intensity: float,
    bg_jump_sigma: float,
    target_sum: float | None = None,
) -> np.ndarray:
    """Egy fázis napi log-hozamai: drift + diffúzió + Poisson ugrások.

    Ha `target_sum` meg van adva, a hozamokat egyenletes eltolással pontosan
    erre az összegre igazítjuk (a zaj alakját megtartva) -> enforce_exact.
    """

    if n <= 0:
        return np.zeros(0)

    diffusion = sigma * rng.standard_normal(n)

    # Merton-típusú háttér ugrások: naponként Poisson(bg_intensity) darab.
    n_jumps = rng.poisson(bg_intensity, size=n)
    jumps = np.array(
        [
            rng.normal(0.0, bg_jump_sigma, size=k).sum() if k > 0 else 0.0
            for k in n_jumps
        ]
    )

    returns = drift_day + diffusion + jumps

    if target_sum is not None:
        returns += (target_sum - returns.sum()) / n

    return returns


def generate(scenario: Scenario, calib: Calibration) -> GeneratedPath:
    """Szintetikus pálya előállítása a szcenárió és a kalibráció alapján."""

    rng = np.random.default_rng(scenario.seed)
    ph = scenario.phases
    jc = scenario.jumps

    mu = calib.mu_daily
    sigma = calib.sigma_daily
    # GBM Itô-korrekció a nyugodt fázisokhoz.
    calm_drift = mu - 0.5 * sigma**2

    # A pre-crash szakasz valós historikus adat (az output állítja össze), így a
    # generálás a krízissel indul, a valós utolsó záróárat (s0 = P_ref) folytatva.

    # --- Crash: célzott esés ---
    # Cél log-elmozdulás a referencia árhoz képest (negatív).
    target_drop_log = np.log(1.0 - ph.crash.drop_pct / 100.0)
    crash_drift = target_drop_log / ph.crash.horizon_days
    crash = _phase_log_returns(
        rng,
        ph.crash.horizon_days,
        crash_drift,
        sigma,
        jc.bg_intensity,
        jc.bg_jump_sigma,
        target_sum=target_drop_log if jc.enforce_exact else None,
    )

    # --- Recovery: vissza a referencia árszintre ---
    # A mélypontból (= -target_drop_log a referencia alatt) vissza 0-ra.
    recovery_target_log = -target_drop_log  # pozitív
    recovery_drift = recovery_target_log / ph.recovery.days
    recovery = _phase_log_returns(
        rng,
        ph.recovery.days,
        recovery_drift,
        sigma,
        jc.bg_intensity,
        jc.bg_jump_sigma,
        target_sum=recovery_target_log if jc.enforce_exact else None,
    )

    # --- Post-recovery: nyugodt GBM ---
    post = _phase_log_returns(
        rng, ph.post_recovery_days, calm_drift, sigma, jc.bg_intensity, jc.bg_jump_sigma
    )

    # Záróárak felépítése a valós utolsó záróárból (s0 = P_ref) folytatva.
    # Az első sor már a crash első napja (s0 maga a valós pre-crash utolsó sora).
    all_returns = np.concatenate([crash, recovery, post])
    log_prices = np.log(calib.s0) + np.cumsum(all_returns)
    closes = np.exp(log_prices)

    # Fázis-címkék a generált (szintetikus) szakaszhoz.
    phases = (
        ["crash"] * ph.crash.horizon_days
        + ["recovery"] * ph.recovery.days
        + ["post_recovery"] * ph.post_recovery_days
    )

    p_ref = float(calib.s0)
    trough = float(closes[: ph.crash.horizon_days].min())

    return GeneratedPath(
        closes=closes,
        phases=phases,
        p_ref=p_ref,
        trough=trough,
        calibration=calib,
        scenario=scenario,
    )
