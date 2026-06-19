# Techno-Economic Simulation of a Green Hydrogen and Ammonia Production Plant

This repository implements a **techno-economic simulation model** in Python to evaluate the financial feasibility of a large-scale green hydrogen and ammonia production facility in Ceará, Brazil. The model is replicated directly from the original dynamic simulation model in AnyLogic (`.alp`).

To evaluate capital cost sensitivity and market volatility, the model runs a **10,000-run stochastic Monte Carlo simulation** alongside traditional deterministic scenario evaluations.

---

## 📋 Context and Base Model Assumptions (AnyLogic Original)

The engineering and economic design of the facility is based on the following parameters:

*   **Installed Plant Capacity ($P$)**: 3 GW (3,000,000 kW) alimented by offshore wind energy.
*   **Annual Operating Hours ($H$)**: **8,000 hours** (due to the high-efficiency offshore wind factor in Brazil).
*   **Ammonia Conversion Factor**: 0.0001205 metric tons of green ammonia per kW per hour.
*   **Port Logistics Efficiency**: **96%** (reflecting a 4% logisitical loss).
*   **Land Use Cost ($C_{\text{land}}$)**: \$15,729.24 (fixed).

### Ecuaciones Financieras / Financial Equations:

1.  **CAPEX (Investment)**:
    $$CAPEX = (P \times C_{\text{wind}}) + (P \times C_{\text{electrolyzer}}) + (P \times C_{\text{haber-bosch}}) + C_{\text{land}}$$
2.  **Annual Production**:
    $$\text{Production} = 0.0001205 \times P \times 8000 = 2,892,000\text{ t/year}$$
3.  **Annual Exports**:
    $$\text{Export} = 0.96 \times \text{Production} = 2,776,320\text{ t/year}$$
4.  **OPEX (Annual Operating Cost)**:
    $$OPEX = (2\% \times P \times C_{\text{wind}}) + (2.5\% \times P \times C_{\text{electrolyzer}}) + (1\% \times P \times C_{\text{haber-bosch}}) + (0.96 \times \text{Production})$$
5.  **Euler Cash Flow Integration**:
    $$FC_0 = -CAPEX$$
    $$FC_t = FC_{t-1} + (\text{Production} \times P_{\text{selling}} - OPEX)$$

---

## 🚀 Key Deliverables

This repository contains the following components:

### 1. Interactive Web Dashboard ([index.html](file:///Users/sebastianzapata/Library/CloudStorage/OneDrive-UniversidadEIA/2026-01/vaz%20uriona/index.html))
A premium, responsive front-end dashboard detailing the model:
*   **Multi-language switcher**: Instantly toggle between **Spanish (ES)**, **English (EN)**, and **Portuguese (PT)**.
*   **Interactive Simulator**: Adjust CAPEX costs (wind, electrolyzer, Haber-Bosch) and selling prices in real-time via slider controls.
*   **Real-time Charting**: View the 30-year cumulative cash flow curve and payback updates dynamically using Chart.js.
*   **LaTeX Rendering**: Financial formulas are formatted beautifully using MathJax.

### 2. AnyLogic Parameter Replication Notebook ([cuaderno_simulacion_anylogic_original.ipynb](file:///Users/sebastianzapata/Library/CloudStorage/OneDrive-UniversidadEIA/2026-01/vaz%20uriona/cuaderno_simulacion_anylogic_original.ipynb))
The main Python implementation containing the entire data pipeline:
*   **Deterministic Evaluation**: Computes the exact metrics for the original P10, P50, and P90 static scenarios.
*   **Monte Carlo Core**: Runs 10,000 independent stochastical iterations.
*   **Bilingual Translation**: Fully translated plots, legends, and axes in English.

---

## 📊 Monte Carlo Simulation & Scenario Selection

To evaluate combined uncertainty, we run **10,000 stochastical iterations** using continuous **Uniform Probability Distributions** around the base parameters:
*   **Ammonia Selling Price**: $Uniform(520, 780)$ USD/t ($\pm 20\%$)
*   **Wind Offshore CAPEX**: $Uniform(5300, 7170)$ USD/kW ($\pm 15\%$)
*   **Electrolyzer CAPEX**: $Uniform(480, 720)$ USD/kW ($\pm 20\%$)
*   **Haber-Bosch CAPEX**: $Uniform(0.0669, 0.0905)$ USD/kW ($\pm 15\%$)
*   **Land Use Cost**: $Uniform(14156, 17302)$ USD ($\pm 10\%$)

### Selection Criterias for the 3 Key Scenarios:
From the resulting vector of Cumulative Cash Flows at **Year 30**, we extract three benchmarks:

1.  **Worst-Case Scenario (P10)**:
    *   *Definition*: The 10th percentile. There is a **90% probability** of achieving a final cumulative cash flow equal to or greater than this value.
    *   *Result*: **\$13.60 Billion (USD/BRL)**.
2.  **Average Scenario (Mean)**:
    *   *Definition*: The arithmetic mean. Represents the expected mathematical value of the project under all combinations of risk.
    *   *Result*: **\$23.06 Billion (USD/BRL)**.
3.  **Best-Case Scenario (P90)**:
    *   *Definition*: The 90th percentile. Represents the highly optimistic upper limit with only a **10% probability** of being reached or exceeded.
    *   *Result*: **\$32.54 Billion (USD/BRL)**.

---

## 🛠️ How to Run

### Local Web Dashboard
Simply open [index.html](file:///Users/sebastianzapata/Library/CloudStorage/OneDrive-UniversidadEIA/2026-01/vaz%20uriona/index.html) in any modern web browser. It is fully self-contained (HTML, CSS, JS) and requires no local servers or dependencies.

### Jupyter Notebook
1.  Open the folder in VS Code or Jupyter Lab.
2.  Select the Python `.venv` virtual environment as your kernel.
3.  Run all cells in [cuaderno_simulacion_anylogic_original.ipynb](file:///Users/sebastianzapata/Library/CloudStorage/OneDrive-UniversidadEIA/2026-01/vaz%20uriona/cuaderno_simulacion_anylogic_original.ipynb).
