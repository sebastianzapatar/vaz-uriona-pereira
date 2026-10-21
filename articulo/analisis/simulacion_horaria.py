"""
Simulación horaria del sistema eólico marino -> electrólisis PEM -> buffer de H2 -> Haber-Bosch.

Reemplaza el factor de capacidad promedio del caso B por una serie horaria real:
  - Viento: ERA5 (reanálisis ECMWF) vía Open-Meteo, celda marina frente a Pecém
    (lat -3.25, lon -38.75), 2015-2024, niveles 10 m y 100 m. Caché en datos/era5_pecem.csv.
  - Turbina: IEA 15 MW RWT (buje 150 m), curva de potencia en datos/iea15mw_power_curve.csv.
    Extrapolación 100 m -> 150 m con ley potencial, exponente horario ajustado entre 10 y 100 m.
  - Pérdidas del parque (estela + eléctricas + disponibilidad): 15 %.
  - Despacho: programa lineal (HiGHS) con previsión perfecta que, para 3 GW eólicos y 3 GW de
    electrólisis fijos, elige la capacidad del lazo Haber-Bosch (t/h) y del almacenamiento de H2
    (t) y la operación horaria, maximizando el margen anual. El HB opera continuamente entre su
    carga mínima y su capacidad, con límite de rampa. El consumo auxiliar (ASU + HB) se cubre con
    eólica y, si falta, con importación de la red.

Uso independiente:  python simulacion_horaria.py   (lo importa modelo_articulo.py)
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import linprog
from scipy.sparse import coo_matrix, vstack

DATA = Path(__file__).resolve().parent / "datos"
SITE = dict(latitude=-3.25, longitude=-38.75)
SITE_ALT = dict(latitude=-3.00, longitude=-38.75)
YEARS = ("2015-01-01", "2024-12-31")

P_WIND_MW = 3000.0
HUB_M = 150.0
LOSSES = 0.15

# supuestos del despacho (ver Tabla de entradas del artículo)
HOURLY = dict(
    el_mw=3000.0,          # capacidad de electrólisis (MW)
    sec_h2=47.0,           # MWh/t H2
    h2_per_nh3=0.178,      # t H2 / t NH3
    sec_aux=0.70,          # MWh/t NH3 (ASU + lazo HB)
    hb_min=0.30,           # carga mínima del HB (fracción de capacidad)
    hb_ramp=0.20,          # rampa máxima (fracción de capacidad por hora)
    hb_capex_t=654.7,      # USD por t/año de capacidad
    hb_om=0.01,
    sto_capex=500_000.0,   # USD por t H2 almacenada (recipientes a presión)
    sto_om=0.02,
    grid_price=150.0,      # USD/MWh, respaldo de red solo para auxiliares (por encima del valor
                           # de la eólica en electrólisis, ~78 USD/MWh, para que no haya arbitraje)
    price=650.0, port_fee=0.96, wacc=0.08, life=30,
)


def _download(site, path):
    import requests
    r = requests.get("https://archive-api.open-meteo.com/v1/archive", timeout=600, params=dict(
        **site, start_date=YEARS[0], end_date=YEARS[1], hourly="wind_speed_10m,wind_speed_100m",
        wind_speed_unit="ms", timezone="GMT", models="era5"))
    r.raise_for_status()
    j = r.json()
    df = pd.DataFrame(j["hourly"])
    df.attrs = {k: j[k] for k in ("latitude", "longitude")}
    df.to_csv(path, index=False)
    return df


def load_wind(site=SITE):
    tag = f"{abs(site['latitude']):.2f}S_{abs(site['longitude']):.2f}W".replace(".", "p")
    path = DATA / f"era5_pecem_{tag}.csv"
    df = pd.read_csv(path) if path.exists() else _download(site, path)
    df["time"] = pd.to_datetime(df["time"])
    return df


def wind_power(df, losses=LOSSES, alpha=None):
    """Potencia neta del parque (MW) por hora."""
    pc = pd.read_csv(DATA / "iea15mw_power_curve.csv")
    v10 = np.maximum(df["wind_speed_10m"].to_numpy(), 0.1)
    v100 = np.maximum(df["wind_speed_100m"].to_numpy(), 0.1)
    if alpha is None:
        alpha = np.clip(np.log(v100 / v10) / np.log(10.0), 0.0, 0.30)
    v_hub = v100 * (HUB_M / 100.0) ** alpha
    p_unit = np.interp(v_hub, pc["wind_ms"], pc["power_mw"], left=0.0, right=0.0) / 15.0
    p_unit[v_hub > 25.0] = 0.0
    return P_WIND_MW * p_unit * (1 - losses), v_hub


def crf(r, n):
    return r * (1 + r) ** n / ((1 + r) ** n - 1)


def dispatch_lp(w, method="highs-ipm", **kw):
    """LP de dimensionamiento y despacho. w: potencia eólica neta horaria (MW)."""
    p = {**HOURLY, **kw}
    T = len(w)
    yrs = T / 8760.0
    k = crf(p["wacc"], p["life"])
    # índices de variables: pe, r, s, g (T cada uno), C, S
    iPE, iR, iS, iG = (np.arange(T) + j * T for j in range(4))
    iC, iSt = 4 * T, 4 * T + 1
    nv = 4 * T + 2
    cost = np.zeros(nv)
    cost[iR] = -(p["price"] - p["port_fee"])
    cost[iG] = p["grid_price"]
    cost[iC] = yrs * (k + p["hb_om"]) * p["hb_capex_t"] * 8760.0
    cost[iSt] = yrs * (k + p["sto_om"]) * p["sto_capex"]
    rows, A, b = [], [], []
    t = np.arange(T)
    tp = np.roll(t, 1)  # cíclico
    blocks = []

    def blk(cols_vals, rhs):
        nr = len(rhs)
        rr, cc, vv = [], [], []
        for cols, vals in cols_vals:
            rr.append(np.arange(nr)); cc.append(np.broadcast_to(cols, (nr,)))
            vv.append(np.broadcast_to(vals, (nr,)).astype(float))
        blocks.append((coo_matrix((np.concatenate(vv), (np.concatenate(rr), np.concatenate(cc))),
                                  shape=(nr, nv)), np.asarray(rhs, float)))

    sa = p["sec_aux"]
    # balance eléctrico: pe + sa*r - g <= w
    blk([(iPE, 1), (iR, sa), (iG, -1)], w)
    # g <= sa*r (la red solo cubre auxiliares)
    blk([(iG, 1), (iR, -sa)], np.zeros(T))
    # HB: r <= C ; hb_min*C - r <= 0
    blk([(iR, 1), (np.full(T, iC), -1)], np.zeros(T))
    blk([(iR, -1), (np.full(T, iC), p["hb_min"])], np.zeros(T))
    # rampa: r_t - r_{t-1} <= ramp*C  y  r_{t-1} - r_t <= ramp*C
    blk([(iR, 1), (iR[tp], -1), (np.full(T, iC), -p["hb_ramp"])], np.zeros(T))
    blk([(iR, -1), (iR[tp], 1), (np.full(T, iC), -p["hb_ramp"])], np.zeros(T))
    # almacenamiento: s <= S
    blk([(iS, 1), (np.full(T, iSt), -1)], np.zeros(T))
    A_ub = vstack([m for m, _ in blocks]).tocsr()
    b_ub = np.concatenate([r for _, r in blocks])
    # balance de H2: s_t - s_{t-1} - pe_t/sec + h*r_t = 0
    Aeq = coo_matrix((np.concatenate([np.ones(T), -np.ones(T), -np.ones(T) / p["sec_h2"],
                                      np.full(T, p["h2_per_nh3"])]),
                      (np.tile(t, 4), np.concatenate([iS, iS[tp], iPE, iR]))), shape=(T, nv)).tocsr()
    bounds = [(0, p["el_mw"])] * T + [(0, None)] * (3 * T) + [(0, None), (0, None)]
    res = linprog(cost, A_ub=A_ub, b_ub=b_ub, A_eq=Aeq, b_eq=np.zeros(T), bounds=bounds,
                  method=method)
    if res.status != 0:
        raise RuntimeError(res.message)
    x = res.x
    out = dict(params=p, pe=x[iPE], r=x[iR], s=x[iS], g=x[iG], C=x[iC], S=x[iSt], w=w)
    return summarize(out)


def summarize(o):
    p, w, yrs = o["params"], o["w"], len(o["w"]) / 8760.0
    e_wind = w.sum() / yrs                                   # MWh/año
    used = (o["pe"] + p["sec_aux"] * o["r"] - o["g"]).sum() / yrs
    o.update(
        cf_wind=w.mean() / P_WIND_MW,
        curtail=1 - used / e_wind,
        el_util=o["pe"].mean() / p["el_mw"],
        nh3=o["r"].sum() / yrs,                              # t/año
        h2=o["pe"].sum() / p["sec_h2"] / yrs,                # t/año
        hb_util=o["r"].mean() / o["C"],
        grid_mwh=o["g"].sum() / yrs,
        sto_hours=o["S"] / (p["h2_per_nh3"] * o["C"]),       # horas de HB a plena carga
        capex_hb=p["hb_capex_t"] * 8760.0 * o["C"],
        capex_sto=p["sto_capex"] * o["S"],
    )
    o["grid_share"] = o["grid_mwh"] / (p["sec_aux"] * o["nh3"])
    return o


def annual_cf(df, w):
    s = pd.Series(w, index=df["time"])
    return s.groupby(s.index.year).mean() / P_WIND_MW


def worst_lull(w, C, **kw):
    """Ventana con el mayor déficit acumulado de H2 si el HB opera a carga mínima (capacidad C, t/h)
    y la eólica (menos auxiliares) alimenta el electrolizador. Devuelve (inicio, fin, déficit t H2)."""
    p = {**HOURLY, **kw}
    need = p["hb_min"] * C * p["h2_per_nh3"]
    prod = np.minimum(np.maximum(w - p["sec_aux"] * p["hb_min"] * C, 0), p["el_mw"]) / p["sec_h2"]
    best = cur = 0.0
    s0 = bs = be = 0
    for i, v in enumerate(need - prod):          # máxima suma de subarreglo (Kadane)
        if cur <= 0:
            cur, s0 = v, i
        else:
            cur += v
        if cur > best:
            best, bs, be = cur, s0, i
    return bs, be, best


SCALARS = ("cf_wind", "curtail", "el_util", "nh3", "h2", "C", "S", "hb_util", "grid_mwh",
           "grid_share", "sto_hours", "capex_hb", "capex_sto")


def run_cached(name, w, years=None, **kw):
    """Corre dispatch_lp una sola vez y guarda el resumen en datos/lp_<name>.json.
    Si cambian los supuestos (kw o longitud de la serie), se recalcula."""
    import json
    path = DATA / f"lp_{name}.json"
    key = dict(n=len(w), wsum=round(float(w.sum()), 3), **{**HOURLY, **kw})
    if path.exists():
        d = json.loads(path.read_text())
        if d.get("key") == key:
            return d
    o = dispatch_lp(w, **kw)
    d = {k: float(o[k]) for k in SCALARS}
    d["key"] = key
    if years is not None:  # producción y CF por año calendario
        yr = pd.Series(o["r"]).groupby(np.asarray(years)).sum()
        d["nh3_by_year"] = {str(k): float(v) for k, v in yr.items()}
        cf = pd.Series(w).groupby(np.asarray(years)).mean() / P_WIND_MW
        d["cf_by_year"] = {str(k): float(v) for k, v in cf.items()}
        # dos semanas de ejemplo para la figura de despacho (inicio de la temporada de baja)
        t0 = int(np.argmax(np.asarray(years) == years[0] + 3) + 24 * 59)
        sl = slice(t0, t0 + 24 * 14)
        d["sample"] = {k: o[k][sl].round(3).tolist() for k in ("w", "pe", "r", "s")}
        # medias diarias de toda la serie (para la figura de la calma estacional)
        day = np.arange(len(w)) // 24
        d["daily"] = {k: pd.Series(o[k]).groupby(day).mean().round(3).tolist() for k in ("w", "pe", "r", "s")}
    path.write_text(json.dumps(d))
    return d


# ================================================================ suministro en tierra (caso híbrido)
# Celda ERA5 en tierra junto a Pecém (3.50°S, 39.00°W, 54 m): viento a 10/100 m, irradiancia en el
# plano inclinado (4°, orientado al norte) y temperatura. Turbina Vestas V126-3.45 MW (buje 117 m),
# curva de potencia de la base OEDB distribuida con windpowerlib.
ONSHORE_FILE = "era5_onshore_3p50S_39p00W.csv"
ON_HUB_M = 117.0
ON_LOSSES = 0.15
ON_CF_TARGET = 0.50      # corrección de sesgo: CF medio de los parques nuevos de Brasil (IRENA 2024)
PV_LOSSES = 0.14         # pérdidas del sistema FV (cableado, inversor, suciedad, disponibilidad)
PV_GAMMA = -0.0035       # coeficiente de temperatura de la potencia (1/K)
PV_NOCT = 45.0


def load_onshore():
    df = pd.read_csv(DATA / ONSHORE_FILE)
    df["time"] = pd.to_datetime(df["time"])
    return df


def onshore_wind_cf(df, target_cf=ON_CF_TARGET, losses=ON_LOSSES):
    """CF horario neto (p.u.) de un parque terrestre con V126-3.45 MW. Si target_cf no es None, las
    velocidades se escalan con un factor constante para que el CF medio iguale target_cf
    (corrección del sesgo negativo de ERA5 en tierra). Devuelve (cf, factor de escala)."""
    from scipy.optimize import brentq
    pc = pd.read_csv(DATA / "v126_3450_power_curve.csv")
    v10 = np.maximum(df["wind_speed_10m"].to_numpy(), 0.1)
    v100 = np.maximum(df["wind_speed_100m"].to_numpy(), 0.1)
    alpha = np.clip(np.log(v100 / v10) / np.log(10.0), 0.0, 0.30)
    v_hub = v100 * (ON_HUB_M / 100.0) ** alpha

    def cf(k):
        v = k * v_hub
        p = np.interp(v, pc["wind_ms"], pc["power_mw"], left=0.0, right=0.0) / 3.45
        p[v > 22.5] = 0.0
        return p * (1 - losses)

    k = 1.0 if target_cf is None else brentq(lambda x: cf(x).mean() - target_cf, 0.8, 2.0)
    return cf(k), k


def pv_cf(df, losses=PV_LOSSES):
    """CF horario (p.u.) de una planta FV de inclinación fija a partir de la irradiancia en el plano."""
    poa = np.maximum(df["global_tilted_irradiance"].to_numpy(), 0.0)
    t_cell = df["temperature_2m"].to_numpy() + poa / 800.0 * (PV_NOCT - 20.0)
    return np.clip(poa / 1000.0 * (1 + PV_GAMMA * (t_cell - 25.0)) * (1 - losses), 0.0, 1.0)


def _solve_highs(cost, A_ub, b_ub, A_eq, b_eq, crossover=False, threads=4):
    """Resuelve min c'x, A_ub x <= b_ub, A_eq x = b_eq, x >= 0 con HiGHS (punto interior sin
    crossover: basta para las cantidades que se reportan y es mucho más rápido en LP grandes)."""
    import highspy
    from scipy.sparse import vstack as _vs
    A = _vs([A_ub, A_eq]).tocsc()
    lp = highspy.HighsLp()
    nv = len(cost)
    lp.num_col_, lp.num_row_ = nv, A.shape[0]
    lp.col_cost_ = np.asarray(cost, float) * 1e-6        # MUSD: sin este escalado el IPM no converge
    lp.col_lower_ = np.zeros(nv)
    lp.col_upper_ = np.full(nv, highspy.kHighsInf)
    lp.row_lower_ = np.concatenate([np.full(A_ub.shape[0], -highspy.kHighsInf), b_eq])
    lp.row_upper_ = np.concatenate([b_ub, b_eq])
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_ = A.indptr
    lp.a_matrix_.index_ = A.indices
    lp.a_matrix_.value_ = A.data
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("solver", "ipm")
    h.setOptionValue("run_crossover", "on" if crossover else "off")
    if threads:
        h.setOptionValue("threads", threads)
    h.passModel(lp)
    h.run()
    st = h.getModelStatus()
    if st != highspy.HighsModelStatus.kOptimal:
        raise RuntimeError(h.modelStatusToString(st))
    x = np.array(h.getSolution().col_value)
    return x, float(h.getInfo().objective_function_value) * 1e6


def design_lp(sources, q_nh3, el_cost_mw, method="highs-ipm", dt=1, **kw):
    """LP de diseño a mínimo costo para una producción anual fija de NH3 (t/año).
    sources: {nombre: (cf p.u. por paso, costo anualizado USD/MW-año)}. Dimensiona la capacidad de
    cada fuente, del electrolizador (costo anualizado el_cost_mw), del lazo HB y del almacenamiento.
    dt: horas por paso (las series deben venir promediadas en bloques de dt horas). Las series de
    salida se devuelven en resolución horaria (cada paso repetido dt veces)."""
    p = {**HOURLY, **kw}
    names = list(sources)
    nj = len(names)
    T = len(next(iter(sources.values()))[0])
    yrs = T * dt / 8760.0
    k = crf(p["wacc"], p["life"])
    iPE, iR, iS, iG = (np.arange(T) + j * T for j in range(4))
    iK = 4 * T + np.arange(nj)
    iE, iC, iSt = 4 * T + nj, 4 * T + nj + 1, 4 * T + nj + 2
    nv = 4 * T + nj + 3
    cost = np.zeros(nv)
    cost[iG] = p["grid_price"] * dt
    cost[iK] = [yrs * sources[n][1] for n in names]
    cost[iE] = yrs * el_cost_mw
    cost[iC] = yrs * (k + p["hb_om"]) * p["hb_capex_t"] * 8760.0
    cost[iSt] = yrs * (k + p["sto_om"]) * p["sto_capex"]
    t = np.arange(T)
    tp = np.roll(t, 1)
    blocks = []

    def blk(cols_vals, rhs):
        nr = len(rhs)
        rr, cc, vv = [], [], []
        for cols, vals in cols_vals:
            rr.append(np.arange(nr)); cc.append(np.broadcast_to(cols, (nr,)))
            vv.append(np.broadcast_to(vals, (nr,)).astype(float))
        blocks.append((coo_matrix((np.concatenate(vv), (np.concatenate(rr), np.concatenate(cc))),
                                  shape=(nr, nv)), np.asarray(rhs, float)))

    sa = p["sec_aux"]
    # balance eléctrico: pe + sa*r - g - sum_j K_j cf_jt <= 0
    blk([(iPE, 1), (iR, sa), (iG, -1)] + [(np.full(T, iK[j]), -sources[n][0]) for j, n in enumerate(names)],
        np.zeros(T))
    blk([(iG, 1), (iR, -sa)], np.zeros(T))
    blk([(iG, 1), (np.full(T, iC), -sa * p["hb_min"])], np.zeros(T))   # red: solo auxiliares a carga mínima
    blk([(iPE, 1), (np.full(T, iE), -1)], np.zeros(T))                 # pe <= E
    blk([(iR, 1), (np.full(T, iC), -1)], np.zeros(T))
    blk([(iR, -1), (np.full(T, iC), p["hb_min"])], np.zeros(T))
    ramp = min(p["hb_ramp"] * dt, 1.0)
    blk([(iR, 1), (iR[tp], -1), (np.full(T, iC), -ramp)], np.zeros(T))
    blk([(iR, -1), (iR[tp], 1), (np.full(T, iC), -ramp)], np.zeros(T))
    blk([(iS, 1), (np.full(T, iSt), -1)], np.zeros(T))
    A_ub = vstack([m for m, _ in blocks]).tocsr()
    b_ub = np.concatenate([r for _, r in blocks])
    h2bal = coo_matrix((np.concatenate([np.ones(T), -np.ones(T), np.full(T, -dt / p["sec_h2"]),
                                        np.full(T, dt * p["h2_per_nh3"])]),
                        (np.tile(t, 4), np.concatenate([iS, iS[tp], iPE, iR]))), shape=(T, nv))
    prod = coo_matrix((np.full(T, float(dt)), (np.zeros(T, int), iR)), shape=(1, nv))
    A_eq = vstack([h2bal, prod]).tocsr()
    b_eq = np.concatenate([np.zeros(T), [q_nh3 * yrs]])
    if method == "highspy":
        x, fun = _solve_highs(cost, A_ub, b_ub, A_eq, b_eq)
    else:
        res = linprog(cost, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=[(0, None)] * nv, method=method)
        if res.status != 0:
            raise RuntimeError(res.message)
        x, fun = res.x, res.fun
    K = {n: float(x[iK[j]]) for j, n in enumerate(names)}
    hr = lambda v: np.repeat(np.asarray(v), dt)          # a resolución horaria
    gen = {n: K[n] * hr(sources[n][0]) for n in names}
    w = sum(gen.values())
    o = dict(params=p, pe=hr(x[iPE]), r=hr(x[iR]), s=hr(x[iS]), g=hr(x[iG]), C=x[iC], S=x[iSt], E=x[iE], K=K, w=w,
             gen_mwh={n: float(gen[n].sum() / yrs) for n in names},
             cf_src={n: float(sources[n][0].mean()) for n in names}, obj=float(fun / yrs))
    o = summarize({**o, "params": {**p, "el_mw": max(x[iE], 1e-9)}})
    return o


DESIGN_SCALARS = ("curtail", "el_util", "nh3", "h2", "C", "S", "E", "hb_util", "grid_mwh", "grid_share",
                  "sto_hours", "capex_hb", "capex_sto", "obj")


def run_design_cached(name, sources, q_nh3, el_cost_mw, dt=1, **kw):
    """Corre design_lp una vez y guarda el resumen en datos/lpd_<name>.json."""
    import json
    path = DATA / f"lpd_{name}.json"
    key = dict(n=len(next(iter(sources.values()))[0]), dt=dt, q=q_nh3, el=round(el_cost_mw, 3), grid="min_load",
               src={n: [round(float(v[0].sum()), 3), round(v[1], 3)] for n, v in sources.items()},
               **{**HOURLY, **kw})
    if path.exists():
        d = json.loads(path.read_text())
        if d.get("key") == key:
            return d
    o = design_lp(sources, q_nh3, el_cost_mw, dt=dt, **kw)
    d = {k: float(o[k]) for k in DESIGN_SCALARS}
    d.update(K=o["K"], gen_mwh=o["gen_mwh"], cf_src=o["cf_src"], key=key,
             w_mwh=float(o["w"].sum() * 8760 / len(o["w"])), pe_mwh=float(o["pe"].sum() * 8760 / len(o["w"])))
    day = np.arange(len(o["w"])) // 24
    d["daily"] = {kk: pd.Series(o[kk]).groupby(day).mean().round(3).tolist() for kk in ("w", "pe", "r", "s")}
    path.write_text(json.dumps(d))
    return d


if __name__ == "__main__":
    import time
    df = load_wind()
    w, v = wind_power(df)
    print(f"v_hub medio {v.mean():.2f} m/s, CF neto {w.mean() / P_WIND_MW:.3f}")
    print(annual_cf(df, w).round(3).to_dict())
    t0 = time.time()
    d = run_cached("base", w, years=df["time"].dt.year.to_numpy())
    print(f"LP {time.time() - t0:.1f} s")
    for kk in SCALARS:
        print(f"{kk:10s} {d[kk]:,.4f}")
