"""
Corre en paralelo los LP de 10 años de los barridos del caso H y los deja en caché
(datos/lp_full_*.json), para que modelo_articulo.py no tenga que resolverlos en serie.
Cada LP tarda ~12-60 min; con 12 núcleos todos terminan en ~1 h.
Uso:  cd analisis && .venv/bin/python barridos_paralelo.py
"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from multiprocessing import Pool
import simulacion_horaria as sh

JOBS = [("base", {})] + [(f"full_hbmin{int(100*m)}", dict(hb_min=m)) for m in (0.10, 0.20, 0.45, 0.60)] \
     + [(f"full_el{e}", dict(el_mw=float(e))) for e in (1000, 1200, 1500, 1800, 2100, 2400)] \
     + [(f"full_sto{int(c/1000)}", dict(sto_capex=c)) for c in (250_000.0, 1_000_000.0)]

def run(job):
    name, kw = job
    df = sh.load_wind(); w, _ = sh.wind_power(df)
    t0 = time.time()
    yrs = df["time"].dt.year.to_numpy() if name == "base" else None
    d = sh.run_cached(name, w, years=yrs, **kw)
    return f"{name} {time.time()-t0:.0f}s C={d['C']:.0f} S={d['S']:.0f} sto_h={d['sto_hours']:.0f} nh3={d['nh3']/1e6:.3f} curt={d['curtail']:.3f} grid={d['grid_share']:.3f}"

if __name__ == "__main__":
    with Pool(min(len(JOBS), 12)) as p:
        for line in p.imap_unordered(run, JOBS):
            print(line, flush=True)
    print("ALL DONE", flush=True)
