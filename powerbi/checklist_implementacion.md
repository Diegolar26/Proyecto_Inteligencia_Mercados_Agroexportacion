# Checklist de implementacion en Power BI

1. Ejecutar notebooks `01`, `02`, `03` para generar CSV en `outputs/`.
2. Abrir Power BI Desktop.
3. Importar `theme_agroexportacion.json`.
4. Crear parametro `pProjectRoot`.
5. Cargar `FactMarketProduct` con script M.
6. Crear `DimDate`, `DimCountry`, `DimProduct`, `DimCluster`.
7. Definir relaciones del modelo estrella.
8. Crear tabla `Measures` y pegar medidas DAX.
9. Configurar formatos (USD, porcentaje, decimales).
10. Construir paginas segun `layout_paginas.md`.
11. Validar filtros cruzados y consistencia de KPIs.
12. Publicar en Power BI Service y programar refresco.

## Validacion minima

- El KPI `Total Importaciones USD` cambia correctamente por anio.
- El ranking cambia al filtrar por HS6.
- `Semaforo Oportunidad` refleja score alto/medio/bajo.
- Las relaciones no generan duplicidad de registros.
