"""Szintetikus tőzsdei krízis-adatbázis generátor.

Valós Yahoo Finance adatokból kalibrált jump-diffusion modellel állít elő
szintetikus árfolyam-idősorokat, amelyekkel tőzsdei válságok szimulálhatók.
"""

from dbcreator.data import Calibration, calibrate, fetch_history
from dbcreator.generator import GeneratedPath, generate
from dbcreator.output import realized_metrics, save_csv, to_dataframe
from dbcreator.scenario import Scenario, load_scenario

__all__ = [
    "Calibration",
    "calibrate",
    "fetch_history",
    "GeneratedPath",
    "generate",
    "realized_metrics",
    "save_csv",
    "to_dataframe",
    "Scenario",
    "load_scenario",
]
