"""
Supuestos de costo comunes al modelo del artículo (modelo_articulo.py) y a los diseños horarios
(disenos.py). USD de 2023 salvo indicación. Fuentes:
  IRENA (2024) Renewable Power Generation Costs in 2023:
    eólica marina, media ponderada Europa 2023 = 3138 USD/kW (P5-P95 2511-4784); O&M 77-108 USD/kW-año;
    eólica terrestre Brasil 2023 = 1079 USD/kW (P5-P95 641-1590); O&M Brasil 20 USD/kW-año;
    FV de gran escala, media mundial 2023 = 758 USD/kW; O&M 10.3 USD/kW-año.
  IRENA (2025) Renewable Power Generation Costs in 2024 (resumen): costos instalados esperados en
    cinco años: FV 388, eólica terrestre 861, eólica marina 2316 USD/kW  -> escenario 2030.
  IEA (2024) Global Hydrogen Review 2024 y su anexo de supuestos: electrolizador instalado 2023,
    media mundial 2160 USD/kWe (China 1100; PEM 2450); NZE 2030: 960 USD/kWe; OPEX 3 % del CAPEX.
"""

OFF_CAPEX = 3138.0
OFF_RANGE = (2511.0, 3138.0, 4784.0)       # triangular (P5, media, P95) Europa 2023
OFF_OM_KW = 92.5                           # USD/kW-año (punto medio de 77-108)
OFF_CAPEX_THESIS = 6235.0                  # NREL ATB 2021 usado en la tesis (caso conservador)

ON_CAPEX = 1079.0
ON_OM_KW = 20.0
PV_CAPEX = 758.0
PV_OM_KW = 10.3

EL_CAPEX = 2160.0
EL_RANGE = (1100.0, 2160.0, 2450.0)        # triangular (China, media mundial, PEM)
EL_OM = 0.03

# escenario 2030
OFF_CAPEX_30 = 2316.0
ON_CAPEX_30 = 861.0
PV_CAPEX_30 = 388.0
EL_CAPEX_30 = 960.0
OFF_RANGE_30 = (1700.0, 3200.0)            # IRENA (2019) Future of wind, rango 2030
EL_RANGE_30 = (620.0, 1300.0)              # IEA NZE 2030 China .. costo actual en China

WACC = 0.08
LIFE = 30
STACK_FRAC = 0.35
STACK_LIFE_H = 80_000


def crf(r=WACC, n=LIFE):
    return r * (1 + r) ** n / ((1 + r) ** n - 1)


def ann_gen(capex_kw, om_kw, r=WACC):
    """Costo anualizado de generación (USD/MW-año)."""
    return 1000.0 * (crf(r) * capex_kw + om_kw)


def ann_el(capex_kw, r=WACC, util=0.5):
    """Costo anualizado del electrolizador (USD/MW-año), incluido el valor presente aproximado de los
    reemplazos de stack para una utilización supuesta (el cálculo financiero final usa la real)."""
    import math
    hours = util * 8760
    pv_rep = sum(STACK_FRAC * (1 + r) ** -math.ceil(k * STACK_LIFE_H / hours)
                 for k in range(1, 10) if math.ceil(k * STACK_LIFE_H / hours) < LIFE)
    return 1000.0 * capex_kw * (crf(r) * (1 + pv_rep) + EL_OM)
