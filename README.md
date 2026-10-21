# Green ammonia export from Pecém, Brazil: offshore wind or onshore wind and solar?

Techno-economic assessment of a green hydrogen and ammonia export plant at the Port of Pecém (Ceará, Brazil).
The repository contains:

1. an exact Python replication of the original AnyLogic system-dynamics model of a 3 GW offshore wind-to-ammonia plant
   (Felicidade, UFSC, 2024);
2. an audit and corrected discounted-cash-flow model, with Monte Carlo and Sobol uncertainty analysis;
3. an hourly model driven by ten years of ERA5 reanalysis data (2015–2024), with linear-programming sizing and dispatch
   of the electrolyser, hydrogen storage and a flexible Haber–Bosch loop;
4. a least-cost design model that compares offshore wind, onshore wind + solar PV and hybrid supply for 1 Mt/yr of ammonia,
   with 2023 and 2030 costs.

Interactive report (ES / EN / PT): [`index.html`](index.html).

## Key results

| Case | LCOA (USD/t NH₃) | NPV at 8% (billion USD) |
|---|---:|---:|
| A – original AnyLogic model (8,000 h/yr, undiscounted) | — | payback year 15 |
| B – corrected model, 2023 costs (CF 50%) | 1,398 | -12.20 |
| C – corrected model, 2030 costs | 933 | -4.62 |
| H – hourly ERA5, original 3 GW + 3 GW configuration | 2,166 | -16.88 |
| D – least-cost offshore wind, 2023 | 1,731 | -12.17 |
| D – least-cost onshore wind + PV, 2023 | 842 | -2.16 |
| D – least-cost offshore wind, 2030 | 1,332 | -7.68 |
| D – least-cost onshore wind + PV, 2030 | 543 | +1.21 |

Reference ammonia price: 650 USD/t (range 520–780).

- The original viability verdict rests on an implied 91% capacity factor, undiscounted cash flows and an underestimated
  synthesis CAPEX; once corrected, none of 10,000 Monte Carlo runs yields a positive NPV.
- A 67-day seasonal wind lull (2019) sets the hydrogen storage; sizing on a single typical year
  underestimates the LCOA by 21%.
- Onshore wind + solar PV needs 91% less hydrogen storage than offshore wind, because PV keeps producing
  through the lull; when free to choose, the optimisation never builds offshore wind.

## Repository structure

```
index.html                         interactive report (open in any browser)
figuras/                           result figures used by index.html
cuaderno_simulacion_anylogic_original.ipynb   replication notebook of the original AnyLogic model
cuaderno_simulacion_h2v_amonia_ejecutado.ipynb  first Python version of the AnyLogic model (three scenarios)
articulo/analisis/
    modelo_articulo.py             all cases (A, A1, B, C, H, D), Monte Carlo, Sobol, figures and result tables
    costos.py                      2023 and 2030 cost assumptions (IRENA 2024/2025, IEA 2024)
    simulacion_horaria.py          ERA5 data, turbine power curves, PV model, hourly dispatch and design LPs
    disenos.py                     least-cost design runs (Case D)
    barridos_paralelo.py           parallel sensitivity runs of the hourly LP (Case H)
    fig_graphical_abstract.py, fig_layout.py   auxiliary figures
    requirements.txt
    datos/                         ERA5 series, power curves and cached LP solutions (*.json)
```

## How to run

```bash
cd articulo/analisis
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python modelo_articulo.py      # regenerates results (resultados.json/.tex) and figures (articulo/figures)
```

The ten-year linear programmes are cached in `datos/*.json`, so `modelo_articulo.py` runs in seconds. To re-solve them,
delete the corresponding cache files and run `barridos_paralelo.py` (Case H sweeps) and `disenos.py` (Case D designs);
each LP takes about 10–40 minutes with HiGHS. The ERA5 series are downloaded from the Open-Meteo archive if the CSV files
are missing. `fig_layout.py` additionally needs the plant layout drawing of the thesis (Figure 46), which is not included.

To refresh the PNG figures of the web report after re-running the model:

```bash
for f in fig_capex fig_cases_dcf fig_hourly fig_supply fig_mc_corrected fig_sobol fig_tornado fig_lcoa_map; do
  pdftoppm -r 160 -png -singlefile articulo/figures/$f.pdf figuras/$f; done
```

## Data sources

- Wind and irradiance: ERA5 reanalysis (Copernicus Climate Change Service) via the Open-Meteo historical API.
- Turbines: IEA 15 MW reference turbine (offshore); Vestas V126-3.45 MW power curve from the windpowerlib/OEDB turbine
  library (onshore).
- Costs: IRENA *Renewable Power Generation Costs in 2023* and *in 2024*; IEA *Global Hydrogen Review 2024*;
  ZPE Ceará price table 2025 (land lease); original thesis inputs for Case A.
- Original model: C. Pereira Felicidade, *Projeto conceitual de uma usina de hidrogênio verde e amônia*, UFSC, 2024
  ([repositorio.ufsc.br](https://repositorio.ufsc.br/handle/123456789/262580)).

## Authors

Christian Pereira Felicidade, Caroline Rodrigues Vaz, Mauricio Uriona Maldonado (Universidade Federal de Santa Catarina)
and Sebastián Zapata (Universidad EIA).
