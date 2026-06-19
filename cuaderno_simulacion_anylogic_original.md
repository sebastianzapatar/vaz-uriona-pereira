# Simulación Técnico-Económica de Hidrógeno Verde y Amoníaco (Parámetros Originales AnyLogic)

Este cuaderno implementa el modelo técnico-económico de una usina de hidrógeno verde y amoníaco en Brasil, replicando exactamente las ecuaciones y parámetros del modelo original de AnyLogic (`.alp`).

## Objetivos del cuaderno:
1. Evaluar los tres escenarios de inversión definidos en el modelo AnyLogic original.
2. Correr una simulación estocástica de **10,000 corridas de Monte Carlo** para evaluar el riesgo financiero.
3. Generar la gráfica de distribución de probabilidad (Histograma y Curva S) para identificar los escenarios del peor caso (P10), medio (P50) y mejor caso (P90).

---


## Escenarios de Simulación (Modelo AnyLogic Original)

El modelo original de AnyLogic evalúa la viabilidad del proyecto bajo tres escenarios deterministas de mercado y costos para una planta de **3 GW** con **8,000 horas anuales de operación**:

| Parámetro | Escenario Peor (P10) | Escenario Medio (P50) | Escenario Mejor (P90) |
|---|---:|---:|---:|
| **Costo Eólica Offshore ($/kW)** | 7170 | 6235 | 5300 |
| **Costo Electrolizador ($/kW)** | 720 | 600 | 480 |
| **Costo Haber-Bosch ($/kW)** | 0.0905 | 0.0787 | 0.0669 |
| **Precio de Venta de Amonía ($/t)** | 520 | 650 | 780 |
| **Uso de la Tierra ($)** | 17,302 | 15,729.24 | 14,156 |


```python
# Importación de librerías para análisis de datos y gráficos
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns

# Configuración de pandas y graficación
pd.set_option('display.float_format', lambda x: f'{x:,.2f}')
plt.rcParams['figure.figsize'] = (12, 6)
plt.rcParams['axes.grid'] = True
sns.set_theme(style="whitegrid")

```


```python
# ==============================================================================================
# Definición de Escenarios de AnyLogic Original (P10, P50, P90)
# ==============================================================================================

SCENARIOS = {
    "Expected Case (P50)": {
        "precoVenda": 650,
        "potenciaGeradaKW": 3_000_000,
        "custoEolicaOffshore": 6235,
        "custoEletrolisador": 600,
        "custoHaberBosch": 0.0787,
        "UsodaTerra": 15729.24,
    },
    "Worst-Case (P10)": {
        "precoVenda": 520,
        "potenciaGeradaKW": 3_000_000,
        "custoEolicaOffshore": 7170,
        "custoEletrolisador": 720,
        "custoHaberBosch": 0.0905,
        "UsodaTerra": 17302,
    },
    "Best-Case (P90)": {
        "precoVenda": 780,
        "potenciaGeradaKW": 3_000_000,
        "custoEolicaOffshore": 5300,
        "custoEletrolisador": 480,
        "custoHaberBosch": 0.0669,
        "UsodaTerra": 14156,
    },
}


def compute_static_values(params):
    """
    Ecuaciones financieras originales del archivo AnyLogic (.alp)
    """
    potencia = params["potenciaGeradaKW"]
    preco = params["precoVenda"]
    custo_eolica = params["custoEolicaOffshore"]
    custo_eletrolisador = params["custoEletrolisador"]
    custo_haber = params["custoHaberBosch"]
    uso_terra = params["UsodaTerra"]

    # 1. Investimento Inicial (CAPEX)
    investimento_inicial = (
        potencia * custo_eolica
        + potencia * custo_eletrolisador
        + potencia * custo_haber
        + uso_terra
    )

    # 2. Custos Operacionais O&M Anuales
    custo_eolica_operacional = 0.02 * (potencia * custo_eolica)
    custo_eletrolisador_operacional = 0.025 * (potencia * custo_eletrolisador)
    custo_haber_operacional = 0.01 * (potencia * custo_haber)

    # 3. Capacidade de Produção e Exportação
    capacidade_producao = 0.0001205 * potencia * 8000
    exportacao_amonia = 0.96 * capacidade_producao

    # 4. Receita Anual
    receita = capacidade_producao * preco

    # 5. Custo Operacional Total Anual
    custo_operacional = (
        custo_eolica_operacional
        + custo_eletrolisador_operacional
        + custo_haber_operacional
        + exportacao_amonia
    )

    return {
        "InvestimentoInicial": investimento_inicial,
        "CustoOperacional": custo_operacional,
        "CapacidadeProducao": capacidade_producao,
        "Receita": receita,
        "CustoEolicaOperacional": custo_eolica_operacional,
        "CustoEletrolisadorOperacional": custo_eletrolisador_operacional,
        "CustoHaberBoschOperacional": custo_haber_operacional,
        "ExportacaoAmonia": exportacao_amonia,
    }


def simulate(start=0, stop=30, dt=1, scenarios=SCENARIOS):
    rows = []
    for name, params in scenarios.items():
        values = compute_static_values(params)
        cash_flow = -values["InvestimentoInicial"]
        t = start
        while t <= stop + 1e-9:
            rows.append({
                "time": t,
                "Escenario": name,
                **params,
                **values,
                "FluxoDeCaixa": cash_flow,
                "FlujoNetoAnual": values["Receita"] - values["CustoOperacional"],
            })
            cash_flow += dt * (values["Receita"] - values["CustoOperacional"])
            t += dt
    return pd.DataFrame(rows)


def calculate_payback(df):
    output = []
    for name, group in df.groupby("Escenario"):
        group = group.sort_values("time")
        positive = group[group["FluxoDeCaixa"] >= 0]
        if positive.empty:
            payback = np.nan
        else:
            payback = positive.iloc[0]["time"]
        output.append({"Escenario": name, "Payback_aprox_anios": payback})
    return pd.DataFrame(output)


# Correr simulación inicial
df = simulate()
df.head()

```




<div>
<style scoped>
    .dataframe tbody tr th:only-of-type {
        vertical-align: middle;
    }

    .dataframe tbody tr th {
        vertical-align: top;
    }

    .dataframe thead th {
        text-align: right;
    }
</style>
<table border="1" class="dataframe">
  <thead>
    <tr style="text-align: right;">
      <th></th>
      <th>time</th>
      <th>Escenario</th>
      <th>precoVenda</th>
      <th>potenciaGeradaKW</th>
      <th>custoEolicaOffshore</th>
      <th>custoEletrolisador</th>
      <th>custoHaberBosch</th>
      <th>UsodaTerra</th>
      <th>InvestimentoInicial</th>
      <th>CustoOperacional</th>
      <th>CapacidadeProducao</th>
      <th>Receita</th>
      <th>CustoEolicaOperacional</th>
      <th>CustoEletrolisadorOperacional</th>
      <th>CustoHaberBoschOperacional</th>
      <th>ExportacaoAmonia</th>
      <th>FluxoDeCaixa</th>
      <th>FlujoNetoAnual</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th>0</th>
      <td>0</td>
      <td>Expected Case (P50)</td>
      <td>650</td>
      <td>3000000</td>
      <td>6235</td>
      <td>600</td>
      <td>0.08</td>
      <td>15,729.24</td>
      <td>20,505,251,829.24</td>
      <td>421,878,681.00</td>
      <td>2,892,000.00</td>
      <td>1,879,800,000.00</td>
      <td>374,100,000.00</td>
      <td>45,000,000.00</td>
      <td>2,361.00</td>
      <td>2,776,320.00</td>
      <td>-20,505,251,829.24</td>
      <td>1,457,921,319.00</td>
    </tr>
    <tr>
      <th>1</th>
      <td>1</td>
      <td>Expected Case (P50)</td>
      <td>650</td>
      <td>3000000</td>
      <td>6235</td>
      <td>600</td>
      <td>0.08</td>
      <td>15,729.24</td>
      <td>20,505,251,829.24</td>
      <td>421,878,681.00</td>
      <td>2,892,000.00</td>
      <td>1,879,800,000.00</td>
      <td>374,100,000.00</td>
      <td>45,000,000.00</td>
      <td>2,361.00</td>
      <td>2,776,320.00</td>
      <td>-19,047,330,510.24</td>
      <td>1,457,921,319.00</td>
    </tr>
    <tr>
      <th>2</th>
      <td>2</td>
      <td>Expected Case (P50)</td>
      <td>650</td>
      <td>3000000</td>
      <td>6235</td>
      <td>600</td>
      <td>0.08</td>
      <td>15,729.24</td>
      <td>20,505,251,829.24</td>
      <td>421,878,681.00</td>
      <td>2,892,000.00</td>
      <td>1,879,800,000.00</td>
      <td>374,100,000.00</td>
      <td>45,000,000.00</td>
      <td>2,361.00</td>
      <td>2,776,320.00</td>
      <td>-17,589,409,191.24</td>
      <td>1,457,921,319.00</td>
    </tr>
    <tr>
      <th>3</th>
      <td>3</td>
      <td>Expected Case (P50)</td>
      <td>650</td>
      <td>3000000</td>
      <td>6235</td>
      <td>600</td>
      <td>0.08</td>
      <td>15,729.24</td>
      <td>20,505,251,829.24</td>
      <td>421,878,681.00</td>
      <td>2,892,000.00</td>
      <td>1,879,800,000.00</td>
      <td>374,100,000.00</td>
      <td>45,000,000.00</td>
      <td>2,361.00</td>
      <td>2,776,320.00</td>
      <td>-16,131,487,872.24</td>
      <td>1,457,921,319.00</td>
    </tr>
    <tr>
      <th>4</th>
      <td>4</td>
      <td>Expected Case (P50)</td>
      <td>650</td>
      <td>3000000</td>
      <td>6235</td>
      <td>600</td>
      <td>0.08</td>
      <td>15,729.24</td>
      <td>20,505,251,829.24</td>
      <td>421,878,681.00</td>
      <td>2,892,000.00</td>
      <td>1,879,800,000.00</td>
      <td>374,100,000.00</td>
      <td>45,000,000.00</td>
      <td>2,361.00</td>
      <td>2,776,320.00</td>
      <td>-14,673,566,553.24</td>
      <td>1,457,921,319.00</td>
    </tr>
  </tbody>
</table>
</div>



## Resumen Numérico Determinista


```python
summary = (
    df.groupby("Escenario")
    .agg({
        "InvestimentoInicial": "first",
        "CustoOperacional": "first",
        "Receita": "first",
        "FlujoNetoAnual": "first",
        "CapacidadeProducao": "first",
    })
    .reset_index()
)
summary = summary.merge(calculate_payback(df), on="Escenario")
summary

```




<div>
<style scoped>
    .dataframe tbody tr th:only-of-type {
        vertical-align: middle;
    }

    .dataframe tbody tr th {
        vertical-align: top;
    }

    .dataframe thead th {
        text-align: right;
    }
</style>
<table border="1" class="dataframe">
  <thead>
    <tr style="text-align: right;">
      <th></th>
      <th>Escenario</th>
      <th>InvestimentoInicial</th>
      <th>CustoOperacional</th>
      <th>Receita</th>
      <th>FlujoNetoAnual</th>
      <th>CapacidadeProducao</th>
      <th>Payback_aprox_anios</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th>0</th>
      <td>Best-Case (P90)</td>
      <td>17,340,214,856.00</td>
      <td>356,778,327.00</td>
      <td>2,255,760,000.00</td>
      <td>1,898,981,673.00</td>
      <td>2,892,000.00</td>
      <td>10</td>
    </tr>
    <tr>
      <th>1</th>
      <td>Expected Case (P50)</td>
      <td>20,505,251,829.24</td>
      <td>421,878,681.00</td>
      <td>1,879,800,000.00</td>
      <td>1,457,921,319.00</td>
      <td>2,892,000.00</td>
      <td>15</td>
    </tr>
    <tr>
      <th>2</th>
      <td>Worst-Case (P10)</td>
      <td>23,670,288,802.00</td>
      <td>486,979,035.00</td>
      <td>1,503,840,000.00</td>
      <td>1,016,860,965.00</td>
      <td>2,892,000.00</td>
      <td>24</td>
    </tr>
  </tbody>
</table>
</div>



## Gráficas de los Escenarios Deterministas


```python
# Gráfica 1: Flujo de caja acumulado determinista
plt.figure(figsize=(12, 6))
for scenario, group in df.groupby("Escenario"):
    plt.plot(group["time"], group["FluxoDeCaixa"] / 1e9, marker="o", label=scenario, linewidth=2)

plt.axhline(0, color='red', linestyle='--', linewidth=1.5, label="Break-even Point")
plt.title("Cumulative Cash Flow Evolution (Original P10, P50, P90 Scenarios)", fontsize=14, pad=12)
plt.xlabel("Project Year", fontsize=11)
plt.ylabel("Cumulative Cash Flow (Billion USD / BRL)", fontsize=11)
plt.gca().yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f'{x:,.1f} B'))
plt.legend(frameon=True, facecolor='white')
plt.tight_layout()
plt.show()

# Gráfica 2: CAPEX comparado
plt.figure(figsize=(10, 5))
plot_df = summary.sort_values("InvestimentoInicial")
colors = ['#2ecc71', '#3498db', '#e74c3c']
plt.bar(plot_df["Escenario"], plot_df["InvestimentoInicial"] / 1e9, color=colors, width=0.5)
plt.title("Initial Investment Required (CAPEX) by Scenario", fontsize=13, pad=12)
plt.ylabel("Initial CAPEX (Billion)", fontsize=11)
plt.gca().yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f'{x:,.1f} B'))
plt.tight_layout()
plt.show()

```


    
![png](cuaderno_simulacion_anylogic_original_files/cuaderno_simulacion_anylogic_original_7_0.png)
    



    
![png](cuaderno_simulacion_anylogic_original_files/cuaderno_simulacion_anylogic_original_7_1.png)
    


## Simulación de Monte Carlo (10,000 ejecuciones)

Evaluamos la variabilidad e incertidumbre alrededor del **Escenario Base** usando distribuciones uniformes según los límites del modelo original:
- **Precio de venta**: ±20% ($520 - $780 / tonelada)
- **CAPEX eólico**: ±15% ($5,300 - $7,170 / kW)
- **CAPEX electrolizador**: ±20% ($480 - $720 / kW)
- **CAPEX Haber-Bosch**: ±15% ($0.0669 - $0.0905 / kW)
- **Uso de la tierra**: ±10% ($14,156 - $17,302)



```python
N_SIM = 10_000
HORIZON = 30
POTENCIA = 3_000_000

np.random.seed(42)  # Semilla fija para reproducibilidad matemática

# Muestreo uniforme de variables
preco_s  = np.random.uniform(520,    780,    N_SIM)   # Precio de venta
eolica_s = np.random.uniform(5_300,  7_170,  N_SIM)   # CAPEX eólico
eletro_s = np.random.uniform(480,    720,    N_SIM)   # CAPEX electrolizador
haber_s  = np.random.uniform(0.0669, 0.0905, N_SIM)   # CAPEX Haber-Bosch
terra_s  = np.random.uniform(14_156, 17_302, N_SIM)   # Terreno

cf_paths = np.zeros((N_SIM, HORIZON + 1))
produccion = 0.0001205 * POTENCIA * 8000

for i in range(N_SIM):
    # CAPEX Total
    capex = (POTENCIA * eolica_s[i] + POTENCIA * eletro_s[i] + POTENCIA * haber_s[i] + terra_s[i])
    
    # OPEX anual
    opex_OM = (0.020 * POTENCIA * eolica_s[i]
             + 0.025 * POTENCIA * eletro_s[i]
             + 0.010 * POTENCIA * haber_s[i])
    opex = opex_OM + 0.96 * produccion
    
    receita = produccion * preco_s[i]
    flujo_neto = receita - opex
    
    cf_paths[i, 0] = -capex
    for t in range(1, HORIZON + 1):
        cf_paths[i, t] = cf_paths[i, t - 1] + flujo_neto

cf_bn = cf_paths / 1e9
final_cf = cf_bn[:, -1]

```

## Gráfica de Distribución de Probabilidad

Generamos el histograma y la curva S (probabilidad acumulada) del Flujo de Caja Final en el Año 30. Identificamos los tres escenarios clave:
- **Peor escenario (P10)**: 10% de probabilidad de tener un valor menor o igual (Alto Riesgo)
- **Escenario medio (P50)**: Mediana de la simulación (50% de probabilidad)
- **Mejor escenario (P90)**: 90% de probabilidad de tener un valor menor (Optimista)



```python
p10_val = np.percentile(final_cf, 10)
mean_val = np.mean(final_cf)
p90_val = np.percentile(final_cf, 90)

print(f"Worst Scenario (10% Worst / P10): {p10_val:.2f} Billion")
print(f"Average Scenario (Mean): {mean_val:.2f} Billion")
print(f"Best Scenario (90% Best / P90): {p90_val:.2f} Billion")

# Configurar figura con dos paneles
fig, ax = plt.subplots(1, 2, figsize=(15, 6))

# Panel 1: Histograma (Distribución de Probabilidad)
sns.histplot(final_cf, kde=True, color='#4a69bd', ax=ax[0], bins=50)
ax[0].axvline(p10_val, color='red', linestyle='--', linewidth=1.5, label=f'Worst (P10) = {p10_val:.1f} B')
ax[0].axvline(mean_val, color='orange', linestyle='--', linewidth=1.5, label=f'Mean = {mean_val:.1f} B')
ax[0].axvline(p90_val, color='green', linestyle='--', linewidth=1.5, label=f'Best (P90) = {p90_val:.1f} B')
ax[0].set_title("Probability Distribution of Final Cash Flow (Year 30)", fontsize=12)
ax[0].set_xlabel("Cumulative Cash Flow (Billion)")
ax[0].set_ylabel("Frequency")
ax[0].legend()

# Panel 2: Curva S (Probabilidad Acumulada)
sns.ecdfplot(final_cf, color='#1e3799', ax=ax[1], linewidth=2)
ax[1].axvline(p10_val, color='red', linestyle='--', linewidth=1.5, label=f'Worst (P10)')
ax[1].axvline(mean_val, color='orange', linestyle='--', linewidth=1.5, label=f'Mean')
ax[1].axvline(p90_val, color='green', linestyle='--', linewidth=1.5, label=f'Best (P90)')
ax[1].axhline(0.1, color='gray', linestyle=':', alpha=0.7)
ax[1].axhline(0.5, color='gray', linestyle=':', alpha=0.7)
ax[1].axhline(0.9, color='gray', linestyle=':', alpha=0.7)
ax[1].set_title("S-Curve (Cumulative Distribution Function - CDF)", fontsize=12)
ax[1].set_xlabel("Cumulative Cash Flow (Billion)")
ax[1].set_ylabel("Cumulative Probability")
ax[1].legend()

plt.suptitle("Monte Carlo Risk Analysis (10,000 Simulations)", fontsize=16, fontweight='bold', y=1.02)
plt.tight_layout()
plt.show()

```

    Worst Scenario (10% Worst / P10): 13.60 Billion
    Average Scenario (Mean): 23.06 Billion
    Best Scenario (90% Best / P90): 32.54 Billion



    
![png](cuaderno_simulacion_anylogic_original_files/cuaderno_simulacion_anylogic_original_11_1.png)
    


## Gráfica de Bandas Estocásticas (Fan Chart)

Muestra la evolución del flujo de caja acumulado a lo largo de los 30 años del proyecto con sus respectivos intervalos de confianza estocásticos.


```python
years = np.arange(0, HORIZON + 1)
mean_cf = np.mean(cf_bn, axis=0)
p50_cf  = np.percentile(cf_bn, 50, axis=0)
p25_cf  = np.percentile(cf_bn, 25, axis=0)
p75_cf  = np.percentile(cf_bn, 75, axis=0)
p10_cf  = np.percentile(cf_bn, 10, axis=0)
p90_cf  = np.percentile(cf_bn, 90, axis=0)

plt.figure(figsize=(12, 6))
plt.fill_between(years, p10_cf, p90_cf, color='#6a83c8', alpha=0.20, label='80% CI (P10 – P90)')
plt.fill_between(years, p25_cf, p75_cf, color='#4a69bd', alpha=0.45, label='50% IQR (P25 – P75)')

plt.plot(years, mean_cf, color='#1e3799', linewidth=2.8, label='Mean')
plt.plot(years, p50_cf, color='#1e3799', linewidth=1.2, linestyle='--', alpha=0.7, label='Median (P50)')
plt.axhline(0, color='red', linestyle=':', linewidth=2, label='Break-even Point (CF = 0)')

plt.title('Stochastic Spectrum of Cumulative Cash Flow (10,000 Monte Carlo Scenarios)', fontsize=13, pad=12)
plt.xlabel('Project Year', fontsize=11)
plt.ylabel('Cumulative Cash Flow (Billion)', fontsize=11)
plt.xticks(np.arange(0, HORIZON + 1, 2))
plt.gca().yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f'{x:,.1f} B'))
plt.legend(loc='upper left')
plt.tight_layout()
plt.show()

```


    
![png](cuaderno_simulacion_anylogic_original_files/cuaderno_simulacion_anylogic_original_13_0.png)
    

