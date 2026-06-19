# Techno-Economic Simulation of a Green Hydrogen and Ammonia Production Plant

This repository implements a **techno-economic simulation model** in Python to evaluate the financial feasibility of a large-scale green hydrogen and ammonia production facility in Brazil. The plant is powered by offshore wind energy, and the surplus production is converted into green ammonia for international export.

To evaluate risk and capital cost sensitivity, the model integrates a **10,000-run stochastic Monte Carlo simulation** along with a detailed **Breakeven Point Analysis** under continuous market and technological uncertainty.

---

## 📋 Context and Base Model Assumptions

The engineering design of the facility is based on the following key metrics:

*   **Installed Offshore Wind Capacity**: 3 GW (3,000,000 kW) dedicated entirely to electrolysis.
*   **Annual Operating Hours**: **8,000 hours** (due to the highly competitive offshore wind capacity factor along the Brazilian coast).
*   **Annual Green Ammonia Production**: **2.89 million metric tons** per year (based on a production factor of 0.0001205 tons of ammonia per kW per year for 8,000 operational hours).
*   **Expected Ammonia Selling Price**: 650 USD/metric ton.
*   **Project Lifespan**: 30 years.
*   **Hurdle Rate (Discount Rate)**: **10% ($r = 0.10$)** for discounted Cash Flow and Net Present Value (NPV) calculations.

---

## 🛠️ Breakeven Point Methodology

The project's viability is evaluated through three complementary breakeven metrics:

### 1. Simple Payback Period (Technical Breakeven)
The year of the project when the simple (undiscounted) cumulative cash flow becomes positive ($CF(t) \ge 0$). This reflects the physical payback of the initial capital without considering the time value of money:
$$CF(0) = -\text{Initial CAPEX}$$
$$CF(t) = CF(t-1) + \text{Annual Net Cash Flow}$$

### 2. Financial Payback Period (NPV Breakeven)
The year when the discounted **Net Present Value (NPV)** at a **10% hurdle rate ($r = 0.10$)** becomes non-negative ($NPV(t) \ge 0$):
$$NPV(t) = -\text{Initial CAPEX} + \sum_{k=1}^{t} \frac{\text{Annual Net Cash Flow}}{(1 + 0.10)^k}$$

### 3. Breakeven Ammonia Selling Price
The exact minimum selling price of ammonia ($P_{\text{break}}$) required for the project to break even over the 30-year lifecycle:
*   **Simple Breakeven Price**: Selling price required for the annual cash flows to amortize the initial CAPEX over 30 years without capital costs:
    $$P_{\text{break, simple}} = 0.96 + \frac{OPEX_{\text{O&M}} + \frac{CAPEX}{30}}{\text{Annual Production}}$$
*   **Financial Breakeven Price**: Selling price required to achieve an NPV of exactly zero at Year 30 under a 10% hurdle rate:
    $$P_{\text{break, fin}} = 0.96 + \frac{OPEX_{\text{O&M}} + \frac{Total CAPEX}{a_{\overline{30}|10\%}}}{\text{Annual Production}}$$
    *(where $a_{\overline{30}|10\%} = \frac{1 - (1.10)^{-30}}{0.10} \approx 9.4269$ is the annuity factor of the discounted cash flows)*

---

## 🚀 How to Run the Notebook

The Jupyter notebook `cuaderno_simulacion_h2v_amonia_ejecutado.ipynb` contains the entire techno-economic simulation pipeline.

### Option 1: Execute via VS Code or Jupyter Lab
1.  Open the repository folder in **VS Code**.
2.  Open `cuaderno_simulacion_h2v_amonia_ejecutado.ipynb`.
3.  Select the virtual environment **`.venv`** in the upper-right corner as your Jupyter kernel.
4.  Click **"Run All"**.

### Option 2: Automatic CLI Execution
A shell script `run_simulacion.sh` is provided. Running this in your terminal activates the virtual environment and automatically executes all cells of the notebook, saving the updated outputs in-place:
```bash
bash run_simulacion.sh
```

---

## 📊 Scientific Dashboards & Visualizations

The notebook is composed of 21 highly optimized cells, yielding a premium visual suite:

1.  **Figure 1 (Deterministic Cumulative Cash Flow)**: Visualizes capital recovery for the three Capex scenarios (*Base*, *Wind CAPEX Reduction*, and *Electrolyzer CAPEX Reduction*), marking the breakeven line ($FC = 0$).
2.  **Figure 1B (Stochastic Cash Flow Fan Chart - 10,000 Runs)**: Placed directly below Figure 1. It displays the cash flow evolution spectrum with confidence bands (IQR 50% and 80% CI) and payback annotations.
3.  **Figures 2 to 6 (Deterministic Comparisons)**: Analyzes initial CAPEX requirements, annual Revenue vs. OPEX comparisons, detailed OPEX component breakdowns, annual green ammonia production capacity, and discrete payback periods across scenarios.
4.  **Figure 7 (Payback Price Sensitivity)**: Parametric curves of capital recovery years across a price range from 400 to 900 USD/t.
5.  **Figure 19 (Stochastic Performance Dashboard)**: A comprehensive 5-panel dashboard:
    *   *Histogram & S-Curve* of final NPV at Year 30.
    *   *Histogram* of simple payback periods.
    *   *Tornado Sensitivity Diagram* mapping Pearson correlation coefficients ($r$) of input parameters on final NPV.
    *   *NPV Shaded Fan Chart* showing discounted cash flow pathways over the 30-year lifecycle at a 10% hurdle rate.
