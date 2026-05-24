# Layout de paginas del dashboard

## Pagina 1: Resumen Ejecutivo

Visuales:
- Tarjetas KPI: `Total Importaciones USD`, `Promedio Opportunity Score`, `Mercados Activos`, `Productos HS6 Activos`.
- Linea temporal: importaciones por anio.
- Barras horizontales: Top 10 mercados por score.
- Tabla corta: Top 20 oportunidades con semaforo.

Filtros:
- Anio
- HS6
- Pais
- Cluster

## Pagina 2: Mercados Potenciales

Visuales:
- Scatter burbuja: X = crecimiento 3Y, Y = score, tamano = importaciones.
- Matriz: pais x HS6 con `opportunity_score`.
- Barra apilada: clusters por region/pais.

## Pagina 3: Aranceles y Competitividad

Visuales:
- Barras comparativas: `tariff_mfn` vs `tariff_pref_ecuador`.
- Heatmap: ventaja arancelaria por mercado y producto.
- Tabla de oportunidades por barrera arancelaria.

## Pagina 4: Oferta Ecuador vs Demanda Global

Visuales:
- Combo chart: `oferta_ec_tm` vs `import_value_usd` por HS6.
- Indicador de brecha demanda-oferta.
- TreeMap de peso relativo por HS6.

## Pagina 5: Clusters y Nichos Emergentes

Visuales:
- Scatter PCA (pc1 vs pc2) coloreado por cluster.
- Tabla de outliers DBSCAN (cluster = -1).
- Descomposicion por pais/hs6/anio para explorar nichos.
