# Power BI

**Dashboard actual:** `powerbi/dashboard/Agroexportacion.pbip`. Instrucciones en
[`GUIA_DASHBOARD.md`](GUIA_DASHBOARD.md). Los datos están en `powerbi/datos/`.

Los archivos de abajo son el kit original (antes de corregir el modelo). Se dejan como referencia:
usan `opportunity_score` y aranceles que hoy se sabe que no aportan (ver `docs/PREDICTIVE_APPROACH.md`).

---

# Dashboard Power BI - Inteligencia de Mercados Agroexportacion

Este paquete deja listo el diseno de un dashboard gerencial para identificar oportunidades de exportacion por mercado y producto HS6.

## Archivos del kit

- `modelo_estrella.md`: esquema de tablas y relaciones.
- `dax_measures.md`: medidas DAX listas para copiar.
- `power_query_m.md`: consultas M para cargar CSV y construir dimensiones.
- `layout_paginas.md`: diseno sugerido de paginas y visuales.
- `theme_agroexportacion.json`: tema visual profesional.
- `checklist_implementacion.md`: pasos de armado en Power BI Desktop.

## Insumos esperados

1. `outputs/dashboard_market_product.csv`
2. `outputs/dashboard_summary_country.csv`
3. `outputs/dashboard_summary_hs6.csv`
4. Opcional: `outputs/ranking_oportunidades_exportacion.csv`

## Flujo recomendado

1. Ejecutar notebooks `01 -> 02 -> 03`.
2. Abrir Power BI Desktop y cargar datos usando el script M incluido.
3. Crear modelo estrella y relaciones.
4. Pegar medidas DAX.
5. Aplicar tema JSON y construir las paginas.

## Nota

Si aun no tienes `dataset_clustered.csv`, ejecuta primero:

- `notebooks/01_ingesta_limpieza.ipynb`
- `notebooks/02_modelado_clusters.ipynb`
- `notebooks/03_dashboard_dataset.ipynb`
