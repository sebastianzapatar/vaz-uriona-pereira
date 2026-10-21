"""
Diseños horarios a mínimo costo (ERA5 2015-2024) para 1 Mt/año de NH3 con distintos suministros:
  off    eólica marina sola (celda frente a Pecém, IEA 15 MW)
  onpv   eólica terrestre + FV (celda en tierra junto a Pecém)
  hyb    eólica marina + terrestre + FV
  onpvraw  como onpv pero sin corregir el sesgo de ERA5 en tierra (sensibilidad)
y sus variantes con costos 2030 (sufijo 30). Cada LP de 10 años tarda del orden de 10-30 min, por
lo que se pueden correr en paralelo:  python disenos.py off & python disenos.py onpv & ...
modelo_articulo.py lee los resultados en caché (datos/lpd_*.json).
"""
import sys

import numpy as np

import costos as cs
import simulacion_horaria as sh

Q_NH3 = 1.0e6   # t/año
DT = 2          # horas por paso del LP de diseño (con 2023: costo anual a 0.25 % del horario)


def agg(x, k=DT):
    """Promedio en bloques de k horas."""
    return np.asarray(x)[:len(x) // k * k].reshape(-1, k).mean(axis=1)


def series():
    w_off, _ = sh.wind_power(sh.load_wind())
    on = sh.load_onshore()
    cf_on, k_on = sh.onshore_wind_cf(on)
    cf_raw, _ = sh.onshore_wind_cf(on, target_cf=None)
    cf_pv = sh.pv_cf(on)
    n = min(len(w_off), len(cf_on))
    return dict(off=w_off[:n] / sh.P_WIND_MW, on=cf_on[:n], on_raw=cf_raw[:n], pv=cf_pv[:n]), k_on


def sources(name, cf):
    y30 = name.endswith("30")
    cap = dict(off=cs.OFF_CAPEX_30 if y30 else cs.OFF_CAPEX, on=cs.ON_CAPEX_30 if y30 else cs.ON_CAPEX,
               pv=cs.PV_CAPEX_30 if y30 else cs.PV_CAPEX)
    om = dict(off=cs.OFF_OM_KW, on=cs.ON_OM_KW, pv=cs.PV_OM_KW)
    use = dict(off=["off"], onpv=["on", "pv"], hyb=["off", "on", "pv"], onpvraw=["on_raw", "pv"])[name.removesuffix("30")]
    cap["on_raw"], om["on_raw"] = cap["on"], om["on"]
    return {s: (cf[s], cs.ann_gen(cap[s], om[s])) for s in use}, cs.ann_el(cs.EL_CAPEX_30 if y30 else cs.EL_CAPEX)


CONFIGS = ("off", "onpv", "hyb", "off30", "onpv30", "hyb30", "onpvraw")


def run(name, cf=None, **kw):
    cf = cf or series()[0]
    src, el = sources(name, cf)
    src = {s: (agg(v[0]), v[1]) for s, v in src.items()}
    return sh.run_design_cached(name, src, Q_NH3, el, dt=DT, **kw)


if __name__ == "__main__":
    import time
    names = sys.argv[1:] or CONFIGS
    cf, k_on = series()
    print({k: round(float(v.mean()), 3) for k, v in cf.items()}, "factor viento terrestre", round(k_on, 3))
    for nm in names:
        t0 = time.time()
        d = run(nm, cf)
        print(nm, f"{time.time() - t0:.0f} s", {k: round(v) for k, v in d["K"].items()},
              f"E={d['E']:.0f} MW C={d['C']:.1f} t/h S={d['S']:.0f} t curt={d['curtail']:.3f} obj={d['obj'] / 1e6:.0f} MUSD/yr")
