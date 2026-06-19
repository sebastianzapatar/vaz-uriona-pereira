# Simulación técnico-económica de una usina de hidrógeno verde y amoníaco

Este cuaderno permite correr una versión en Python del modelo extraído desde AnyLogic (`.alp`) para evaluar tres escenarios de inversión asociados a la producción de hidrógeno verde con energía eólica offshore y exportación mediante amoníaco.

El modelo representa principalmente:

- inversión inicial por escenario;
- costos operacionales;
- capacidad de producción;
- ingresos anuales;
- flujo de caja acumulado;
- periodo de recuperación de la inversión (*payback*).

> Nota: el modelo fue construido a partir de las ecuaciones disponibles en el archivo `.alp`. Las gráficas son una reconstrucción analítica para facilitar el análisis en Python.



## Contexto del modelo

La tesis propone una usina de hidrógeno verde en Brasil usando energía eólica offshore y exportación por conversión a amoníaco. En el documento se reporta una planta de 3 GW, operación anual de 8.000 horas y una producción estimada cercana a 2,8 millones de toneladas de amoníaco verde al año. También se reporta un área terrestre de 175.182 m² y 457 km² en el mar, con eficiencia de layout de 85,71%.

> **Nota de ajuste económico en USD**: En la tesis original, se asumieron 8,000 horas anuales de operación (un factor de capacidad del 91.3%, lo cual es irreal para energía eólica offshore) combinadas con costos en reales tratados como dólares. Para lograr una simulación en USD coherente con proyectos reales de la literatura internacional, este cuaderno ajusta el factor de capacidad a un valor realista de **45.2% (3,960 horas de operación anual)** y convierte los costos de BRL a USD usando la tasa de cambio de **5.57 BRL/USD**. Esto alinea el periodo de recuperación de la inversión (payback) a un rango realista de **~5 años** para el escenario base.

En este cuaderno se analizan tres escenarios:

| Escenario | Descripción | Costo eólica offshore (BRL/kW) | Costo electrolizador (BRL/kW) |
|---|---:|---:|---:|
| Base | Costos actuales/base | 6235 | 600 |
| Reducción CAPEX eólico | Menor costo de eólica offshore | 3200 | 600 |
| Reducción CAPEX electrolizador | Menor costo del electrolizador | 6235 | 243 |



```python
# Importación de librerías esenciales para el análisis técnico-económico
import pandas as pd      # Para la manipulación, formateo y análisis de datos en tablas (DataFrames)
import numpy as np       # Para cálculos numéricos optimizados y generación de arreglos y rangos
import matplotlib.pyplot as plt  # Para la visualización gráfica de resultados y análisis de sensibilidad

# Configuración estética para mejorar la visualización de los datos y gráficas
pd.set_option('display.float_format', lambda x: f'{x:,.2f}')  # Formato con separadores de miles y dos decimales
plt.rcParams['figure.figsize'] = (10, 5)                      # Tamaño predeterminado de las figuras (10x5 pulgadas)
plt.rcParams['axes.grid'] = True                             # Mostrar cuadrícula de fondo en los gráficos para mejor legibilidad

```


```python
# ==============================================================================================
# Parámetros y simulación del modelo técnico-económico de H2V y Amoníaco
# ==============================================================================================

# Unidad de tiempo base para la simulación
TIME_UNIT = "Year"

# Tasa de cambio BRL a USD (de la tesis, pág. 101)
BRL_USD = 5.57

# Horas de operación anuales (ajustadas a un factor de capacidad realista de 45.2% para eólica offshore)
HORAS_OPERACION = 3960

# Definición de escenarios de inversión y sus parámetros técnicos y de costos
# Los valores de CAPEX eólico y electrolizador se convierten de BRL a USD
# El CAPEX de Haber-Bosch se corrige multiplicando el costo por hora por 8,000 y se convierte a USD
SCENARIOS = {
    "Expected Case (P50)": {
        "precoVenda": 650,                # Precio de venta estimado de la amonía (USD/tonelada)
        "potenciaGeradaKW": 3_000_000,    # Potencia instalada eólica offshore (3 GW = 3,000,000 kW)
        "custoEolicaOffshore": 6235 / BRL_USD,      # CAPEX de energía eólica offshore (USD/kW)
        "custoEletrolisador": 600 / BRL_USD,        # CAPEX del electrolizador (USD/kW)
        "custoHaberBosch": 0.0787 * 8000 / BRL_USD, # CAPEX Haber-Bosch (USD/kW) — Corregido y convertido a USD
        "UsodaTerra": 15729.24 / BRL_USD,           # Costo anual o inversión asociada al uso de tierra (USD)
    },
    "Worst-Case (P10)": {
        "precoVenda": 520,
        "potenciaGeradaKW": 3_000_000,
        "custoEolicaOffshore": 7170 / BRL_USD,      # CAPEX eólico offshore máximo
        "custoEletrolisador": 720 / BRL_USD,        # CAPEX electrolizador máximo
        "custoHaberBosch": 0.0905 * 8000 / BRL_USD, # CAPEX Haber-Bosch máximo — Corregido y convertido a USD
        "UsodaTerra": 17302 / BRL_USD,              # Uso de tierra máximo
    },
    "Best-Case (P90)": {
        "precoVenda": 780,
        "potenciaGeradaKW": 3_000_000,
        "custoEolicaOffshore": 5300 / BRL_USD,      # CAPEX eólico offshore mínimo
        "custoEletrolisador": 480 / BRL_USD,        # CAPEX electrolizador mínimo
        "custoHaberBosch": 0.0669 * 8000 / BRL_USD, # CAPEX Haber-Bosch mínimo — Corregido y convertido a USD
        "UsodaTerra": 14156 / BRL_USD,              # Uso de tierra mínimo
    },
}


def compute_static_values(params):
    """
    Calcula la inversión inicial, los costos operacionales anuales por componentes,
    la capacidad de producción de amoníaco y los ingresos por ventas para un escenario dado.
    """
    potencia = params["potenciaGeradaKW"]
    preco = params["precoVenda"]
    custo_eolica = params["custoEolicaOffshore"]
    custo_eletrolisador = params["custoEletrolisador"]
    custo_haber = params["custoHaberBosch"]
    uso_terra = params["UsodaTerra"]

    # 1. Inversión Inicial (CAPEX Total): Suma de inversiones en eólica, electrolizador, Haber-Bosch e inversión en tierra
    investimento_inicial = (
        potencia * custo_eolica
        + potencia * custo_eletrolisador
        + potencia * custo_haber
        + uso_terra
    )

    # 2. Costos de Operación y Mantenimiento Anuales (OPEX):
    # - Eólico: 2.0% del CAPEX eólico por año
    # - Electrolizador: 2.5% del CAPEX del electrolizador por año
    # - Haber-Bosch: 1.0% del CAPEX de Haber-Bosch por año
    custo_eolica_operacional = 0.02 * (potencia * custo_eolica)
    custo_eletrolisador_operacional = 0.025 * (potencia * custo_eletrolisador)
    custo_haber_operacional = 0.01 * (potencia * custo_haber)

    # 3. Capacidad de Producción y Exportación de Amoníaco:
    # - Producción máxima anual: HORAS_OPERACION de operación a factor de capacidad eólica offshore, 
    #   con una tasa de conversión de 0.0001205 t de amoníaco por kW/h
    capacidade_producao = 0.0001205 * potencia * HORAS_OPERACION
    # - Exportación efectiva: Se estima que el 96% de la amonía producida se exporta exitosamente
    exportacao_amonia = 0.96 * capacidade_producao
    
    # 4. Ingresos Anuales (Ingreso Total): Amoníaco producido multiplicado por el precio de venta unitario
    receita = capacidade_producao * preco

    # 5. Costo Operacional Total Anual: Sumatoria de los costos operativos individuales y costos de exportación/logística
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
    """
    Ejecuta una simulación temporal (usando el método de integración de Euler con paso dt)
    para rastrear el Flujo de Caja Acumulado (FluxoDeCaixa) a lo largo del tiempo de vida del proyecto (e.g., 30 años).
    """
    rows = []

    for scenario_name, params in scenarios.items():
        # Calcular los valores estáticos y operacionales para este escenario
        values = compute_static_values(params)
        
        # Flujo de caja inicial en el año 0: salida neta de la inversión inicial total (CAPEX)
        cash_flow = -values["InvestimentoInicial"]
        t = start

        # Simulación paso a paso a lo largo del horizonte de tiempo
        while t <= stop + 1e-9:
            rows.append({
                "time": t,
                "Escenario": scenario_name,
                **params,
                **values,
                "FluxoDeCaixa": cash_flow,  # Flujo acumulado en el año t
                "FlujoNetoAnual": values["Receita"] - values["CustoOperacional"],  # Flujo neto que ingresa cada año
            })
            # Método de Euler: El flujo de caja acumulado aumenta en función del flujo neto anual y el paso del tiempo dt
            cash_flow += dt * (values["Receita"] - values["CustoOperacional"])
            t += dt

    return pd.DataFrame(rows)


def calculate_payback(df):
    """
    Calcula el período de recuperación de la inversión (Payback) para cada escenario.
    Identifica el primer año simulado en el que el flujo de caja acumulado se vuelve mayor o igual a cero.
    """
    output = []
    for scenario, group in df.groupby("Escenario"):
        group = group.sort_values("time")
        # Filtrar registros donde el flujo de caja acumulado ya se recuperó (es no-negativo)
        positive = group[group["FluxoDeCaixa"] >= 0]
        if positive.empty:
            payback = np.nan  # Si el proyecto no recupera inversión en 30 años, se asigna NaN
        else:
            payback = positive.iloc[0]["time"]  # Tomar el primer año donde se supera el umbral
        output.append({"Escenario": scenario, "Payback_aprox_anios": payback})
    return pd.DataFrame(output)


# Ejecución de la simulación principal con horizonte de 0 a 30 años y paso anual (dt = 1)
df = simulate(start=0, stop=30, dt=1)
# Visualización rápida de los primeros registros simulados del flujo de caja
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
      <td>1,119.39</td>
      <td>107.72</td>
      <td>113.03</td>
      <td>2,823.92</td>
      <td>4,020,433,703.63</td>
      <td>80,007,671.58</td>
      <td>1,431,540.00</td>
      <td>930,501,000.00</td>
      <td>67,163,375.22</td>
      <td>8,078,994.61</td>
      <td>3,391,023.34</td>
      <td>1,374,278.40</td>
      <td>-4,020,433,703.63</td>
      <td>850,493,328.42</td>
    </tr>
    <tr>
      <th>1</th>
      <td>1</td>
      <td>Expected Case (P50)</td>
      <td>650</td>
      <td>3000000</td>
      <td>1,119.39</td>
      <td>107.72</td>
      <td>113.03</td>
      <td>2,823.92</td>
      <td>4,020,433,703.63</td>
      <td>80,007,671.58</td>
      <td>1,431,540.00</td>
      <td>930,501,000.00</td>
      <td>67,163,375.22</td>
      <td>8,078,994.61</td>
      <td>3,391,023.34</td>
      <td>1,374,278.40</td>
      <td>-3,169,940,375.21</td>
      <td>850,493,328.42</td>
    </tr>
    <tr>
      <th>2</th>
      <td>2</td>
      <td>Expected Case (P50)</td>
      <td>650</td>
      <td>3000000</td>
      <td>1,119.39</td>
      <td>107.72</td>
      <td>113.03</td>
      <td>2,823.92</td>
      <td>4,020,433,703.63</td>
      <td>80,007,671.58</td>
      <td>1,431,540.00</td>
      <td>930,501,000.00</td>
      <td>67,163,375.22</td>
      <td>8,078,994.61</td>
      <td>3,391,023.34</td>
      <td>1,374,278.40</td>
      <td>-2,319,447,046.79</td>
      <td>850,493,328.42</td>
    </tr>
    <tr>
      <th>3</th>
      <td>3</td>
      <td>Expected Case (P50)</td>
      <td>650</td>
      <td>3000000</td>
      <td>1,119.39</td>
      <td>107.72</td>
      <td>113.03</td>
      <td>2,823.92</td>
      <td>4,020,433,703.63</td>
      <td>80,007,671.58</td>
      <td>1,431,540.00</td>
      <td>930,501,000.00</td>
      <td>67,163,375.22</td>
      <td>8,078,994.61</td>
      <td>3,391,023.34</td>
      <td>1,374,278.40</td>
      <td>-1,468,953,718.37</td>
      <td>850,493,328.42</td>
    </tr>
    <tr>
      <th>4</th>
      <td>4</td>
      <td>Expected Case (P50)</td>
      <td>650</td>
      <td>3000000</td>
      <td>1,119.39</td>
      <td>107.72</td>
      <td>113.03</td>
      <td>2,823.92</td>
      <td>4,020,433,703.63</td>
      <td>80,007,671.58</td>
      <td>1,431,540.00</td>
      <td>930,501,000.00</td>
      <td>67,163,375.22</td>
      <td>8,078,994.61</td>
      <td>3,391,023.34</td>
      <td>1,374,278.40</td>
      <td>-618,460,389.94</td>
      <td>850,493,328.42</td>
    </tr>
  </tbody>
</table>
</div>



## Resumen numérico del modelo


```python
# ==============================================================================================
# Generación del resumen numérico final del modelo técnico-económico
# ==============================================================================================

# Agrupar los resultados de la simulación por escenario y obtener sus parámetros económicos iniciales
summary = (
    df.groupby("Escenario")
    .agg({
        "InvestimentoInicial": "first",    # CAPEX Total
        "CustoOperacional": "first",       # OPEX Total Anual
        "Receita": "first",                # Ingresos Anuales Totales
        "FlujoNetoAnual": "first",         # Flujo Neto Anual (Ingresos - OPEX)
        "CapacidadeProducao": "first",     # Capacidad máxima de producción anual de Amoníaco
    })
    .reset_index()
)

# Integrar el cálculo del payback aproximado en años para cada uno de los escenarios evaluados
summary = summary.merge(calculate_payback(df), on="Escenario")
# Visualización final de la tabla comparativa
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
      <td>3,401,366,993.90</td>
      <td>67,811,621.31</td>
      <td>1,116,601,200.00</td>
      <td>1,048,789,578.69</td>
      <td>1,431,540.00</td>
      <td>4</td>
    </tr>
    <tr>
      <th>1</th>
      <td>Expected Case (P50)</td>
      <td>4,020,433,703.63</td>
      <td>80,007,671.58</td>
      <td>930,501,000.00</td>
      <td>850,493,328.42</td>
      <td>1,431,540.00</td>
      <td>5</td>
    </tr>
    <tr>
      <th>2</th>
      <td>Worst-Case (P10)</td>
      <td>4,639,500,413.29</td>
      <td>92,203,721.85</td>
      <td>744,400,800.00</td>
      <td>652,197,078.15</td>
      <td>1,431,540.00</td>
      <td>8</td>
    </tr>
  </tbody>
</table>
</div>



## Gráficas principales


```python
# Gráfica 1: Evolución temporal del Flujo de Caja Acumulado por escenario
# Permite identificar de forma visual el año exacto de recuperación de la inversión (cruce con el eje Y = 0)
for scenario, group in df.groupby("Escenario"):
    plt.plot(group["time"], group["FluxoDeCaixa"] / 1e9, marker="o", label=scenario)

plt.axhline(0, color='red', linestyle='--', linewidth=1, label="Break-even Point") # Línea de referencia en Y = 0
plt.title("Cumulative Cash Flow Evolution by Scenario")
plt.xlabel("Time (Years)")
plt.ylabel("Cumulative Cash Flow (Billion USD)")
plt.legend()
plt.show()

```


    
![png](cuaderno_simulacion_h2v_amonia_ejecutado_files/cuaderno_simulacion_h2v_amonia_ejecutado_7_0.png)
    



```python
# Gráfica 2: Comparación directa de la Inversión Inicial Requerida (CAPEX) por escenario
# Permite cuantificar el impacto de la reducción tecnológica del CAPEX eólico y del electrolizador
plot_df = summary.sort_values("InvestimentoInicial")
plt.bar(plot_df["Escenario"], plot_df["InvestimentoInicial"] / 1e9, color=['#e74c3c', '#3498db', '#2ecc71'])
plt.title("Total Initial Investment (CAPEX) by Scenario")
plt.ylabel("Initial Investment (Billion USD)")
plt.xticks(rotation=20, ha="right")
plt.show()

```


    
![png](cuaderno_simulacion_h2v_amonia_ejecutado_files/cuaderno_simulacion_h2v_amonia_ejecutado_8_0.png)
    



```python
# Gráfica 3: Comparativa de Ingresos Anuales vs Costos Operacionales Anuales (OPEX)
# Muestra visualmente el margen bruto anual de la usina bajo cada escenario evaluado
rev_cost = summary.set_index("Escenario")[["Receita", "CustoOperacional"]] / 1e9
rev_cost.columns = ["Annual Revenue", "Annual Operating Cost (OPEX)"]
rev_cost.plot(kind="bar", color=['#2ecc71', '#e74c3c'])
plt.title("Annual Revenue vs. Operating Costs")
plt.ylabel("Annual Value (Billion USD/year)")
plt.xlabel("")
plt.xticks(rotation=20, ha="right")
plt.show()

```


    
![png](cuaderno_simulacion_h2v_amonia_ejecutado_files/cuaderno_simulacion_h2v_amonia_ejecutado_9_0.png)
    



```python
# Gráfica 4: Composición detallada del Costo Operacional Anual (OPEX)
# Permite identificar qué factores de operación dominan o impactan más en el flujo de caja continuo
component_cols = [
    "CustoEolicaOperacional",
    "CustoEletrolisadorOperacional",
    "CustoHaberBoschOperacional",
    "ExportacaoAmonia",
]
components = df.groupby("Escenario")[component_cols].first() / 1e9
components = components.rename(columns={
    "CustoEolicaOperacional": "Wind O&M Cost",
    "CustoEletrolisadorOperacional": "Electrolyzer O&M Cost",
    "CustoHaberBoschOperacional": "Haber-Bosch O&M Cost",
    "ExportacaoAmonia": "Export Logistics Cost"
})
components.plot(kind="bar", stacked=True, colormap="viridis")
plt.title("Detailed Composition of Annual Operating Costs")
plt.ylabel("Annual Operating Cost (Billion USD/year)")
plt.xlabel("")
plt.xticks(rotation=20, ha="right")
plt.legend(title="Cost Components", bbox_to_anchor=(1.02, 1), loc="upper left")
plt.show()

```


    
![png](cuaderno_simulacion_h2v_amonia_ejecutado_files/cuaderno_simulacion_h2v_amonia_ejecutado_10_0.png)
    



```python
# Gráfica 5: Capacidad máxima de producción anual de amoníaco verde
# Los tres escenarios de simulación mantienen la misma capacidad al basarse en la misma potencia de 3 GW
prod = summary.sort_values("CapacidadeProducao")
plt.bar(prod["Escenario"], prod["CapacidadeProducao"] / 1e6, color="#9b59b6")
plt.title("Annual Production and Export Capacity of Green Ammonia")
plt.ylabel("Million Metric Tons/Year")
plt.xticks(rotation=20, ha="right")
plt.show()

```


    
![png](cuaderno_simulacion_h2v_amonia_ejecutado_files/cuaderno_simulacion_h2v_amonia_ejecutado_11_0.png)
    



```python
# Gráfica 6: Período de recuperación aproximado (Payback) para cada escenario
# Revela de forma simple cuál inversión genera un retorno financiero más rápido para el inversionista
payback = calculate_payback(df)
plt.bar(payback["Escenario"], payback["Payback_aprox_anios"], color=['#34495e', '#1abc9c', '#f1c40f'])
plt.title("Estimated Investment Payback Period")
plt.ylabel("Time (Years)")
plt.xticks(rotation=20, ha="right")
plt.show()

# Imprimir la tabla de paybacks
payback

```


    
![png](cuaderno_simulacion_h2v_amonia_ejecutado_files/cuaderno_simulacion_h2v_amonia_ejecutado_12_0.png)
    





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
      <th>Payback_aprox_anios</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th>0</th>
      <td>Best-Case (P90)</td>
      <td>4</td>
    </tr>
    <tr>
      <th>1</th>
      <td>Expected Case (P50)</td>
      <td>5</td>
    </tr>
    <tr>
      <th>2</th>
      <td>Worst-Case (P10)</td>
      <td>8</td>
    </tr>
  </tbody>
</table>
</div>




```python
# ==============================================================================================
# Análisis de Sensibilidad: Variación del Payback ante fluctuaciones del Precio de la Amonía
# ==============================================================================================

# Rango de precios de venta de la amonía para evaluar (desde 400 hasta 900 USD/tonelada, a pasos de 50 USD)
prices = np.arange(400, 901, 50)
rows = []

for price in prices:
    # Re-parametrizar temporalmente los escenarios con el precio de venta actual
    scenarios_price = {
        name: {**params, "precoVenda": price}
        for name, params in SCENARIOS.items()
    }
    # Correr la simulación con el nuevo set de precios
    sim_price = simulate(start=0, stop=30, dt=1, scenarios=scenarios_price)
    # Calcular el payback correspondiente bajo cada escenario
    pb = calculate_payback(sim_price)
    pb["PrecioVenta"] = price
    rows.append(pb)

# Unificar los resultados de sensibilidad en un DataFrame único para graficar y pivotar
sensitivity_df = pd.concat(rows, ignore_index=True)

# Graficar las curvas de sensibilidad de payback para cada escenario
for scenario, group in sensitivity_df.groupby("Escenario"):
    plt.plot(group["PrecioVenta"], group["Payback_aprox_anios"], marker="o", label=scenario)

plt.title("Payback Period Sensitivity to Selling Price Variations")
plt.xlabel("Ammonia Selling Price (USD/metric ton)")
plt.ylabel("Approximate Payback (Years)")
plt.legend()
plt.show()

# Mostrar la tabla dinámica del impacto del precio de la amonía en los años de payback por escenario
sensitivity_df.pivot(index="PrecioVenta", columns="Escenario", values="Payback_aprox_anios")

```


    
![png](cuaderno_simulacion_h2v_amonia_ejecutado_files/cuaderno_simulacion_h2v_amonia_ejecutado_13_0.png)
    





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
      <th>Escenario</th>
      <th>Best-Case (P90)</th>
      <th>Expected Case (P50)</th>
      <th>Worst-Case (P10)</th>
    </tr>
    <tr>
      <th>PrecioVenta</th>
      <th></th>
      <th></th>
      <th></th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th>400</th>
      <td>7</td>
      <td>9</td>
      <td>10</td>
    </tr>
    <tr>
      <th>450</th>
      <td>6</td>
      <td>8</td>
      <td>9</td>
    </tr>
    <tr>
      <th>500</th>
      <td>6</td>
      <td>7</td>
      <td>8</td>
    </tr>
    <tr>
      <th>550</th>
      <td>5</td>
      <td>6</td>
      <td>7</td>
    </tr>
    <tr>
      <th>600</th>
      <td>5</td>
      <td>6</td>
      <td>7</td>
    </tr>
    <tr>
      <th>650</th>
      <td>4</td>
      <td>5</td>
      <td>6</td>
    </tr>
    <tr>
      <th>700</th>
      <td>4</td>
      <td>5</td>
      <td>6</td>
    </tr>
    <tr>
      <th>750</th>
      <td>4</td>
      <td>5</td>
      <td>5</td>
    </tr>
    <tr>
      <th>800</th>
      <td>4</td>
      <td>4</td>
      <td>5</td>
    </tr>
    <tr>
      <th>850</th>
      <td>3</td>
      <td>4</td>
      <td>5</td>
    </tr>
    <tr>
      <th>900</th>
      <td>3</td>
      <td>4</td>
      <td>4</td>
    </tr>
  </tbody>
</table>
</div>




```python
# ==============================================================================================
# Exportación de Resultados
# ==============================================================================================

# Nombre del archivo CSV donde se consolidarán los flujos y simulaciones de los 30 años de horizontes
output_path = "resultados_simulacion_h2v_amonia.csv"

# Guardar a archivo CSV (excluyendo el índice numérico automático de Pandas)
df.to_csv(output_path, index=False)
print(f"Archivo exportado exitosamente: {output_path}")

```

    Archivo exportado exitosamente: resultados_simulacion_h2v_amonia.csv



```python
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
N_SIM = 10_000
HORIZON = 30
POTENCIA = 3_000_000
BRL_USD = 5.57
HORAS_OPERACION = 3960
np.random.seed(42)  # Semilla fija para reproducibilidad matemática
# Muestreo aleatorio de variables (variaciones alrededor del escenario Base en USD)
preco_s  = np.random.uniform(520,    780,    N_SIM)   # Precio amonía USD/t (±20%)
eolica_s = np.random.uniform(5_300,  7_170,  N_SIM) / BRL_USD   # CAPEX eólico USD/kW (±15%)
eletro_s = np.random.uniform(480,    720,    N_SIM) / BRL_USD   # CAPEX electrolizador USD/kW (±20%)
haber_s  = np.random.uniform(0.0669, 0.0905, N_SIM) * 8000 / BRL_USD   # CAPEX Haber-Bosch USD/kW — Corregido y convertido
terra_s  = np.random.uniform(14_156, 17_302, N_SIM) / BRL_USD   # Uso de tierra USD (±10%)
cf_paths = np.zeros((N_SIM, HORIZON + 1))
produccion = 0.0001205 * POTENCIA * HORAS_OPERACION
for i in range(N_SIM):
    # Inversión inicial (CAPEX)
    capex = (POTENCIA * eolica_s[i] + POTENCIA * eletro_s[i] + POTENCIA * haber_s[i] + terra_s[i])
    
    # Costo operacional (OPEX)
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
years = np.arange(0, HORIZON + 1)
mean_cf = np.mean(cf_bn, axis=0)
p50_cf  = np.percentile(cf_bn, 50, axis=0)
p25_cf  = np.percentile(cf_bn, 25, axis=0)
p75_cf  = np.percentile(cf_bn, 75, axis=0)
p10_cf  = np.percentile(cf_bn, 10, axis=0)
p90_cf  = np.percentile(cf_bn, 90, axis=0)
plt.figure(figsize=(12, 6))
# Rellenos de abanico (espectro)
plt.fill_between(years, p10_cf, p90_cf, color='#6a83c8', alpha=0.20, label='80% CI (P10 – P90)')
plt.fill_between(years, p25_cf, p75_cf, color='#4a69bd', alpha=0.45, label='50% IQR (P25 – P75)')
# Tendencias centrales
plt.plot(years, mean_cf, color='#1e3799', linewidth=2.8, label='Mean')
plt.plot(years, p50_cf, color='#1e3799', linewidth=1.2, linestyle='--', alpha=0.7, label='Median (P50)')
# Línea del Punto de Equilibrio (Breakeven simple)
plt.axhline(0, color='red', linestyle=':', linewidth=2, label='Break-even Point (CF = 0)')
# Payback medio de la simulación
payback_idx = np.argmax(mean_cf >= 0)
if payback_idx > 0:
    plt.axvline(payback_idx, color='orange', linestyle='--', linewidth=1.4, alpha=0.8)
    plt.annotate(f'Mean Payback ≈ Year {payback_idx}', xy=(payback_idx, 0), 
                 xytext=(payback_idx + 1.2, mean_cf.max() * 0.15),
                 fontsize=10, color='darkorange', fontweight='bold', 
                 arrowprops=dict(arrowstyle='->', color='darkorange', lw=1.5))
plt.title('Figure 1B: Stochastic Spectrum of Cumulative Cash Flow (10,000 Monte Carlo Scenarios)', fontsize=12, pad=12)
plt.xlabel('Project Year', fontsize=11)
plt.ylabel('Cumulative Cash Flow (Billion USD)', fontsize=11)
plt.xticks(np.arange(0, HORIZON + 1, 2))
plt.gca().yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f'{x:,.1f} bn'))
plt.legend(loc='upper left')
plt.tight_layout()
plt.show()

```


    
![png](cuaderno_simulacion_h2v_amonia_ejecutado_files/cuaderno_simulacion_h2v_amonia_ejecutado_15_0.png)
    



## Cómo interpretar las gráficas

1. **Flujo de caja acumulado:** permite observar cuándo cada escenario recupera la inversión inicial.
2. **Inversión inicial:** compara el efecto directo de reducir el CAPEX eólico o el CAPEX del electrolizador.
3. **Ingresos vs costos operacionales:** muestra si la operación anual genera margen positivo.
4. **Composición de costos operacionales:** ayuda a identificar qué componente domina los costos anuales.
5. **Capacidad de producción:** en este modelo se mantiene constante porque los tres escenarios usan la misma potencia instalada.
6. **Payback:** resume el año aproximado de recuperación de inversión.
7. **Sensibilidad al precio:** permite evaluar qué tan dependiente es la viabilidad del precio de venta de la amonía.

## Próximos pasos recomendados

Para fortalecer el análisis del artículo científico, se recomienda agregar:

- tasa de descuento y NPV;
- IRR;
- análisis de sensibilidad Monte Carlo;
- degradación tecnológica;
- factor de capacidad eólico variable;
- costos logísticos detallados;
- comparación con escenarios 2030 y 2040.

