# Medidas DAX sugeridas

Crear una tabla vacia llamada `Measures` y pegar estas medidas.

```DAX
Total Importaciones USD = SUM(FactMarketProduct[import_value_usd])

Total Oferta EC TM = SUM(FactMarketProduct[oferta_ec_tm])

Promedio Opportunity Score = AVERAGE(FactMarketProduct[opportunity_score])

Promedio Arancel MFN = AVERAGE(FactMarketProduct[tariff_mfn])

Promedio Arancel Preferencial EC = AVERAGE(FactMarketProduct[tariff_pref_ecuador])

Ventaja Arancelaria Promedio = AVERAGE(FactMarketProduct[tariff_advantage])

Promedio Participacion Ecuador = AVERAGE(FactMarketProduct[ecuador_share])

Promedio Growth 3Y = AVERAGE(FactMarketProduct[import_growth_3y])

Mercados Activos = DISTINCTCOUNT(FactMarketProduct[partner_iso3])

Productos HS6 Activos = DISTINCTCOUNT(FactMarketProduct[hs6])

Importaciones Año Anterior =
CALCULATE(
    [Total Importaciones USD],
    FILTER(ALL(DimDate[year]), DimDate[year] = MAX(DimDate[year]) - 1)
)

Crecimiento YoY Importaciones % =
DIVIDE(
    [Total Importaciones USD] - [Importaciones Año Anterior],
    [Importaciones Año Anterior]
)

Score Oportunidad Max = MAX(FactMarketProduct[opportunity_score])

Score Oportunidad Min = MIN(FactMarketProduct[opportunity_score])

Indice de Concentracion Promedio = AVERAGE(FactMarketProduct[hhi_importadores_hs6])

Ranking Mercado-Producto =
RANKX(
    ALLSELECTED(FactMarketProduct[partner_iso3], FactMarketProduct[hs6]),
    [Promedio Opportunity Score],
    ,
    DESC,
    DENSE
)

Flag Oportunidad Alta =
VAR score = [Promedio Opportunity Score]
VAR growth = [Promedio Growth 3Y]
VAR arancel = [Ventaja Arancelaria Promedio]
RETURN IF(score >= 0.8 && growth > 0 && arancel > 0, 1, 0)

Semaforo Oportunidad =
VAR score = [Promedio Opportunity Score]
RETURN
SWITCH(
    TRUE(),
    score >= 0.8, "Alta",
    score >= 0.4, "Media",
    "Baja"
)

Brecha Demanda-Oferta (proxy) =
[Total Importaciones USD] - [Total Oferta EC TM]

Top N Filtro =
VAR rankValue = [Ranking Mercado-Producto]
RETURN IF(rankValue <= 20, 1, 0)
```

## Formato recomendado

- `Total Importaciones USD`: moneda USD, 0 decimales.
- `Crecimiento YoY Importaciones %`: porcentaje, 2 decimales.
- `Promedio Opportunity Score`: decimal, 3 decimales.
- `Ventaja Arancelaria Promedio`: porcentaje, 2 decimales.
