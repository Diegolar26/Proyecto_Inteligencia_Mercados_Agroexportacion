# Exportaciones del Banco Central del Ecuador por subpartida

En esta carpeta va el archivo (`.csv` o `.xlsx`) con las exportaciones del BCE por **subpartida NANDINA de 10 dígitos y país de destino**. `src/build_mapa_productos.py` lee todos los archivos de la carpeta. Los cultivos que tienen subpartidas en `data/templates/correspondencia_espac_nandina.csv` usan estos datos en el mapa mundial, en lugar de BACI.

## Columnas que se reconocen

Los nombres no tienen que ser exactos: se ignoran mayúsculas y tildes, y basta con que el nombre de la columna contenga la palabra clave.

| Dato | Nombres aceptados | Notas |
|---|---|---|
| Año | `AÑO`, `ANIO`, `PERIODO`, `FECHA` | Se toma el primer año de 4 dígitos (2024, 2024-03, etc.) |
| Subpartida | `SUBPARTIDA`, `COD_SUBPARTIDA`, `NANDINA`, `CODIGO` | Con o sin puntos (`0810.90.10.20` o `0810901020`) |
| País de destino | `PAIS DESTINO`, `PAIS`, `DESTINO` | Nombre en español; se traduce a ISO3. Los que no se reconocen salen en la tabla pero no en el mapa |
| Valor FOB | `FOB`, `VALOR FOB`, `FOB_USD` | En USD. Si el nombre dice "miles", se multiplica por 1.000 |
| Peso (opcional) | `TONELADAS`, `TM`, `PESO NETO`, `KG` | Si el nombre dice kg o kilos, se divide por 1.000 |

Se aceptan números con formato español (`1.234,56`) o inglés (`1,234.56`). Cada fila es una combinación de año, subpartida y país; si hay meses, se suman solos.

## Fuente

Banco Central del Ecuador, estadísticas de comercio exterior por subpartida (bce.fin.ec). Este sitio no fue accesible desde el entorno de Claude: la descarga se hace a mano.

**Ojo con las versiones de la NANDINA:** las subpartidas de `correspondencia_espac_nandina.csv` son las del arancel vigente. Si bajas años viejos y un código no aparece, puede que la subpartida haya tenido otro número en una versión anterior.
