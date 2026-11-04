"""
Modelo técnico-económico para el artículo (Energy Conversion and Management).

Genera TODOS los números y figuras que usa articulo/main.tex:
  - articulo/resultados.tex   (macros LaTeX con los valores calculados)
  - articulo/resultados.json  (mismos valores en JSON)
  - articulo/figures/*.pdf    (figuras)

Casos:
  A   Réplica exacta del modelo AnyLogic de la tesis (ecuaciones del .alp,
      igual que cuaderno_simulacion_anylogic_original.ipynb).
  A1  Igual que A, corrigiendo solo el CAPEX Haber-Bosch (faltaba multiplicar
      por las horas anuales; 654,7 USD por t/año de capacidad).
  B   Caso corregido/extendido: factor de capacidad realista, consumo auxiliar
      de ASU + Haber-Bosch, flujo de caja descontado (NPV, IRR, LCOA, LCOH),
      reemplazo de stacks y uso de suelo como costo anual.
  C   Perspectiva 2030 (eólica marina 2316 USD/kW y/o electrolizador 960 USD/kW, ver costos.py)
      sobre el marco del caso B.
  H   Caso horario: serie ERA5 2015-2024 frente a Pecém, turbina IEA 15 MW y despacho óptimo
      (LP) del electrolizador, el buffer de H2 y el lazo Haber-Bosch flexible
      (ver simulacion_horaria.py). Incluye el CAPEX del almacenamiento de H2.
  D   Diseños a mínimo costo para 1 Mt/año con eólica marina, eólica terrestre + FV o híbrido
      (disenos.py; LP de 10 años en caché en datos/lpd_*.json), con costos actuales y 2030.
Los costos actuales y 2030 están en costos.py (IRENA 2024/2025, IEA 2024). El caso A conserva
los supuestos de la tesis (eólica 6235 USD/kW, electrolizador 600 USD/kW).
Además: Monte Carlo, índices de Sobol (SALib) y análisis de un factor a la vez.

Todos los costos se expresan en USD (las fuentes de la tesis -NREL, IEA,
IRENA, Guerra 2023- reportan en USD). NO se divide por la tasa BRL/USD.

Uso:  python modelo_articulo.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import matplotlib.dates
from matplotlib.colors import LinearSegmentedColormap
from scipy.stats import spearmanr
from scipy.optimize import brentq
from SALib.sample import sobol as sobol_sample
from SALib.analyze import sobol as sobol_analyze

import costos as cs
import disenos as ds
import simulacion_horaria as sh

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)

# ---------------------------------------------------------------- estilo
BLUE, ORANGE, AQUA, GRAY, INK, INK2 = "#2a78d6", "#eb6834", "#1baf7a", "#8a8984", "#0b0b0b", "#52514e"
plt.rcParams.update({
    "font.family": "serif", "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9,
    "legend.fontsize": 8, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "grid.color": "#e4e3df", "grid.linewidth": 0.6,
    "axes.spines.top": False, "axes.spines.right": False,
    "lines.linewidth": 2, "savefig.bbox": "tight", "savefig.dpi": 300,
})
BN = mticker.FuncFormatter(lambda x, _: f"{x:,.0f}")

# ---------------------------------------------------------------- parámetros comunes
P_KW = 3_000_000            # potencia eólica y de electrólisis (kW)
HOURS_THESIS = 8000         # horas equivalentes a plena carga (tesis)
NH3_PER_KWH_THESIS = 0.0001205  # t NH3 / kWh (tesis, AnyLogic)
H2_PER_NH3 = 0.178          # kg H2 / kg NH3 (estequiometría)
SEC_H2 = 47.0               # kWh / kg H2 (tesis)
SEC_AUX = 0.70              # kWh / kg NH3, ASU + lazo Haber-Bosch (supuesto, ver texto)
PORT_FEE = 0.96             # USD / t NH3 exportada (Porto do Pecém)
BRL_USD_2025 = 5.5859         # PTAX media de venta 2025 (BCB)
LAND_USD_YR = 5328.27 / BRL_USD_2025 * 17.5182  # USD/año, 17,52 ha; Tabela de Preços 2025 ZPE Ceará (R$/ha)
HORIZON = 30

THESIS_SCEN = {  # escenarios deterministas del modelo AnyLogic original
    "Low (P10)": dict(price=520, wind=7170, elec=720, hb=0.0905, land=17302),
    "Base (P50)": dict(price=650, wind=6235, elec=600, hb=0.0787, land=15729.24),
    "High (P90)": dict(price=780, wind=5300, elec=480, hb=0.0669, land=14156),
}


# ---------------------------------------------------------------- caso A (réplica)
def anylogic_case(price, wind, elec, hb, land, hb_fixed=False, hours=HOURS_THESIS):
    prod = NH3_PER_KWH_THESIS * P_KW * hours                      # t/año
    hb_capex = P_KW * hb * (hours if hb_fixed else 1.0)           # bug original: sin horas
    capex = P_KW * wind + P_KW * elec + hb_capex + land
    opex = 0.02 * P_KW * wind + 0.025 * P_KW * elec + 0.01 * hb_capex + PORT_FEE * prod
    net = prod * price - opex
    cf = -capex + net * np.arange(HORIZON + 1)
    payback_year = int(np.argmax(cf >= 0)) if (cf >= 0).any() else np.nan
    return dict(prod=prod, capex=capex, hb_capex=hb_capex, opex=opex, revenue=prod * price,
                net=net, cf=cf, payback_exact=capex / net, payback_year=payback_year)


# ---------------------------------------------------------------- caso B (corregido)
B_BASE = dict(price=650.0, wind=cs.OFF_CAPEX, elec=cs.EL_CAPEX, hb_t=654.7, cf=0.50, wacc=cs.WACC,
              stack_frac=cs.STACK_FRAC, stack_life_h=cs.STACK_LIFE_H, om_wind_kw=cs.OFF_OM_KW,
              om_elec=cs.EL_OM, om_hb=0.01, sec_aux=SEC_AUX)


def corrected_case(full=True, **kw):
    """Caso B (CF promedio). full=False omite IRR y paybacks (más rápido, para Sobol)."""
    p = {**B_BASE, **kw}
    hours = p["cf"] * 8760
    energy = P_KW * hours                                     # kWh/año
    sec_nh3 = SEC_H2 * H2_PER_NH3 + p["sec_aux"]              # kWh/kg NH3
    prod = energy / sec_nh3 / 1000                            # t NH3/año
    h2 = prod * H2_PER_NH3 * 1000                             # kg H2/año
    capex_w, capex_e = P_KW * p["wind"], P_KW * p["elec"]
    capex_hb = p["hb_t"] * prod                               # USD por t/año de capacidad
    om_gen = p["om_wind_kw"] * P_KW
    opex = (om_gen + p["om_elec"] * capex_e + p["om_hb"] * capex_hb + PORT_FEE * prod + LAND_USD_YR)
    share_el = SEC_H2 * H2_PER_NH3 / sec_nh3                  # fracción de energía a electrólisis
    return _finance(p, hours, prod, h2, capex_w, capex_e, capex_hb, 0.0, opex, share_el, om_gen, full)


def _finance(p, el_hours, prod, h2, capex_w, capex_e, capex_hb, capex_sto, opex, share_el, om_gen, full=True):
    """Flujo de caja descontado común a los casos B, C, H y D. capex_w y om_gen: generación (todas
    las fuentes)."""
    capex = capex_w + capex_e + capex_hb + capex_sto
    revenue = prod * p["price"]
    years = np.arange(HORIZON + 1)
    flows = np.full(HORIZON + 1, revenue - opex)
    flows[0] = -capex
    repl_years = [int(np.ceil(k * p["stack_life_h"] / el_hours)) for k in range(1, 10)]
    repl_years = [y for y in repl_years if y < HORIZON]
    for y in repl_years:
        flows[y] -= p["stack_frac"] * capex_e
    r = p["wacc"]
    disc = (1 + r) ** -years
    npv = float(np.sum(flows * disc))
    crf = r * (1 + r) ** HORIZON / ((1 + r) ** HORIZON - 1)
    pv_repl = sum(p["stack_frac"] * capex_e * (1 + r) ** -y for y in repl_years)
    lcoa = (crf * (capex + pv_repl) + opex) / prod            # USD/t NH3
    ann_h2 = (crf * (capex_w + capex_e + pv_repl) + om_gen + p["om_elec"] * capex_e)
    lcoh = ann_h2 * share_el / h2                             # USD/kg H2
    # componentes del LCOA (USD/t): generación, electrólisis, HB, almacenamiento, resto
    parts = dict(gen=(crf * capex_w + om_gen) / prod,
                 el=(crf * (capex_e + pv_repl) + p["om_elec"] * capex_e) / prod,
                 hb=(crf + p["om_hb"]) * capex_hb / prod)
    parts["sto"] = (crf + sh.HOURLY["sto_om"]) * capex_sto / prod
    parts["other"] = lcoa - sum(parts.values())               # puerto, terreno, red de respaldo
    out = dict(params=p, hours=el_hours, prod=prod, h2=h2, capex=capex, capex_w=capex_w,
               capex_e=capex_e, capex_hb=capex_hb, capex_sto=capex_sto, opex=opex, revenue=revenue,
               net=revenue - opex, flows=flows, npv=npv, lcoa=lcoa, lcoh=lcoh, repl_years=repl_years,
               parts=parts)
    if full:
        try:
            irr = brentq(lambda x: np.sum(flows * (1 + x) ** -years), -0.5, 1.0)
        except ValueError:
            irr = np.nan
        cum, dcum = np.cumsum(flows), np.cumsum(flows * disc)
        out.update(irr=irr, cum=cum, dcum=dcum, payback=_interp_cross(cum), dpayback=_interp_cross(dcum))
    return out


def hourly_case(d, el_kw=P_KW, **kw):
    """Caso H a partir del resumen del LP horario (dict de simulacion_horaria.run_cached)."""
    p = {**B_BASE, **kw}
    hp = sh.HOURLY
    capex_w, capex_e = P_KW * p["wind"], el_kw * p["elec"]
    om_gen = p["om_wind_kw"] * P_KW
    return _plant_finance(p, d, capex_w, om_gen, capex_e)


def _plant_finance(p, d, capex_w, om_gen, capex_e):
    hp = sh.HOURLY
    capex_hb = d["capex_hb"] * p["hb_t"] / hp["hb_capex_t"]
    capex_sto = d["capex_sto"]
    prod, h2 = d["nh3"], d["h2"] * 1000                       # t NH3/año, kg H2/año
    opex = (om_gen + p["om_elec"] * capex_e + p["om_hb"] * capex_hb
            + hp["sto_om"] * capex_sto + PORT_FEE * prod + LAND_USD_YR + hp["grid_price"] * d["grid_mwh"])
    e_el = h2 * SEC_H2                                        # kWh/año a electrólisis
    share_el = e_el / (e_el + 1000 * (hp["sec_aux"] * prod - d["grid_mwh"]))
    return _finance(p, d["el_util"] * 8760, prod, h2, capex_w, capex_e, capex_hb, capex_sto, opex,
                    share_el, om_gen)


GEN_COST = {False: dict(off=(cs.OFF_CAPEX, cs.OFF_OM_KW), on=(cs.ON_CAPEX, cs.ON_OM_KW),
                        on_raw=(cs.ON_CAPEX, cs.ON_OM_KW), pv=(cs.PV_CAPEX, cs.PV_OM_KW)),
            True: dict(off=(cs.OFF_CAPEX_30, cs.OFF_OM_KW), on=(cs.ON_CAPEX_30, cs.ON_OM_KW),
                       on_raw=(cs.ON_CAPEX_30, cs.ON_OM_KW), pv=(cs.PV_CAPEX_30, cs.PV_OM_KW))}


def design_case(d, y30=False, **kw):
    """Caso D: diseño a mínimo costo (resumen de simulacion_horaria.run_design_cached)."""
    el = cs.EL_CAPEX_30 if y30 else cs.EL_CAPEX
    p = {**B_BASE, "elec": el, **kw}
    gc = GEN_COST[y30]
    capex_w = sum(1000 * K * gc[s][0] for s, K in d["K"].items())
    om_gen = sum(1000 * K * gc[s][1] for s, K in d["K"].items())
    out = _plant_finance(p, d, capex_w, om_gen, 1000 * d["E"] * el)
    out["d"] = d
    return out


def _interp_cross(cum):
    idx = np.where(cum >= 0)[0]
    if len(idx) == 0:
        return np.nan
    t = idx[0]
    return t - 1 + (-cum[t - 1]) / (cum[t] - cum[t - 1])


# ================================================================ cálculos
R = {}  # resultados para LaTeX

# --- A: réplica determinista
A = {k: anylogic_case(**v) for k, v in THESIS_SCEN.items()}
A1 = anylogic_case(**THESIS_SCEN["Base (P50)"], hb_fixed=True)
A_w30 = anylogic_case(**{**THESIS_SCEN["Base (P50)"], "wind": 3200})
A_e30 = anylogic_case(**{**THESIS_SCEN["Base (P50)"], "elec": 243})
A_b30 = anylogic_case(**{**THESIS_SCEN["Base (P50)"], "wind": 3200, "elec": 243})

# --- A: réplica Monte Carlo (mismo orden de muestreo y semilla que el cuaderno)
N = 10_000
np.random.seed(42)
s_price = np.random.uniform(520, 780, N)
s_wind = np.random.uniform(5300, 7170, N)
s_elec = np.random.uniform(480, 720, N)
s_hb = np.random.uniform(0.0669, 0.0905, N)
s_land = np.random.uniform(14156, 17302, N)
prod_A = NH3_PER_KWH_THESIS * P_KW * HOURS_THESIS
capex_mc = P_KW * (s_wind + s_elec + s_hb) + s_land
net_mc = prod_A * s_price - (0.02 * P_KW * s_wind + 0.025 * P_KW * s_elec + 0.01 * P_KW * s_hb + PORT_FEE * prod_A)
cfA = (-capex_mc[:, None] + net_mc[:, None] * np.arange(HORIZON + 1)) / 1e9
finalA = cfA[:, -1]
pbA = capex_mc / net_mc

# --- B y C
B = corrected_case()
B_cf452 = corrected_case(cf=3960 / 8760)
B_elCn = corrected_case(elec=cs.EL_RANGE[0])                     # electrolizador chino instalado
B_thc = corrected_case(wind=cs.OFF_CAPEX_THESIS, elec=600.0)    # costos de la tesis, modelo corregido
C_w = corrected_case(wind=cs.OFF_CAPEX_30)
C_e = corrected_case(elec=cs.EL_CAPEX_30)
C_b = corrected_case(wind=cs.OFF_CAPEX_30, elec=cs.EL_CAPEX_30)
B_thesisCF = corrected_case(cf=HOURS_THESIS / 8760)

# --- B: Monte Carlo
rng = np.random.default_rng(2026)
mc = dict(
    price=rng.uniform(520, 780, N), wind=rng.triangular(cs.OFF_RANGE[0], cs.OFF_RANGE[1], cs.OFF_RANGE[2], N),
    elec=rng.triangular(cs.EL_RANGE[0], cs.EL_RANGE[1], cs.EL_RANGE[2], N),
    hb_t=654.7 * rng.uniform(0.85, 1.15, N), cf=rng.triangular(0.40, 0.50, 0.66, N),
    wacc=rng.uniform(0.06, 0.10, N),
    sec_aux=rng.uniform(0.5, 1.3, N),            # kWh/kg NH3 (Smith 2020; Sousa 2022)
    stack_frac=rng.uniform(0.35, 0.45, N),       # fracción del CAPEX (EPRI 2022)
    stack_life_h=rng.uniform(60_000, 80_000, N),
)
mcB = [corrected_case(**{k: v[i] for k, v in mc.items()}) for i in range(N)]
npvB = np.array([m["npv"] for m in mcB]) / 1e9
irrB = np.array([m["irr"] for m in mcB])
lcoaB = np.array([m["lcoa"] for m in mcB])
lcohB = np.array([m["lcoh"] for m in mcB])
dpbB = np.array([m["dpayback"] for m in mcB])
rho = {k: spearmanr(v, npvB).statistic for k, v in mc.items()}

# --- tornado (un factor a la vez, NPV caso B)
TORNADO = [
    ("Capacity factor\n40–66%", "cf", 0.40, 0.66),
    ("NH$_3$ price\n520–780 USD/t", "price", 520, 780),
    ("Offshore wind CAPEX\n4784–2511 USD/kW", "wind", cs.OFF_RANGE[2], cs.OFF_RANGE[0]),
    ("Discount rate\n10–6%", "wacc", 0.10, 0.06),
    ("Electrolyser CAPEX\n2450–1100 USD/kW", "elec", cs.EL_RANGE[2], cs.EL_RANGE[0]),
    ("ASU+HB CAPEX\n±15%", "hb_t", 654.7 * 1.15, 654.7 * 0.85),
    ("ASU+HB electricity\n1.3–0.5 kWh/kg", "sec_aux", 1.3, 0.5),
    ("Stack replacement\n45–35% of CAPEX", "stack_frac", 0.45, 0.35),
]
torn = [(lab, corrected_case(**{k: lo})["npv"] / 1e9, corrected_case(**{k: hi})["npv"] / 1e9)
        for lab, k, lo, hi in TORNADO]

# --- Sobol (Saltelli/Jansen, SALib): índices de primer orden y totales para NPV y LCOA
SOBOL_VARS = [("price", [520, 780], "unif"), ("wind", [cs.OFF_RANGE[0], cs.OFF_RANGE[2], cs.OFF_RANGE[1]], "triang"),
              ("elec", [cs.EL_RANGE[0], cs.EL_RANGE[2], cs.EL_RANGE[1]], "triang"),
              ("hb_t", [654.7 * 0.85, 654.7 * 1.15], "unif"), ("cf", [0.40, 0.66, 0.50], "triang"),
              ("wacc", [0.06, 0.10], "unif"), ("sec_aux", [0.5, 1.3], "unif"),
              ("stack_frac", [0.35, 0.45], "unif"), ("stack_life_h", [60_000, 80_000], "unif")]
SOBOL_LABELS = {"price": "NH$_3$ price", "wind": "Wind CAPEX", "elec": "Electrolyser CAPEX",
                "hb_t": "ASU+HB CAPEX", "cf": "Capacity factor", "wacc": "Discount rate",
                "sec_aux": "ASU+HB electricity", "stack_frac": "Stack repl. cost",
                "stack_life_h": "Stack lifetime"}
problem = {"num_vars": len(SOBOL_VARS), "names": [v[0] for v in SOBOL_VARS], "dists": [v[2] for v in SOBOL_VARS],
           # SALib 'triang': [mín, máx, posición relativa de la moda]
           "bounds": [b if d == "unif" else [b[0], b[1], (b[2] - b[0]) / (b[1] - b[0])] for _, b, d in SOBOL_VARS]}
N_SOBOL = 4096
X = sobol_sample.sample(problem, N_SOBOL, calc_second_order=False, seed=2026)
Y = np.array([[m["npv"] / 1e9, m["lcoa"]] for m in
              (corrected_case(full=False, **dict(zip(problem["names"], x))) for x in X)])
SOB = {out: sobol_analyze.analyze(problem, Y[:, j], calc_second_order=False, seed=2026)
       for j, out in enumerate(["npv", "lcoa"])}

# --- escenarios de "ruta a la viabilidad"
C_b60 = corrected_case(wind=cs.OFF_CAPEX_30, elec=cs.EL_CAPEX_30, cf=0.60)
C_b60w6 = corrected_case(wind=cs.OFF_CAPEX_30, elec=cs.EL_CAPEX_30, cf=0.60, wacc=0.06)
be_wind = brentq(lambda wv: corrected_case(wind=wv)["npv"], -2000, 8000)
be_wind_2030 = brentq(lambda wv: corrected_case(wind=wv, elec=cs.EL_CAPEX_30)["npv"], -2000, 8000)
crf8 = cs.crf()
lcoe_wind = (crf8 * cs.OFF_CAPEX + cs.OFF_OM_KW) / (0.50 * 8760) * 1000          # USD/MWh
lcoe_wind_2030 = (crf8 * cs.OFF_CAPEX_30 + cs.OFF_OM_KW) / (0.50 * 8760) * 1000

# --- Monte Carlo 2030 (IRENA 2019: eólica marina 1700-3200 USD/kW; IEA 2024: electrolizador 620-1300 USD/kW)
mc30 = {**mc, "wind": rng.uniform(*cs.OFF_RANGE_30, N), "elec": rng.uniform(*cs.EL_RANGE_30, N)}
mc30r = [corrected_case(**{k: v[i] for k, v in mc30.items()}) for i in range(N)]
npv30 = np.array([m["npv"] for m in mc30r]) / 1e9
lcoa30 = np.array([m["lcoa"] for m in mc30r])

# --- mapa LCOA: CAPEX eólico x factor de capacidad (electrolizador 600 USD/kW, WACC 8%)
winds = np.linspace(0, 7000, 71)
elecs = np.linspace(400, 2600, 45)
grid = np.array([[corrected_case(wind=wv, elec=ev)["lcoa"] for wv in winds] for ev in elecs])

# --- caso H: simulación horaria (ERA5 2015-2024 + LP de despacho); resultados en caché
dfw = sh.load_wind()
w_h, v_hub = sh.wind_power(dfw)
yr_h = dfw["time"].dt.year.to_numpy()
cf_year = sh.annual_cf(dfw, w_h)
cf_month = pd.Series(w_h / sh.P_WIND_MW, index=dfw["time"])
cf_month = cf_month.groupby([cf_month.index.year, cf_month.index.month]).mean().unstack()
w_alt, _ = sh.wind_power(sh.load_wind(sh.SITE_ALT))
cf_loss = {l: sh.wind_power(dfw, losses=l)[0].mean() / sh.P_WIND_MW for l in (0.10, 0.20)}
cf_a011 = sh.wind_power(dfw, alpha=0.11)[0].mean() / sh.P_WIND_MW
H_base = sh.run_cached("base", w_h, years=yr_h)                   # 10 años (lento la primera vez)
H = hourly_case(H_base)
H30 = hourly_case(H_base, wind=cs.OFF_CAPEX_30, elec=cs.EL_CAPEX_30)
H_year = {y: hourly_case({**H_base, "nh3": H_base["nh3_by_year"][str(y)],
                          "h2": H_base["nh3_by_year"][str(y)] * H2_PER_NH3})["lcoa"] for y in cf_year.index}
# comparación: dimensionar con un solo año típico (2023, CF ≈ media de 10 años)
REP_YEAR = 2023
H_rep = sh.run_cached(f"y{REP_YEAR}", w_h[yr_h == REP_YEAR])
# barridos sobre la serie completa (cada LP ~12 min; correr en paralelo la primera vez)
HB_MIN = [0.10, 0.20, 0.30, 0.45, 0.60]
sw_min = {m: H_base if m == sh.HOURLY["hb_min"] else sh.run_cached(f"full_hbmin{int(100 * m)}", w_h, hb_min=m)
          for m in HB_MIN}
EL_MW = [1000, 1200, 1500, 1800, 2100, 2400, 3000]
sw_el = {e: H_base if e == sh.HOURLY["el_mw"] else sh.run_cached(f"full_el{e}", w_h, el_mw=float(e))
         for e in EL_MW}
STO = [250_000.0, 1_000_000.0]
sw_sto = {c: sh.run_cached(f"full_sto{int(c / 1000)}", w_h, sto_capex=c) for c in STO}
lcoa_min = {m: hourly_case(d)["lcoa"] for m, d in sw_min.items()}
lcoa_el = {e: hourly_case(d, el_kw=e * 1000.0)["lcoa"] for e, d in sw_el.items()}
lcoa_sto = {c: hourly_case(d)["lcoa"] for c, d in sw_sto.items()}
lcoa_rep = hourly_case(H_rep)["lcoa"]   # diseño y operación de 2023 solamente
lull_s, lull_e, _ = sh.worst_lull(w_h, H_base["C"])
lull_t0, lull_t1 = dfw["time"].iloc[lull_s], dfw["time"].iloc[lull_e]
# caso B equivalente al CF horario (aísla el efecto de la variabilidad intra-anual)
B_hcf = corrected_case(cf=H_base["cf_wind"])

# --- caso D: diseños a mínimo costo para 1 Mt/año (disenos.py; LP de 10 años en caché)
cf_src, k_on = ds.series()
DES = {n: ds.run(n, cf_src) for n in ds.CONFIGS}
D = {n: design_case(d, y30=n.endswith("30")) for n, d in DES.items()}
cf_src_month = {k: pd.Series(v, index=dfw["time"].iloc[:len(v)]).groupby(lambda t: t.month).mean()
                for k, v in cf_src.items()}
# balance energético por t de NH3 (MWh/t, PCI): NH3 5.17 kWh/kg, H2 33.33 kWh/kg
LHV_NH3, LHV_H2 = 5.17, 33.33


def energy_balance(gen_mwh, curt, nh3, h2_t, grid_mwh):
    used = gen_mwh * (1 - curt)
    pe = h2_t * SEC_H2
    aux = SEC_AUX * nh3
    return dict(gen=gen_mwh / nh3, curt=gen_mwh * curt / nh3, aux=(aux - grid_mwh) / nh3,
                el_loss=(pe - h2_t * LHV_H2) / nh3, syn_loss=(h2_t * LHV_H2 - nh3 * LHV_NH3) / nh3,
                nh3=LHV_NH3, check=(used + grid_mwh - pe - aux) / nh3)


EB = {"H": energy_balance(H_base["cf_wind"] * sh.P_WIND_MW * 8760, H_base["curtail"], H_base["nh3"],
                          H_base["h2"], H_base["grid_mwh"])}
for n in ("off", "onpv"):
    d = DES[n]
    EB[n] = energy_balance(d["w_mwh"], d["curtail"], d["nh3"], d["h2"], d["grid_mwh"])

# ================================================================ figuras
# Fig: réplica (determinista + abanico MC)
fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.8), sharey=True)
yrs = np.arange(HORIZON + 1)
for (name, res), col in zip(A.items(), [ORANGE, BLUE, AQUA]):
    ax[0].plot(yrs, res["cf"] / 1e9, color=col, label=f"{name}: payback year {res['payback_year']}")
ax[0].axhline(0, color=INK2, lw=0.8)
ax[0].set(xlabel="Project year", ylabel="Cumulative cash flow (billion USD)", title="(a) Deterministic scenarios")
ax[0].legend(loc="upper left", frameon=False)
pc = {q: np.percentile(cfA, q, axis=0) for q in (10, 25, 50, 75, 90)}
ax[1].fill_between(yrs, pc[10], pc[90], color=BLUE, alpha=0.18, lw=0, label="P10–P90")
ax[1].fill_between(yrs, pc[25], pc[75], color=BLUE, alpha=0.35, lw=0, label="P25–P75")
ax[1].plot(yrs, cfA.mean(axis=0), color=BLUE, label="Mean")
ax[1].axhline(0, color=INK2, lw=0.8)
ax[1].set(xlabel="Project year", title="(b) Monte Carlo, 10,000 runs")
ax[1].legend(loc="upper left", frameon=False)
fig.savefig(FIG / "fig_replication.pdf"); plt.close(fig)

# Fig: comparación de casos (flujo descontado acumulado)
fig, ax = plt.subplots(figsize=(3.5, 2.8))
for res, lab, col, ls in [(B, "B: corrected base", BLUE, "-"), (C_w, "C: 2030 wind CAPEX", AQUA, "--"),
                          (C_b, "C: 2030 wind + electrolyser", AQUA, "-"), (B_elCn, "B: electrolyser 1100 USD/kW", ORANGE, "--")]:
    ax.plot(yrs, res["dcum"] / 1e9, color=col, ls=ls, label=lab)
ax.axhline(0, color=INK2, lw=0.8)
ax.set(xlabel="Project year", ylabel="Cumulative discounted cash flow\n(billion USD, 8%)")
ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.45, -0.22), ncol=2, fontsize=7)
fig.savefig(FIG / "fig_cases_dcf.pdf"); plt.close(fig)

# Fig: estructura de CAPEX
fig, ax = plt.subplots(figsize=(3.5, 2.6))
labels = ["A: thesis\nmodel", "A1: HB\ncorrected", "B: corrected\nbase", "C: 2030\ncosts"]
w = [P_KW * cs.OFF_CAPEX_THESIS, P_KW * cs.OFF_CAPEX_THESIS, B["capex_w"], C_b["capex_w"]]
e = [P_KW * 600, P_KW * 600, B["capex_e"], C_b["capex_e"]]
h = [A["Base (P50)"]["hb_capex"], A1["hb_capex"], B["capex_hb"], C_b["capex_hb"]]
w, e, h = (np.array(v) / 1e9 for v in (w, e, h))
x = np.arange(4)
ax.bar(x, w, 0.55, color=BLUE, label="Offshore wind", edgecolor="white", lw=1)
ax.bar(x, e, 0.55, bottom=w, color=ORANGE, label="PEM electrolysis", edgecolor="white", lw=1)
ax.bar(x, h, 0.55, bottom=w + e, color=AQUA, label="ASU + Haber–Bosch", edgecolor="white", lw=1)
for xi, tot in zip(x, w + e + h):
    ax.text(xi, tot + 0.3, f"{tot:.1f}", ha="center", va="bottom", color=INK, fontsize=8)
ax.set_xticks(x, labels)
ax.set_ylabel("CAPEX (billion USD)")
ax.set_ylim(0, 25.5)
ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, fontsize=7)
fig.savefig(FIG / "fig_capex.pdf"); plt.close(fig)

# Fig: Monte Carlo caso B
fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.7))
bins = np.linspace(min(npvB.min(), npv30.min()), max(npvB.max(), npv30.max()), 90)
ax[0].hist(npvB, bins=bins, color=BLUE, histtype="stepfilled", alpha=0.75, label="Current costs (B)")
ax[0].hist(npv30, bins=bins, color=AQUA, histtype="stepfilled", alpha=0.75, label="2030 costs")
ax[0].axvline(0, color=INK, lw=1)
ax[0].set(xlabel="NPV (billion USD)", ylabel="Frequency", title="(a) Net present value (8% median WACC)")
ax[0].legend(frameon=False, loc="upper left", fontsize=7)
srt = np.sort(lcoaB)
ax[1].plot(srt, np.arange(1, N + 1) / N, color=BLUE, label="LCOA, current costs (B)")
ax[1].plot(np.sort(lcoa30), np.arange(1, N + 1) / N, color=AQUA, label="LCOA, 2030 costs")
ax[1].axvspan(520, 780, color=ORANGE, alpha=0.12, lw=0, label="Price range (520–780 USD/t)")
ax[1].axvline(650, color=ORANGE, lw=1.2, label="Base price 650 USD/t")
ax[1].set(xlabel="Levelised cost of ammonia (USD/t)", ylabel="Cumulative probability", title="(b) LCOA distribution")
ax[1].legend(frameon=False, loc="lower right", fontsize=6.5)
fig.savefig(FIG / "fig_mc_corrected.pdf"); plt.close(fig)

# Fig: tornado
fig, ax = plt.subplots(figsize=(3.5, 3.4))
base_npv = B["npv"] / 1e9
order = sorted(torn, key=lambda t: abs(t[2] - t[1]))
for i, (lab, lo, hi) in enumerate(order):
    ax.barh(i, lo - base_npv, left=base_npv, color=ORANGE, height=0.6, edgecolor="white")
    ax.barh(i, hi - base_npv, left=base_npv, color=BLUE, height=0.6, edgecolor="white")
ax.axvline(base_npv, color=INK, lw=1)
ax.axvline(0, color=INK2, lw=0.8, ls=":")
ax.set_yticks(range(len(order)), [o[0] for o in order], fontsize=6.5)
ax.set_xlabel("NPV (billion USD)")
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=ORANGE), plt.Rectangle((0, 0), 1, 1, color=BLUE)],
          labels=["Unfavourable bound", "Favourable bound"], frameon=False, loc="lower right", fontsize=7)
fig.savefig(FIG / "fig_tornado.pdf"); plt.close(fig)

# Fig: mapa LCOA (secuencial, un solo tono) con isolíneas de precio
cmap = LinearSegmentedColormap.from_list("seq", ["#eef4fc", BLUE, "#0d3a73"])
fig, ax = plt.subplots(figsize=(3.5, 2.8))
ax.grid(False)
im = ax.contourf(winds, elecs, grid, levels=np.arange(300, 2101, 100), cmap=cmap, extend="both")
ctr = ax.contour(winds, elecs, grid, levels=[520, 650, 780], colors=[INK2, INK, INK2],
                 linewidths=[0.8, 1.4, 0.8], linestyles=[":", "-", ":"])
ax.clabel(ctr, fmt=lambda v: f"{v:.0f} USD/t", fontsize=6.5)
for xv, yv, mk, lab, xt in [(cs.OFF_CAPEX, cs.EL_CAPEX, "o", "2023 basis (B)", (3700, 2420)),
                            (cs.OFF_CAPEX_30, cs.EL_CAPEX_30, "s", "2030 costs (C)", (3000, 1250)),
                            (cs.OFF_CAPEX_THESIS, 600, "^", "Thesis inputs", (4700, 900))]:
    ax.plot(xv, yv, mk, ms=6, mfc="white", mec=INK)
    ax.annotate(lab, (xv, yv), xytext=xt, fontsize=7, color=INK, arrowprops=dict(arrowstyle="-", color=INK2, lw=0.6))
ax.set(xlabel="Offshore wind CAPEX (USD/kW)", ylabel="Electrolyser CAPEX (USD/kW)")
ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:,.0f}"))
fig.colorbar(im, ax=ax, label="LCOA (USD/t NH$_3$)")
fig.savefig(FIG / "fig_lcoa_map.pdf"); plt.close(fig)

# Fig: simulación horaria (caso H)
fig, ax = plt.subplots(2, 2, figsize=(7.2, 5.0))
months = np.arange(1, 13)
mlab = ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"]
ax[0, 0].fill_between(months, 100 * cf_month.min(), 100 * cf_month.max(), color=BLUE, alpha=0.18, lw=0,
                      label="Range 2015–2024")
ax[0, 0].plot(months, 100 * cf_month.mean(), color=BLUE, marker="o", ms=3, label="Mean")
ax[0, 0].axhline(100 * H_base["cf_wind"], color=INK2, lw=0.8, ls="--", label=f"Annual mean {100 * H_base['cf_wind']:.1f}%")
ax[0, 0].set(xticks=months, ylabel="Net capacity factor (%)", ylim=(0, 100), title="(a) Monthly wind capacity factor (ERA5)")
ax[0, 0].set_xticklabels(mlab)
ax[0, 0].legend(frameon=False, loc="upper left", fontsize=7)
dly = pd.DataFrame(H_base["daily"], index=pd.date_range(dfw["time"].iloc[0].normalize(), periods=len(H_base["daily"]["w"]), freq="D"))
win = dly.loc[f"{lull_t1.year}-01-01":f"{lull_t1.year}-07-31"]
for a_ in (ax[0, 1], ax[1, 0]):
    a_.axvspan(lull_t0, lull_t1, color=ORANGE, alpha=0.10, lw=0)
    a_.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b"))
ax[0, 1].plot(win.index, win["w"] / 1000, color=GRAY, lw=1.2, label="Wind farm output")
ax[0, 1].plot(win.index, win["pe"] / 1000, color=BLUE, lw=1.2, label="Electrolyser input")
ax[0, 1].set(ylabel="Daily mean power (GW)", ylim=(0, 2.8), title=f"(b) Daily power, {lull_t1.year} (shaded: critical lull)")
ax[0, 1].legend(frameon=False, loc="upper left", fontsize=7)
ax[1, 0].plot(win.index, 100 * win["s"] / H_base["S"], color=AQUA, lw=1.4, label="H$_2$ storage level")
ax[1, 0].plot(win.index, 100 * win["r"] / H_base["C"], color=ORANGE, lw=1.2, label="Haber–Bosch load")
ax[1, 0].set(ylabel="% of capacity", ylim=(0, 135), yticks=range(0, 101, 20),
             title=f"(c) Daily synthesis load and storage, {lull_t1.year}")
ax[1, 0].legend(frameon=False, loc="upper center", ncol=2, fontsize=7)
xm = [100 * m for m in HB_MIN]
ax[1, 1].plot(xm, [lcoa_min[m] for m in HB_MIN], color=BLUE, marker="o", ms=4)
for m in HB_MIN:
    ax[1, 1].annotate(f"{sw_min[m]['sto_hours']:.0f} h", (100 * m, lcoa_min[m]), xytext=(-4, 6),
                      textcoords="offset points", ha="right", fontsize=6.5, color=INK2)
ax[1, 1].set(xlabel="Haber–Bosch minimum load (%)", ylabel="LCOA (USD/t NH$_3$)",
             title="(d) Flexibility vs. storage")
ax[1, 1].margins(y=0.25)
fig.tight_layout()
fig.savefig(FIG / "fig_hourly.pdf"); plt.close(fig)

# Fig: índices de Sobol
fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.7), sharey=True)
order = np.argsort(SOB["npv"]["ST"])
yy = np.arange(len(order))
for j, (out, ttl) in enumerate([("npv", "(a) NPV"), ("lcoa", "(b) LCOA")]):
    ax[j].barh(yy + 0.18, SOB[out]["ST"][order], 0.36, color=BLUE, label="Total-order $S_T$")
    ax[j].barh(yy - 0.18, SOB[out]["S1"][order], 0.36, color=AQUA, label="First-order $S_1$")
    ax[j].set(xlabel="Sobol index (–)", title=ttl, xlim=(0, None))
    ax[j].grid(axis="y", visible=False)
ax[0].set_yticks(yy, [SOBOL_LABELS[problem["names"][i]] for i in order], fontsize=7)
ax[1].legend(frameon=False, loc="lower right", fontsize=7)
fig.savefig(FIG / "fig_sobol.pdf"); plt.close(fig)


# Fig: suministro (caso D) -- complementariedad, almacenamiento, LCOA por componente y balance energético
SRC_LAB = {"off": "Offshore wind", "on": "Onshore wind", "pv": "Solar PV"}
SRC_COL = {"off": BLUE, "on": AQUA, "pv": ORANGE}
fig, ax = plt.subplots(2, 2, figsize=(7.2, 5.4))
for k in ("off", "on", "pv"):
    ax[0, 0].plot(months, 100 * cf_src_month[k].values, color=SRC_COL[k], marker="o", ms=3, label=SRC_LAB[k])
ax[0, 0].set(xticks=months, ylabel="Mean capacity factor (%)", ylim=(0, 100), title="(a) Monthly resource, 2015–2024")
ax[0, 0].set_xticklabels(mlab)
ax[0, 0].legend(frameon=False, loc="upper left", fontsize=7)
didx = pd.date_range(dfw["time"].iloc[0].normalize(), periods=len(DES["off"]["daily"]["s"]), freq="D")
for n, col, lab in (("off", BLUE, "Offshore wind only"), ("onpv", AQUA, "Onshore wind + PV")):
    sto = pd.Series(DES[n]["daily"]["s"], index=didx) / DES[n]["S"] * 100
    ax[0, 1].plot(sto.loc[f"{lull_t1.year}"].index, sto.loc[f"{lull_t1.year}"], color=col, lw=1.2,
                  label=f"{lab} ({DES[n]['S'] / 1e3:.1f} kt)")
ax[0, 1].axvspan(lull_t0, lull_t1, color=ORANGE, alpha=0.10, lw=0)
ax[0, 1].xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b"))
ax[0, 1].set(ylabel="H$_2$ storage level (% of capacity)", ylim=(0, 135), yticks=range(0, 101, 20),
             title=f"(b) Daily storage level, {lull_t1.year}")
ax[0, 1].legend(frameon=False, loc="upper center", ncol=2, fontsize=6.5)
BARS = [("B", B), ("H", H), ("Off.\nopt.", D["off"]), ("On.\n+PV", D["onpv"]),
        ("C", C_b), ("H", H30), ("Off.\nopt.", D["off30"]), ("On.\n+PV", D["onpv30"])]
PARTS = [("gen", "Electricity supply", BLUE), ("el", "Electrolysis (incl. stacks)", ORANGE),
         ("hb", "ASU + Haber–Bosch", AQUA), ("sto", "H$_2$ storage", GRAY), ("other", "Port, land, grid", "#c9c7c1")]
xb = np.arange(len(BARS)) + np.array([0, 0, 0, 0, 0.6, 0.6, 0.6, 0.6])
bot = np.zeros(len(BARS))
for key, lab, col in PARTS:
    vals = np.array([r["parts"][key] for _, r in BARS])
    ax[1, 0].bar(xb, vals, 0.7, bottom=bot, color=col, label=lab, edgecolor="white", lw=0.6)
    bot += vals
for xi, (_, r) in zip(xb, BARS):
    ax[1, 0].text(xi, max(r["lcoa"] + 40, 700), f"{r['lcoa']:,.0f}", ha="center", va="bottom", fontsize=6.5, color=INK)
ax[1, 0].axhline(650, color=INK, lw=1.0, ls="--")
ax[1, 0].text(xb[3] + 0.8, 670, "650", ha="center", va="bottom", fontsize=6.5, color=INK)
ax[1, 0].set_xticks(xb, [b[0] for b in BARS], fontsize=6.5)
for xg, lab in ((xb[:4].mean(), "Current costs"), (xb[4:].mean(), "2030 costs")):
    ax[1, 0].annotate(lab, (xg, 0), xycoords=("data", "axes fraction"), xytext=(0, -24),
                      textcoords="offset points", ha="center", va="top", fontsize=7, color=INK)
ax[1, 0].set(ylabel="LCOA (USD/t NH$_3$)", title="(c) LCOA by component: current | 2030 costs")
ax[1, 0].set_ylim(0, bot.max() * 1.42)
ax[1, 0].legend(frameon=False, loc="upper center", ncol=2, fontsize=6, columnspacing=0.8)
EBL = [("H", "Offshore, thesis design"), ("off", "Offshore, optimised"), ("onpv", "Onshore wind + PV")]
SEG = [("nh3", "NH$_3$ (LHV)", BLUE), ("syn_loss", "Synthesis loss", AQUA), ("el_loss", "Electrolysis loss", ORANGE),
       ("aux", "ASU + loop electricity", GRAY), ("curt", "Curtailed", "#c9c7c1")]
for i, (k, lab) in enumerate(EBL):
    left = 0.0
    for key, sl, col in SEG:
        ax[1, 1].barh(i, EB[k][key], left=left, color=col, edgecolor="white", lw=0.6, height=0.6,
                      label=sl if i == 0 else None)
        left += EB[k][key]
    ax[1, 1].text(left + 0.2, i, f"{left:.1f}", va="center", fontsize=6.5, color=INK)
ax[1, 1].set_yticks(range(len(EBL)), [b[1] for b in EBL], fontsize=6.5)
ax[1, 1].invert_yaxis()
ax[1, 1].set(xlabel="Renewable electricity per tonne of NH$_3$ (MWh/t)", title="(d) Energy balance")
ax[1, 1].set_xlim(0, max(sum(EB[k][s_] for s_, _, _ in SEG) for k, _ in EBL) * 1.12)
ax[1, 1].legend(frameon=False, loc="upper center", bbox_to_anchor=(0.4, -0.2), ncol=3, fontsize=6)
fig.tight_layout()
fig.savefig(FIG / "fig_supply.pdf"); plt.close(fig)

# ================================================================ macros LaTeX
def bn(x, d=2):
    return f"{x / 1e9:,.{d}f}"


def mt(x, d=2):
    return f"{x / 1e6:,.{d}f}"


Ab = A["Base (P50)"]
R.update({
    # Caso A
    "AprodMt": mt(Ab["prod"]), "AcapexBn": bn(Ab["capex"]), "AopexMn": f"{Ab['opex'] / 1e6:,.0f}",
    "ArevBn": bn(Ab["revenue"]), "AnetBn": bn(Ab["net"]), "ApbExact": f"{Ab['payback_exact']:.1f}",
    "ApbYear": str(Ab["payback_year"]), "AhbCapex": f"{Ab['hb_capex']:,.0f}",
    "AlowCapexBn": bn(A["Low (P10)"]["capex"]), "AhighCapexBn": bn(A["High (P90)"]["capex"]),
    "AlowPb": str(A["Low (P10)"]["payback_year"]), "AhighPb": str(A["High (P90)"]["payback_year"]),
    "AlowNetBn": bn(A["Low (P10)"]["net"]), "AhighNetBn": bn(A["High (P90)"]["net"]),
    "AwindShare": f"{100 * P_KW * cs.OFF_CAPEX_THESIS / Ab['capex']:.1f}",
    "AmcPten": f"{np.percentile(finalA, 10):.2f}", "AmcMean": f"{finalA.mean():.2f}",
    "AmcPninety": f"{np.percentile(finalA, 90):.2f}",
    "AmcPbPten": f"{np.percentile(pbA, 10):.1f}", "AmcPbMed": f"{np.median(pbA):.1f}",
    "AmcPbPninety": f"{np.percentile(pbA, 90):.1f}",
    "AwThirtyCapexBn": bn(A_w30["capex"]), "AwThirtyPb": str(A_w30["payback_year"]),
    "AeThirtyCapexBn": bn(A_e30["capex"]), "AeThirtyPb": str(A_e30["payback_year"]),
    "AbThirtyCapexBn": bn(A_b30["capex"]), "AbThirtyPb": str(A_b30["payback_year"]),
    "AeThirtySaveBn": bn(Ab["capex"] - A_e30["capex"], 3),
    # A1
    "AoneHbBn": bn(A1["hb_capex"]), "AoneCapexBn": bn(A1["capex"]), "AonePbExact": f"{A1['payback_exact']:.1f}",
    "AonePbYear": str(A1["payback_year"]),
    # B
    "BcfPct": f"{100 * B['params']['cf']:.0f}", "Bhours": f"{B['hours']:,.0f}",
    "BsecNH": f"{SEC_H2 * H2_PER_NH3 + SEC_AUX:.2f}", "BsecEl": f"{SEC_H2 * H2_PER_NH3:.2f}",
    "BprodMt": mt(B["prod"]), "BhTwoKt": f"{B['h2'] / 1e6:,.0f}",
    "BcapexBn": bn(B["capex"]), "BcapexHbBn": bn(B["capex_hb"]), "BopexMn": f"{B['opex'] / 1e6:,.0f}",
    "BrevBn": bn(B["revenue"]), "BnetBn": bn(B["net"]),
    "BnpvBn": bn(B["npv"]), "Birr": f"{100 * B['irr']:.1f}", "Bpb": f"{B['payback']:.1f}",
    "Bdpb": "n/a" if np.isnan(B["dpayback"]) else f"{B['dpayback']:.1f}",
    "Blcoa": f"{B['lcoa']:,.0f}", "Blcoh": f"{B['lcoh']:.2f}",
    "BreplYear": ", ".join(str(y) for y in B["repl_years"]) or "none",
    "BcfFiveNpvBn": bn(B_cf452["npv"]), "BcfFiveLcoa": f"{B_cf452['lcoa']:,.0f}", "BcfFiveIrr": f"{100 * B_cf452['irr']:.1f}",
    "BelCnNpvBn": bn(B_elCn["npv"]), "BelCnLcoa": f"{B_elCn['lcoa']:,.0f}", "BelCnIrr": f"{100 * B_elCn['irr']:.1f}",
    "BthcNpvBn": bn(B_thc["npv"]), "BthcLcoa": f"{B_thc['lcoa']:,.0f}", "BthcIrr": f"{100 * B_thc['irr']:.1f}",
    "BthcCapexBn": bn(B_thc["capex"]), "BcapexWindBn": bn(B["capex_w"]), "BcapexElBn": bn(B["capex_e"]),
    "BthCfNpvBn": bn(B_thesisCF["npv"]), "BthCfIrr": f"{100 * B_thesisCF['irr']:.1f}", "BthCfLcoa": f"{B_thesisCF['lcoa']:,.0f}",
    # C
    "CwCapexBn": bn(C_w["capex"]), "CwNpvBn": bn(C_w["npv"]), "CwIrr": f"{100 * C_w['irr']:.1f}", "CwLcoa": f"{C_w['lcoa']:,.0f}",
    "CwDpb": f"{C_w['dpayback']:.1f}", "CwLcoh": f"{C_w['lcoh']:.2f}",
    "CeCapexBn": bn(C_e["capex"]), "CeNpvBn": bn(C_e["npv"]), "CeIrr": f"{100 * C_e['irr']:.1f}", "CeLcoa": f"{C_e['lcoa']:,.0f}",
    "CbCapexBn": bn(C_b["capex"]), "CbNpvBn": bn(C_b["npv"]), "CbIrr": f"{100 * C_b['irr']:.1f}", "CbLcoa": f"{C_b['lcoa']:,.0f}",
    "CbDpb": f"{C_b['dpayback']:.1f}", "CbLcoh": f"{C_b['lcoh']:.2f}",
    # MC B
    "MCprobPos": f"{100 * np.mean(npvB > 0):.1f}",
    "MCnpvPten": f"{np.percentile(npvB, 10):.2f}", "MCnpvMed": f"{np.median(npvB):.2f}", "MCnpvPninety": f"{np.percentile(npvB, 90):.2f}",
    "MCirrPten": f"{100 * np.nanpercentile(irrB, 10):.1f}", "MCirrMed": f"{100 * np.nanmedian(irrB):.1f}", "MCirrPninety": f"{100 * np.nanpercentile(irrB, 90):.1f}",
    "MClcoaPten": f"{np.percentile(lcoaB, 10):,.0f}", "MClcoaMed": f"{np.median(lcoaB):,.0f}", "MClcoaPninety": f"{np.percentile(lcoaB, 90):,.0f}",
    "MClcohPten": f"{np.percentile(lcohB, 10):.2f}", "MClcohMed": f"{np.median(lcohB):.2f}", "MClcohPninety": f"{np.percentile(lcohB, 90):.2f}",
    "MCdpbShare": f"{100 * np.mean(~np.isnan(dpbB)):.1f}",
    "RhoCf": f"{rho['cf']:.2f}", "RhoPrice": f"{rho['price']:.2f}", "RhoWind": f"{rho['wind']:.2f}",
    "RhoWacc": f"{rho['wacc']:.2f}", "RhoElec": f"{rho['elec']:.2f}", "RhoHb": f"{rho['hb_t']:.2f}",
    "BeLandUSD": f"{LAND_USD_YR:,.0f}",
})
A_cf50 = anylogic_case(**THESIS_SCEN["Base (P50)"], hours=0.50 * 8760)
npv8_A = float(np.sum(np.r_[-Ab["capex"], np.full(HORIZON, Ab["net"])] * 1.08 ** -np.arange(HORIZON + 1)))
R.update({
    "AcfFiftyNetBn": bn(A_cf50["net"]), "AnpvEightBn": bn(npv8_A),
    "CbSixNpvBn": bn(C_b60["npv"]), "CbSixIrr": f"{100 * C_b60['irr']:.1f}", "CbSixLcoa": f"{C_b60['lcoa']:,.0f}",
    "CbSixDpb": "n/a" if np.isnan(C_b60["dpayback"]) else f"{C_b60['dpayback']:.1f}",
    "CbSixWNpvBn": bn(C_b60w6["npv"]), "CbSixWIrr": f"{100 * C_b60w6['irr']:.1f}", "CbSixWLcoa": f"{C_b60w6['lcoa']:,.0f}",
    "CbSixWDpb": "n/a" if np.isnan(C_b60w6["dpayback"]) else f"{C_b60w6['dpayback']:.1f}",
    "BeWind": f"{be_wind:,.0f}", "BeWindThirty": f"{be_wind_2030:,.0f}",
    "LcoeWind": f"{lcoe_wind:.0f}", "LcoeWindThirty": f"{lcoe_wind_2030:.0f}",
    "MCthProbPos": f"{100 * np.mean(npv30 > 0):.1f}", "MCthNpvMed": f"{np.median(npv30):.2f}",
    "MCthNpvPten": f"{np.percentile(npv30, 10):.2f}", "MCthNpvPninety": f"{np.percentile(npv30, 90):.2f}",
    "MCthLcoaPten": f"{np.percentile(lcoa30, 10):,.0f}", "MCthLcoaMed": f"{np.median(lcoa30):,.0f}",
    "MCthLcoaPninety": f"{np.percentile(lcoa30, 90):,.0f}",
})
# precio de equilibrio (NPV = 0) en el caso B
R["BbePrice"] = f"{brentq(lambda pr: corrected_case(price=pr)['npv'], 100, 3000):,.0f}"
R["CbBePrice"] = f"{brentq(lambda pr: corrected_case(price=pr, wind=cs.OFF_CAPEX_30, elec=cs.EL_CAPEX_30)['npv'], 50, 3000):,.0f}"
# factor de capacidad de equilibrio (precio base)
try:
    R["BbeCf"] = f"{100 * brentq(lambda c: corrected_case(cf=c)['npv'], 0.2, 0.95):.0f}"
except ValueError:
    R["BbeCf"] = "n/a"

# --- caso H y Sobol
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]
cfy_min, cfy_max = cf_year.idxmin(), cf_year.idxmax()
el_best = min(lcoa_el, key=lcoa_el.get)
R.update({
    "HvHub": f"{v_hub.mean():.1f}", "HcfNet": f"{100 * H_base['cf_wind']:.1f}",
    "HcfMin": f"{100 * cf_year.min():.1f}", "HcfMinYear": str(cfy_min),
    "HcfMax": f"{100 * cf_year.max():.1f}", "HcfMaxYear": str(cfy_max),
    "HcfAlt": f"{100 * w_alt.mean() / sh.P_WIND_MW:.1f}",
    "HcfLossTen": f"{100 * cf_loss[0.10]:.1f}", "HcfLossTwenty": f"{100 * cf_loss[0.20]:.1f}",
    "HcfAlpha": f"{100 * cf_a011:.1f}",
    "HcfMonthMin": f"{100 * cf_month.mean().min():.0f}", "HcfMonthMax": f"{100 * cf_month.mean().max():.0f}",
    "HcfMonthMinName": MONTHS[int(cf_month.mean().idxmin()) - 1],
    "HcfMonthMaxName": MONTHS[int(cf_month.mean().idxmax()) - 1],
    "HnhMt": mt(H_base["nh3"]), "HhTwoKt": f"{H_base['h2'] / 1e3:,.0f}",
    "HhbCap": f"{H_base['C']:,.0f}", "HhbCapMt": f"{H_base['C'] * 8760 / 1e6:.2f}",
    "HhbUtil": f"{100 * H_base['hb_util']:.0f}",
    "HstoKt": f"{H_base['S'] / 1e3:.1f}", "HstoHours": f"{H_base['sto_hours']:.0f}",
    "HstoCapexBn": bn(H_base["capex_sto"]), "HhbCapexBn": bn(H["capex_hb"]),
    "Hcurt": f"{100 * H_base['curtail']:.1f}", "HelUtil": f"{100 * H_base['el_util']:.1f}",
    "Hgrid": f"{100 * H_base['grid_share']:.1f}", "HgridGWh": f"{H_base['grid_mwh'] / 1e3:,.0f}",
    "HcapexBn": bn(H["capex"]), "HopexMn": f"{H['opex'] / 1e6:,.0f}",
    "HnpvBn": bn(H["npv"]), "Hirr": f"{100 * H['irr']:.1f}",
    "Hlcoa": f"{H['lcoa']:,.0f}", "Hlcoh": f"{H['lcoh']:.2f}",
    "HthNpvBn": bn(H30["npv"]), "HthIrr": f"{100 * H30['irr']:.1f}", "HthLcoa": f"{H30['lcoa']:,.0f}",
    "HlcoaYearMin": f"{min(H_year.values()):,.0f}", "HlcoaYearMax": f"{max(H_year.values()):,.0f}",
    "BhcfLcoa": f"{B_hcf['lcoa']:,.0f}", "BhcfNpvBn": bn(B_hcf["npv"]),
    "HlcoaGapPct": f"{100 * (H['lcoa'] / B_hcf['lcoa'] - 1):.1f}",
    "HrepYear": str(REP_YEAR), "HrepLcoa": f"{lcoa_rep:,.0f}", "HrepHb": f"{H_rep['C']:,.0f}",
    "HrepCurt": f"{100 * H_rep['curtail']:.1f}",
    "HlullStart": f"{lull_t0.day} {MONTHS[lull_t0.month - 1]}", "HlullEnd": f"{lull_t1.day} {MONTHS[lull_t1.month - 1]}",
    "HlullYear": str(lull_t1.year), "HlullDays": f"{(lull_e - lull_s) / 24:.0f}",
    "HlullCf": f"{100 * w_h[lull_s:lull_e + 1].mean() / sh.P_WIND_MW:.0f}",
    "HminLoLcoa": f"{lcoa_min[0.10]:,.0f}", "HminLoSto": f"{sw_min[0.10]['sto_hours']:.0f}",
    "HminSixLcoa": f"{lcoa_min[0.60]:,.0f}", "HminSixSto": f"{sw_min[0.60]['sto_hours']:.0f}",
    "HelBest": f"{el_best / 1000:.1f}", "HelBestLcoa": f"{lcoa_el[el_best]:,.0f}",
    "HelBestNhMt": mt(sw_el[el_best]["nh3"]), "HelOneLcoa": f"{lcoa_el[1000]:,.0f}",
    "HelOneNhMt": mt(sw_el[1000]["nh3"]), "HminLoCurt": f"{100 * sw_min[0.10]['curtail']:.1f}",
    "HminRate": f"{H_base['C'] * sh.HOURLY['hb_min']:.0f}",
    "HstoLoLcoa": f"{lcoa_sto[250_000.0]:,.0f}", "HstoHiLcoa": f"{lcoa_sto[1_000_000.0]:,.0f}",
    "HstoLoHours": f"{sw_sto[250_000.0]['sto_hours']:.0f}", "HstoHiHours": f"{sw_sto[1_000_000.0]['sto_hours']:.0f}",
    "RhoAux": f"{rho['sec_aux']:.2f}", "RhoStack": f"{rho['stack_frac']:.2f}", "RhoLife": f"{rho['stack_life_h']:.2f}",
    "NSobol": f"{len(X):,}",
    "BlcoaRatio": f"{B['lcoa'] / B['params']['price']:.1f}",
    "BelCnDeltaBn": f"{(B_elCn['npv'] - B['npv']) / 1e9:.1f}",
})

# --- caso D, balance energético y supuestos de costo
_on = sh.load_onshore()
_v10, _v100 = np.maximum(_on["wind_speed_10m"].to_numpy(), 0.1), np.maximum(_on["wind_speed_100m"].to_numpy(), 0.1)
_on_vhub = _v100 * (sh.ON_HUB_M / 100.0) ** np.clip(np.log(_v100 / _v10) / np.log(10.0), 0.0, 0.30)
def dmac(tag, r):
    d = r["d"]
    out = {f"{tag}Lcoa": f"{r['lcoa']:,.0f}", f"{tag}NpvBn": bn(r["npv"]), f"{tag}CapexBn": bn(r["capex"]),
           f"{tag}Irr": "n/a" if np.isnan(r["irr"]) else f"{100 * r['irr']:.1f}", f"{tag}Lcoh": f"{r['lcoh']:.2f}",
           f"{tag}ElGW": f"{d['E'] / 1000:.2f}", f"{tag}Hb": f"{d['C']:,.0f}", f"{tag}StoKt": f"{d['S'] / 1e3:.2f}",
           f"{tag}StoH": f"{d['sto_hours']:.0f}", f"{tag}Curt": f"{100 * d['curtail']:.1f}",
           f"{tag}ElUtil": f"{100 * d['el_util']:.0f}", f"{tag}HbUtil": f"{100 * d['hb_util']:.0f}",
           f"{tag}Grid": f"{100 * d['grid_share']:.1f}", f"{tag}GenShare": f"{100 * r['parts']['gen'] / r['lcoa']:.0f}",
           f"{tag}ElShare": f"{100 * r['parts']['el'] / r['lcoa']:.0f}", f"{tag}StoShare": f"{100 * r['parts']['sto'] / r['lcoa']:.0f}"}
    for src, K in d["K"].items():
        out[f"{tag}{src.replace('_raw', 'raw').capitalize()}GW"] = f"{max(K, 0.0) / 1000:.2f}"
    out[f"{tag}GenGW"] = f"{sum(d['K'].values()) / 1000:.2f}"
    return out


for n, tag in (("off", "Doff"), ("onpv", "Donpv"), ("hyb", "Dhyb"), ("off30", "DoffTh"),
               ("onpv30", "DonpvTh"), ("hyb30", "DhybTh"), ("onpvraw", "Draw")):
    R.update(dmac(tag, D[n]))
lc = {n: r["lcoa"] for n, r in D.items()}
R.update({
    "DonpvVsOffPct": f"{100 * (1 - lc['onpv'] / lc['off']):.0f}",
    "DonpvVsHPct": f"{100 * (1 - lc['onpv'] / H['lcoa']):.0f}",
    "DonpvThBePrice": f"{lc['onpv30']:,.0f}",
    # CAPEX adicional (transmisión, terrenos) que igualaría el LCOA de la opción en tierra con la marina
    "DgapCapexBn": f"{(lc['off'] - lc['onpv']) * ds.Q_NH3 / cs.crf() / 1e9:.1f}",
    "DgapPerKw": f"{(lc['off'] - lc['onpv']) * ds.Q_NH3 / cs.crf() / (1e3 * sum(DES['onpv']['K'].values())):,.0f}",
    "HrepGapPct": f"{100 * (1 - lcoa_rep / H['lcoa']):.0f}",
    "StoRatio": f"{DES['off']['S'] / DES['onpv']['S']:.0f}",
    "StoCutPct": f"{100 * (1 - DES['onpv']['S'] / DES['off']['S']):.0f}",
    "CfOn": f"{100 * cf_src['on'].mean():.0f}", "CfOnRaw": f"{100 * cf_src['on_raw'].mean():.0f}",
    "CfPv": f"{100 * cf_src['pv'].mean():.1f}", "OnScale": f"{k_on:.2f}",
    "OnVhubRaw": f"{_on_vhub.mean():.1f}", "OnVhubCorr": f"{k_on * _on_vhub.mean():.1f}",
    "HpartGen": f"{100 * H['parts']['gen'] / H['lcoa']:.0f}", "HpartEl": f"{100 * H['parts']['el'] / H['lcoa']:.0f}",
    "HpartSto": f"{100 * H['parts']['sto'] / H['lcoa']:.0f}",
    "EbHGen": f"{EB['H']['gen']:.1f}", "EbOffGen": f"{EB['off']['gen']:.1f}", "EbOnpvGen": f"{EB['onpv']['gen']:.1f}",
    "EbHCurt": f"{EB['H']['curt']:.1f}", "EbOnpvCurt": f"{EB['onpv']['curt']:.1f}",
    "EffEl": f"{100 * LHV_H2 / SEC_H2:.0f}", "EffSyn": f"{100 * LHV_NH3 / (H2_PER_NH3 * LHV_H2):.0f}",
    "EffPtA": f"{100 * LHV_NH3 / (SEC_H2 * H2_PER_NH3 + SEC_AUX):.0f}",
    "EffHAll": f"{100 * LHV_NH3 / EB['H']['gen']:.0f}", "EffOnpvAll": f"{100 * LHV_NH3 / EB['onpv']['gen']:.0f}",
    "EffOffAll": f"{100 * LHV_NH3 / EB['off']['gen']:.0f}",
    "LcoeOn": f"{(crf8 * cs.ON_CAPEX + cs.ON_OM_KW) / (cf_src['on'].mean() * 8760) * 1000:.0f}",
    "LcoePv": f"{(crf8 * cs.PV_CAPEX + cs.PV_OM_KW) / (cf_src['pv'].mean() * 8760) * 1000:.0f}",
    "LcoeOffH": f"{(crf8 * cs.OFF_CAPEX + cs.OFF_OM_KW) / (H_base['cf_wind'] * 8760) * 1000:.0f}",
})

SOB_TAG = {"price": "Price", "wind": "Wind", "elec": "Elec", "hb_t": "Hb", "cf": "Cf", "wacc": "Wacc",
           "sec_aux": "Aux", "stack_frac": "Stack", "stack_life_h": "Life"}
for out, tag in (("npv", "Sn"), ("lcoa", "Sl")):
    for i, nm in enumerate(problem["names"]):
        R[f"{tag}O{SOB_TAG[nm]}"] = f"{SOB[out]['S1'][i]:.2f}"
        R[f"{tag}T{SOB_TAG[nm]}"] = f"{SOB[out]['ST'][i]:.2f}"
    R[f"{tag}SumOne"] = f"{np.sum(SOB[out]['S1']):.2f}"

with open(ROOT / "resultados.tex", "w") as f:
    f.write("% Archivo generado por analisis/modelo_articulo.py -- NO editar a mano\n")
    for k, v in R.items():
        f.write(f"\\newcommand{{\\{k}}}{{{v.replace(',', '{,}')}}}\n")
# highlights para ECM (archivo aparte, fuera de main.tex; 3-5 viñetas de <= 85 caracteres)
HL = [
    "Ten years of hourly ERA5 data size a 3 GW green ammonia export plant in Brazil",
    "A two-month seasonal wind lull sets the hydrogen storage and synthesis capacity",
    f"Least-cost ammonia: {R['DoffLcoa']} USD/t offshore vs {R['DonpvLcoa']} USD/t onshore wind + PV",
    f"Solar PV covers the wind lull and cuts hydrogen storage by {R['StoCutPct']}%",
    f"With 2030 costs, onshore wind + PV reaches {R['DonpvThLcoa']} USD/t and a positive NPV",
]
assert all(len(h) <= 85 for h in HL), [len(h) for h in HL]
(ROOT / "highlights.txt").write_text("\n".join(HL) + "\n")
(ROOT / "highlights.tex").write_text(
    "% Archivo generado por analisis/modelo_articulo.py -- NO editar a mano\n"
    "\\documentclass[12pt]{article}\n\\usepackage[margin=2.5cm]{geometry}\n\\pagestyle{empty}\n"
    "\\begin{document}\n\\section*{Highlights}\n\\begin{itemize}\n"
    + "".join(f"\\item {h.replace('%', '\\%')}\n" for h in HL)
    + "\\end{itemize}\n\\end{document}\n")

with open(ROOT / "resultados.json", "w") as f:
    json.dump(R, f, indent=2, ensure_ascii=False)

for k, v in R.items():
    print(f"{k:16s} {v}")
