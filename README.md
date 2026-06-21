# DbCreator — szintetikus tőzsdei krízis-adatbázis generátor

Valós Yahoo Finance adatokból kalibrált **jump-diffusion** modellel állít elő
szintetikus napi árfolyam-idősorokat (OHLCV), amelyekkel tőzsdei válságok
szimulálhatók. Beállítható az esés mértéke és időtávja (pl. 40% 3 nap alatt),
valamint a mélyponttól az eredeti árszint visszaszerzéséig tartó idő.

A kezdő árat és a volatilitást valós adatból (alapból **SPY**) kalibráljuk.

## Használat

```bash
uv run main.py --scenario scenarios/spy_crash_40_3d.yaml --out out/spy_40_3d.csv
```

- `--scenario`: YAML vagy JSON szcenárió fájl (lásd `scenarios/`).
- `--out`: kimeneti CSV (alapból `out/<szcenárió-név>.csv`).

A kimenet **egyetlen folytonos idősor**: a krízis előtti (`pre_crash`) szakasz a
Yahoo Finance **valós** adata (valós napok + valós OHLCV), majd erre
folytatólagosan épül a generált `crash` / `recovery` / `post_recovery` szakasz
(a valós utolsó záróárból indulva, a valós átlagos forgalomra kalibrált volume-mal).

A kimenet egy pandas DataFrame-ből mentett CSV, oszlopok:
`date, close_price, max_price, min_price, open_price, volume, id, uic`
— ahol `id` a sorszám (0-tól), `uic` pedig a termék neve (pl. `SPY`).
A `pre_crash_days` annyi **valós** kereskedési napot jelent, amennyi a krízis elé kerül.

## Grafikonok

Generálás közben rögtön rajzolható grafikon (záróár fázis-sávokkal + volume):

```bash
# PNG mentése (alapból out/<szcenárió-név>.png)
uv run main.py --scenario scenarios/spy_crash_40_3d.yaml --plot

# interaktív ablak
uv run main.py --scenario scenarios/spy_crash_40_3d.yaml --show
```

Egy meglévő CSV-ből is megnézhető:

```bash
uv run python -m dbcreator.plot out/spy_crash_40_3d.csv          # ablakban
uv run python -m dbcreator.plot out/spy_crash_40_3d.csv --save chart.png
```

## Szcenárió fájl

```yaml
ticker: SPY
start_price: null        # null => legutóbbi valós záróár
seed: 42
calibration:
  lookback_years: 5
phases:
  pre_crash_days: 30
  crash:
    drop_pct: 40         # csúcstól mélypontig esés (%)
    horizon_days: 3      # ennyi keresk. nap alatt
  recovery:
    days: 60             # mélyponttól az eredeti árszintig
  post_recovery_days: 30
jumps:
  enforce_exact: true    # true => mélyponton pontosan a cél drop_pct
  bg_intensity: 0.05     # háttér Poisson ugrás-ráta
  bg_jump_sigma: 0.02
```

## Felépítés

- `dbcreator/data.py` — Yahoo Finance letöltés + kalibráció (s0, drift, volatilitás).
- `dbcreator/scenario.py` — szcenárió dataklasszok + YAML/JSON betöltés.
- `dbcreator/generator.py` — jump-diffusion pálya (pre-crash / crash / recovery / post).
- `dbcreator/output.py` — OHLCV DataFrame, CSV mentés, realizált metrikák.
- `dbcreator/plot.py` — grafikonok (záróár fázis-sávokkal + volume).
- `main.py` — CLI belépő.
