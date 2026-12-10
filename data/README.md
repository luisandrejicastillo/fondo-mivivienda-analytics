# Datos de entrada y fixtures

## COMPLETA

`data/raw/` incluye siete CSV históricos de Fondo MIVIVIENDA y el catálogo `Lista_Ubigeos_INEI.csv`. Los archivos de créditos conservan sus formatos de fecha y número. [Huellas SHA-256 de los ocho archivos](SHA256SUMS)

| Archivo | Contenido | Delimitador | Filas físicas sin cabecera | Filas vacías | Filas con datos |
|---|---|---|---:|---:|---:|
| `Data_NCMV_2018.csv` | Colocaciones NCMV de 2018 | Coma | 9 144 | 0 | 9 144 |
| `Data_NCMV_2019.csv` | Colocaciones NCMV de 2019 | Coma | 12 224 | 0 | 12 224 |
| `Data_NCMV_2020.csv` | Colocaciones NCMV de 2020 | Coma | 8 362 | 0 | 8 362 |
| `Data_NCMV_2021.csv` | Colocaciones NCMV de 2021 | Coma | 12 871 | 0 | 12 871 |
| `Data_NCMV_2022.csv` | Colocaciones NCMV de 2022 | Coma | 13 507 | 0 | 13 507 |
| `Data_NCMV_2023.csv` | Colocaciones NCMV de 2023 | Punto y coma | 13 507 | 2 026 | 11 481 |
| `Data_NCMV_2024.csv` | Colocaciones NCMV de 2024 | Punto y coma | 13 507 | 4 160 | 9 347 |
| **Subtotal créditos** | | | **83 122** | **6 186** | **76 936** |
| `Lista_Ubigeos_INEI.csv` | Maestro de códigos UBIGEO | Punto y coma | 1 892 | 0 | 1 892 |

Los CSV de créditos tienen 14 columnas con fechas de desembolso y corte, producto, departamento, provincia, distrito, UBIGEO, institución financiera y tipo, monto del crédito, cuota inicial, plazo, tasa y valor de vivienda.

Silver usa los 1 892 códigos únicos de `Lista_Ubigeos_INEI.csv` para homologar departamento, provincia y distrito. El maestro tiene su propio flujo. Los recuentos de colocaciones de la primera ingesta excluyen ese maestro.

### Recuentos de la primera ingesta

| Capa | Resultado | Qué cuenta |
|---|---:|---|
| Bronze consolidada | 83 122 | Filas físicas de créditos que conserva la lectura, incluidas 6 186 filas con todos los campos vacíos en los CSV de 2023 y 2024. |
| Silver | 76 936 | Registros de crédito válidos después de descartar las filas vacías y aplicar las transformaciones. |
| Gold | 76 936 | Registros de negocio en la tabla de hechos de créditos. Las dimensiones se cuentan por separado. |

[Verificación de la primera ingesta](../docs/EXECUTION.md#ejecutar-y-validar-medallion)

### Validación del lote

Valida el lote completo antes de cargarlo al Volume.

```powershell
uv run --locked --no-dev python -B scripts/validar_datos_historicos.py
```

El validador comprueba la presencia, el formato y el SHA-256 de los ocho CSV contra el manifiesto. La DEMO usa su propio fixture sintético.

Carga los ocho CSV en `incoming` del Volume de entrada. SETUP asigna las rutas canónicas `creditos_comma`, `creditos_semicolon` y `ubigeo`. Bronze lee esos tres flujos con checkpoints independientes. [Carga e ingesta inicial](../docs/EXECUTION.md#2-primera-ingesta-completa) · [Arquitectura](../docs/ARCHITECTURE.md)

### Procedencia y licencias

- **CSV históricos de créditos.** Fondo MIVIVIENDA S.A., *Colocaciones de los Créditos Mivivienda*, 2018–2024, publicado en el Portal Nacional de Datos Abiertos del Perú. Los metadatos oficiales indican Open Data Commons Attribution License. Los recursos de 2019 a 2024 coinciden por SHA-256 con las copias de este repositorio. La copia de 2018 tiene una huella distinta. Sus 9 144 filas coinciden al comparar como números los importes y la tasa, que tienen una representación textual diferente. [Conjunto oficial](https://www.datosabiertos.gob.pe/dataset/colocaciones-de-los-cr%C3%A9ditos-mivivienda) · [Metadatos de Fondo MIVIVIENDA](https://www.datosabiertos.gob.pe/sites/default/files/Metadatos_Credito_Mivivienda_1.pdf) · [ODC-By 1.0](https://opendatacommons.org/licenses/by/1-0/)

La [licencia MIT del proyecto](../LICENSE) se limita al código y la documentación originales de Luis Andre Jiménez Castillo.

## DEMO local

`tests/fixtures/drive_sintetico/` contiene ocho CSV ficticios de 24 filas en total. Reproducen el contrato de entrada y la planificación sin Workspace. La DEMO lee solo los fixtures de ese directorio. [DEMO local](../docs/DEMO.md)

## Fixtures de los ensayos de Drive

Los CSV de prueba contienen créditos sintéticos preparados para verificar altas y modificaciones por ruta y SHA-256 en un entorno aislado.

| Archivo | Contenido y función |
|---|---|
| [Fixture de alta](../tests/fixtures/Data_NCMV_PRUEBA_NUEVO.csv) | Tres créditos sintéticos con `TASA=8.50` en el primero. Se usó para incorporar el archivo en el Caso 1. |
| [Fixture de modificación versionado](../tests/fixtures/drive_modificado/Data_NCMV_PRUEBA_NUEVO.csv) | Cuatro filas y `TASA=8.50` en la primera. Sirve para probar cambios de contenido y huella. |
| Copia privada del Caso 2 | Copia reproducible del fixture de alta, conservada en `.local/` con el mismo nombre. Tiene los mismos tres créditos y cambia únicamente la `TASA` del primero de `8.50` a `8.51`. Se subió como nueva versión del mismo archivo de Drive. |

Para reproducir el Caso 2, genera la copia a partir del fixture de alta siguiendo el procedimiento de ejecución. Compara los dos CSV campo por campo y calcula sus dos huellas antes de subir la nueva versión. Conserva los fixtures versionados. [Caso 2](../docs/EXECUTION.md#caso-2-modificación-de-un-archivo-existente)
