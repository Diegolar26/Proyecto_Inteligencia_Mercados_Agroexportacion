# Power Query M (carga y transformacion)

## 1) Parametro de ruta

Crear parametro en Power BI:
- Nombre: `pProjectRoot`
- Tipo: Texto
- Valor:
`C:\Users\Diego Larrea\OneDrive\Desktop\Proyecto_Inteligencia_Mercados_Agroexportacion`

## 2) Fact table

```powerquery
let
    Source = Csv.Document(
        File.Contents(pProjectRoot & "\outputs\dashboard_market_product.csv"),
        [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]
    ),
    Promote = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Types = Table.TransformColumnTypes(Promote, {
        {"year", Int64.Type},
        {"partner_iso3", type text},
        {"hs6", type text},
        {"cluster_kmeans", Int64.Type},
        {"cluster_dbscan", Int64.Type},
        {"cluster_hier", Int64.Type},
        {"import_value_usd", type number},
        {"import_growth_3y", type number},
        {"ecuador_share", type number},
        {"tariff_mfn", type number},
        {"tariff_pref_ecuador", type number},
        {"tariff_advantage", type number},
        {"oferta_ec_tm", type number},
        {"hhi_importadores_hs6", type number},
        {"opportunity_score", type number}
    })
in
    Types
```

Renombrar consulta a: `FactMarketProduct`.

## 3) DimDate

```powerquery
let
    Source = FactMarketProduct,
    Keep = Table.Distinct(Table.SelectColumns(Source, {"year"})),
    AddLabel = Table.AddColumn(Keep, "year_label", each Text.From([year]), type text)
in
    AddLabel
```

## 4) DimCountry

```powerquery
let
    Source = FactMarketProduct,
    Keep = Table.Distinct(Table.SelectColumns(Source, {"partner_iso3"}))
in
    Keep
```

## 5) DimProduct

```powerquery
let
    Source = FactMarketProduct,
    Keep = Table.Distinct(Table.SelectColumns(Source, {"hs6"}))
in
    Keep
```

## 6) DimCluster

```powerquery
let
    Source = FactMarketProduct,
    Keep = Table.Distinct(Table.SelectColumns(Source, {"cluster_kmeans"})),
    AddLabel = Table.AddColumn(Keep, "cluster_label", each "Cluster " & Text.From([cluster_kmeans]), type text),
    AddPriority = Table.AddColumn(AddLabel, "cluster_priority", each null, type number)
in
    AddPriority
```

## 7) Tabla ranking (opcional)

```powerquery
let
    Source = Csv.Document(
        File.Contents(pProjectRoot & "\outputs\ranking_oportunidades_exportacion.csv"),
        [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]
    ),
    Promote = Table.PromoteHeaders(Source, [PromoteAllScalars=true])
in
    Promote
```

## 8) Catalogos de descripcion (recomendado)

`DimCountry` con nombres:

```powerquery
let
    Source = Csv.Document(
        File.Contents(pProjectRoot & "\data\templates\dim_country_iso3.csv"),
        [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]
    ),
    Promote = Table.PromoteHeaders(Source, [PromoteAllScalars=true])
in
    Promote
```

`DimProduct` con descripcion HS:

```powerquery
let
    Source = Csv.Document(
        File.Contents(pProjectRoot & "\data\templates\dim_product_hs6.csv"),
        [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]
    ),
    Promote = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Types = Table.TransformColumnTypes(Promote, {{"hs6", type text}})
in
    Types
```
