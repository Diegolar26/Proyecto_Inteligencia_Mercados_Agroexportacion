# BACI setup e integracion

## 1) Coloca los archivos BACI

Ubica los archivos en:

`data/raw/baci/`

Soporta:
- CSV extraidos (`BACI_HS17_Y2021_*.csv`, etc.)
- ZIP con los CSV dentro

Tambien coloca el archivo de codigos de pais de BACI (por ejemplo `country_codes_*.csv`) dentro de `data/raw/baci/` para mapear a ISO3.

## 2) Ejecuta transformacion BACI -> tabla trade del pipeline

```bash
py -3 -m src.baci_ingest \
  --baci-root data/raw/baci \
  --hs-revision 17 \
  --start-year 2021 \
  --end-year 2024 \
  --hs6 080390 080440 180100 090111 100610 \
  --value-unit-output usd \
  --output-flows data/raw/baci_filtered_flows.csv \
  --output-trade data/wits/wits_trade.csv \
  --log-level INFO
```

## 3) Resultado

Se generan:
- `data/raw/baci_filtered_flows.csv` (bilateral filtrado)
- `data/wits/wits_trade.csv` (formato compatible con pipeline)

Columnas de salida del trade:
- `year`
- `reporter_iso3`
- `partner_iso3`
- `hs6`
- `import_value_usd`
- `export_value_usd`
- `ecuador_share`

## 4) Nota de unidad monetaria

En BACI, `v` esta en miles de USD corrientes.
- Si usas `--value-unit-output usd`, el script multiplica por 1000.
- Si usas `thousand_usd`, conserva la escala original.

## 5) Continuar pipeline

Despues de generar `data/wits/wits_trade.csv`, ejecuta el flujo habitual:
- notebook 01 (ingesta)
- notebook 02 (modelado)
- notebook 03 (dataset dashboard)

## BACI y aranceles (importante)

BACI no contiene aranceles observados. Para ejecutar un modo 100% sin WITS, el proyecto genera un archivo proxy de aranceles con:
- `tariff_mfn = 0.0`
- `tariff_pref_ecuador = 0.0`

Esto preserva compatibilidad técnica del pipeline, pero no debe interpretarse como arancel real.
