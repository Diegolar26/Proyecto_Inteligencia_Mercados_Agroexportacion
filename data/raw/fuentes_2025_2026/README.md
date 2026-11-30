# Fuentes 2025–2026

Datos nuevos para ampliar el análisis más allá de 2021–2024. **Ningún script del modelo (`src/`) los usa todavía.** Se integran después de terminar la corrección del modelo.

Descargado el 30 de noviembre de 2026.

## `inec_espac_2025/`

- Fuente: INEC, Encuesta de Superficie y Producción Agropecuaria Continua (ESPAC) 2025.
- Página: https://www.ecuadorencifras.gob.ec/estadisticas-agropecuarias-2/
- `tabulados_csv/`: los mismos tabulados que ya usa `src/etl_inec.py` para 2021–2024 (T2 cultivos permanentes, T6 transitorios, etc.). Separador `;`, codificación latin-1, miles con punto.
- `Series_historicas_2014-2025_15-5-26.xlsx`: serie histórica oficial 2014–2025.
- Licencia: CC BY 4.0, citar a INEC.
- Para incluirlo en el ETL basta añadir `2025: <ruta a tabulados_csv>` en `INEC_DIRS` de `src/config.py`.
- Nota: 2025 sí trae banano (T2). El hueco de banano 2024 no se resuelve con estos archivos.

## `eurostat/eurostat_comext_monthly_2023_2026.csv`

- Fuente: Eurostat Comext, dataset DS-045409 (actualizado el 13-nov-2026). Abierto, sin registro.
- Cobertura: 27 países de la UE como importadores, 5 HS6 del proyecto, mensual de 2023-01 a **2026-09**.
- `partner = EC`: importaciones desde Ecuador. `partner = WORLD`: importaciones totales (tamaño del mercado).
- Columnas: `reporter_eu2` (código de 2 letras de Eurostat; Grecia es `GR`), `partner`, `hs6`, `period`, `year`, `month`, `value_eur`, `quantity_100kg`.
- Valores en **euros**, no en dólares, y declarados por el importador (BACI concilia importador y exportador). No mezclar directamente con BACI sin convertir moneda y medir la diferencia en 2023–2024, que están en ambas.
- Se regenera con `python scripts/descargar_eurostat_comext.py <salida.csv>`.

## Cómo usar los años parciales

- **2025** está completo (12 meses): usarlo como año de validación fuera de muestra.
- **2026** tiene 9 meses: compararlo solo contra enero–septiembre de 2025 (crecimiento acumulado del año), no como un año más del panel.

## Pendiente

- **EE. UU.**: la API del Census ahora pide una clave gratuita (https://api.census.gov/data/key_signup.html). Alternativa: USITC DataWeb con cuenta gratuita.
