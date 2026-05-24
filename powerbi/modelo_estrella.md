# Modelo Estrella (Power BI)

## Tabla de hechos

`FactMarketProduct`

Campos clave:
- `year`
- `partner_iso3`
- `hs6`

Métricas base:
- `import_value_usd`
- `import_growth_3y`
- `ecuador_share`
- `tariff_mfn`
- `tariff_pref_ecuador`
- `tariff_advantage`
- `oferta_ec_tm`
- `hhi_importadores_hs6`
- `opportunity_score`
- `cluster_kmeans`
- `cluster_dbscan`
- `cluster_hier`

## Dimensiones

`DimDate`
- `year`

`DimCountry`
- `partner_iso3`
- `country_name` (agregar catalogo ISO3)
- `region` (opcional)

`DimProduct`
- `hs6`
- `hs6_desc` (agregar catalogo HS)
- `sector` (opcional)

`DimCluster`
- `cluster_kmeans`
- `cluster_label`
- `cluster_priority`

## Relaciones

- `FactMarketProduct[year]` -> `DimDate[year]` (Many to One)
- `FactMarketProduct[partner_iso3]` -> `DimCountry[partner_iso3]` (Many to One)
- `FactMarketProduct[hs6]` -> `DimProduct[hs6]` (Many to One)
- `FactMarketProduct[cluster_kmeans]` -> `DimCluster[cluster_kmeans]` (Many to One)

Dirección de filtro: Simple (desde dimension hacia fact).

## Buenas practicas

- Ocultar columnas tecnicas no usadas en visuales.
- Definir formato de moneda USD para valores monetarios.
- Crear una tabla de medidas separada: `Measures`.
- Desactivar Auto Date/Time de Power BI para evitar jerarquias duplicadas.
