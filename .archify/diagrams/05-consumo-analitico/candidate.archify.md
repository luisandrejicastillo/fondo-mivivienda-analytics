# Consumo analítico de Fondo MIVIVIENDA {#consumo-analitico}

Gold alimenta funcionalmente Power BI; Genie consulta la Metric View `MV_COLOCACIONES`.

@answer
@meta locale=es quality_profile=showcase style=clean repo_url=https://github.com/luisandrejicastillo/fondo-mivivienda-analytics repo_revision=2a204187c2f8bff5d398fb38f1be87c201bbcb08
@source gold-model title="Tablas del modelo estrella Gold" path=resources/semantic/README.md lines=11:13
@source genie-use title="Consultas Genie sobre MV_COLOCACIONES" path=resources/genie/examples/01_ranking_ifi_monto_financiado.md lines=16:25

## Arquitectura de consumo {#arquitectura span=12}

@architecture id=consumo-diagram title="Arquitectura funcional de consumo"
| gold | Gold · fact_creditos + 4 dimensiones | database | source:gold-model |
| powerbi | Power BI | frontend |
| metric-view | MV_COLOCACIONES | database | source:gold-model |
| genie | Databricks Genie | frontend | source:genie-use |
| gold > powerbi | Dashboard | emphasis |
| gold > metric-view | Base Gold | default |
| metric-view > genie | Lenguaje natural | emphasis |
