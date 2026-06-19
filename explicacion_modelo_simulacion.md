# Reporte Metodológico: Simulación Técnico-Económica (H2V y Amoníaco Verde)

Este documento contiene la explicación detallada del modelo técnico-económico de la planta de Hidrógeno Verde (H2V) y Amoníaco en Brasil, replicado a partir del archivo original de AnyLogic (`.alp`). Aquí se detalla la formulación matemática, qué se ejecutó, cómo se estructuraron las 10,000 corridas estocásticas de Monte Carlo y el criterio estadístico empleado para seleccionar los 3 escenarios de referencia (P10, Medio/Media y P90).

---

## 1. Explicación del Modelo Técnico-Económico

El modelo representa una usina a escala industrial ubicada en el estado de Ceará, Brasil, alimentada por energía eólica offshore dedicada al proceso de electrólisis del agua para producir hidrógeno verde, el cual posteriormente pasa por un reactor Haber-Bosch para su síntesis en amoníaco verde, facilitando su transporte y exportación desde el Puerto de Pecém hacia el Puerto de Roterdã.

### A. Parámetros Técnicos y Económicos Base (Réplica AnyLogic)
El proyecto cuenta con las siguientes especificaciones y constantes tomadas directamente del modelo AnyLogic original:

*   **Potencia de la usina ($P$):** $3,000,000\text{ kW}$ ($3\text{ GW}$).
*   **Horas de operación anuales ($H$):** $8,000\text{ horas/año}$.
*   **Eficiencia de conversión de amonía:** $0.0001205\text{ toneladas de amonía por kW por hora}$.
*   **Eficiencia logística en puerto:** $96\%$ ($0.96$).
*   **Costo de uso de la tierra ($C_{\text{terra}}$):** $\$15,729.24$ (fijo).

### B. Ecuaciones Financieras del Modelo

#### 1. Inversión Inicial (CAPEX)
El CAPEX total representa la inversión en el Año 0 ($t=0$). Se calcula sumando linealmente los costos unitarios de instalación por kW de la planta eólica offshore, el electrolizador y el sistema de síntesis Haber-Bosch, más el costo fijo de adquisición/uso del terreno:

$$CAPEX = \left( P \times C_{\text{eolica}} \right) + \left( P \times C_{\text{eletro}} \right) + \left( P \times C_{\text{haber}} \right) + C_{\text{terra}}$$

Donde:
*   $C_{\text{eolica}}$: Costo unitario de eólica offshore en dólares/kW (Base: $\$6,235/\text{kW}$).
*   $C_{\text{eletro}}$: Costo unitario del electrolizador en dólares/kW (Base: $\$600/\text{kW}$).
*   $C_{\text{haber}}$: Costo unitario de la planta Haber-Bosch en dólares/kW (Base: $\$0.0787/\text{kW}$).

#### 2. Producción y Exportación de Amoníaco Verde
La capacidad de producción anual de amoníaco verde ($Produccion$, en toneladas/año) y la exportación final efectiva ($Exportacion$, en toneladas/año) se modelan mediante:

$$Produccion = P \times 8,000\text{ h} \times 0.0001205\text{ t/kW-h} = 2,892,000\text{ t/año}$$

$$Exportacion = 0.96 \times Produccion = 2,776,320\text{ t/año}$$

#### 3. Costos Operacionales Anuales (OPEX)
El OPEX anual incluye el mantenimiento y operación (O&M) de los activos físicos, estimado como un porcentaje del CAPEX individual de cada componente, sumado al costo logístico portuario cobrado por tonelada exportada ($\$0.96/\text{t}$):

$$OPEX = \left( 2\% \times P \times C_{\text{eolica}} \right) + \left( 2.5\% \times P \times C_{\text{eletro}} \right) + \left( 1\% \times P \times C_{\text{haber}} \right) + \left( 0.96 \times Produccion \right)$$

*   **O&M Eólica Offshore:** $2.0\%$ del CAPEX eólico.
*   **O&M Electrolizador:** $2.5\%$ del CAPEX del electrolizador.
*   **O&M Haber-Bosch:** $1.0\%$ del CAPEX del reactor.
*   **Costo de Exportación:** $\$0.96$ por tonelada producida (equivalente a cobrar por la logística de exportación).

#### 4. Flujo de Caja y Periodo de Recuperación (Payback)
El flujo de caja neto anual ($FlujoNeto$) es la diferencia entre los ingresos por ventas y los costos operacionales totales:

$$FlujoNeto = \left( Produccion \times P_{\text{venda}} \right) - OPEX$$

Donde $P_{\text{venda}}$ es el precio de venta por tonelada de amoníaco verde (Base: $\$650/\text{t}$).

La evolución temporal del Flujo de Caja Acumulado ($FC_t$) en un horizonte de 30 años se calcula con el método de integración de Euler (paso $dt=1$ año):

$$FC_0 = -CAPEX$$

$$FC_t = FC_{t-1} + dt \times FlujoNeto$$

El **payback period** es el primer año $t$ en el cual el flujo de caja acumulado se vuelve mayor o igual a cero ($FC_t \ge 0$).

---

## 2. Qué se Corrió en el Cuaderno de Simulación

El análisis se dividió en dos fases metodológicas dentro del cuaderno [cuaderno_simulacion_anylogic_original.ipynb](file:///Users/sebastianzapata/Library/CloudStorage/OneDrive-UniversidadEIA/2026-01/vaz%20uriona/cuaderno_simulacion_anylogic_original.ipynb):

1.  **Simulación Determinista de 3 Escenarios Base:**
    Se evaluaron tres configuraciones fijas preestablecidas basadas en los valores puntuales de AnyLogic:
    *   **Worst-Case (P10 Determinista):** Costos de capital máximos y precio de venta mínimo ($\$520/\text{t}$).
    *   **Expected Case (P50 Determinista):** Valores esperados en todos los parámetros, incluyendo el precio de venta ($\$650/\text{t}$).
    *   **Best-Case (P90 Determinista):** Costos de capital mínimos y precio de venta óptimo ($\$780/\text{t}$).

2.  **Simulación Estocástica de Monte Carlo (10,000 corridas):**
    Una simulación masiva aleatoria para evaluar cómo interactúan las incertidumbres simultáneamente, mapeando la probabilidad real de rentabilidad y retorno del proyecto.

---

## 3. Cómo se Corrió la Simulación y los 10,000 Escenarios

### A. Configuración de Incertidumbre y Muestreo
Para cada una de las 10,000 iteraciones, se tomaron muestras independientes utilizando **Distribuciones Uniformes Continuas** para las 5 variables más críticas del modelo. Esto garantiza que no se asume una tendencia central artificial si no hay datos históricos suficientes, explorando todo el rango de variación:

1.  **Precio de venta ($P_{\text{venda}}$):** $\text{Uniforme}(520, 780)\text{ USD/t}$ (rango del $\pm 20\%$)
2.  **CAPEX Eólico ($C_{\text{eolica}}$):** $\text{Uniforme}(5300, 7170)\text{ USD/kW}$ (rango del $\pm 15\%$)
3.  **CAPEX Electrolizador ($C_{\text{eletro}}$):** $\text{Uniforme}(480, 720)\text{ USD/kW}$ (rango del $\pm 20\%$)
4.  **CAPEX Haber-Bosch ($C_{\text{haber}}$):** $\text{Uniforme}(0.0669, 0.0905)\text{ USD/kW}$ (rango del $\pm 15\%$)
5.  **Costo de la Tierra ($C_{\text{terra}}$):** $\text{Uniforme}(14156, 17302)\text{ USD}$ (rango del $\pm 10\%$)

### B. Algoritmo de Ejecución (Python)
Para asegurar que los resultados fueran estocásticamente robustos y repetibles, se configuró una semilla de reproducibilidad (`np.random.seed(42)`). El flujo lógico del script fue el siguiente:

```python
# 1. Generación de las 10,000 combinaciones de variables aleatorias
np.random.seed(42)
preco_s  = np.random.uniform(520,    780,    10000)
eolica_s = np.random.uniform(5300,  7170,    10000)
eletro_s = np.random.uniform(480,    720,    10000)
haber_s  = np.random.uniform(0.0669, 0.0905, 10000)
terra_s  = np.random.uniform(14156, 17302,   10000)

cf_paths = np.zeros((10000, 31)) # Matriz para guardar las 10,000 curvas de 31 años (0 al 30)

# 2. Bucle de simulación para cada escenario
for i in range(10000):
    # Cálculo de CAPEX y OPEX para el escenario i
    capex = (POTENCIA * eolica_s[i] + POTENCIA * eletro_s[i] + POTENCIA * haber_s[i] + terra_s[i])
    opex_OM = (0.020 * POTENCIA * eolica_s[i] + 0.025 * POTENCIA * eletro_s[i] + 0.010 * POTENCIA * haber_s[i])
    opex = opex_OM + 0.96 * produccion
    
    # Cálculo del flujo de caja
    receita = produccion * preco_s[i]
    flujo_neto = receita - opex
    
    # Simulación e integración temporal de Euler
    cf_paths[i, 0] = -capex
    for t in range(1, 31):
        cf_paths[i, t] = cf_paths[i, t - 1] + flujo_neto
```

Al final del bucle, la variable `cf_paths` almacenó las 10,000 trayectorias financieras completas del proyecto.

---

## 4. Selección de los 3 Escenarios Clave (Peor, Medio y Mejor)

Para resumir la distribución de probabilidad de las 10,000 ejecuciones y proporcionar tres escenarios representativos para la toma de decisiones, se analizó el **Flujo de Caja Acumulado final en el Año 30** (`final_cf`). A partir de este vector de resultados, se definieron estadísticamente los tres escenarios de la siguiente manera:

### 1. Peor Escenario (Worst-Case / P10)
Se seleccionó el **Percentil 10 ($P_{10}$)** de los flujos de caja acumulados acumulados finales.
*   **Significado:** Representa el escenario de alto riesgo. Existe una probabilidad acumulada del $10\%$ de que el flujo de caja final del proyecto sea igual o menor que este valor. Dicho de otro modo, el proyecto tiene un **$90\%$ de probabilidad de superar** este nivel de ingresos acumulados.
*   **Valor obtenido:** **$\$13.60\text{ Billones}$** (Miles de millones de USD).

### 2. Escenario Medio (Average / Media)
Se seleccionó la **Media Aritmética** de todos los flujos de caja finales acumulados.
*   **Significado:** Es el valor promedio esperado del proyecto considerando todo el rango de incertidumbre muestreado. Representa el centro de gravedad estadístico del desempeño financiero a largo plazo.
*   **Valor obtenido:** **$\$23.06\text{ Billones}$** (Miles de millones de USD).

### 3. Mejor Escenario (Best-Case / P90)
Se seleccionó el **Percentil 90 ($P_{90}$)** de los flujos acumulados finales.
*   **Significado:** Representa el escenario optimista. Hay un $90\%$ de probabilidad de obtener un flujo acumulado menor o igual a este valor, lo que equivale a decir que existe únicamente un **$10\%$ de probabilidad de alcanzar o superar** este nivel tan alto de rentabilidad (bajo condiciones altamente favorables de costos de capital bajos e ingresos elevados).
*   **Valor obtenido:** **$\$32.54\text{ Billones}$** (Miles de millones de USD).

---

## Resumen Gráfico de los Resultados Estocásticos

En el cuaderno se generaron dos tipos de visualizaciones claves en inglés para comunicar estos resultados:

1.  **Histograma de Frecuencias y Curva S (Función de Distribución Acumulada - CDF):**
    *   Muestra visualmente la concentración de los flujos finales en el Año 30.
    *   Demuestra que la mayoría de los escenarios de simulación caen en un rango de entre $\$15\text{ B}$ y $\$30\text{ B}$.
    *   Las líneas verticales marcan los puntos exactos de los umbrales estocásticos calculados (P10 en rojo, Media en naranja y P90 en verde).
2.  **Gráfica de Espectro Estocástico (Fan Chart):**
    *   Muestra la evolución del flujo de caja año por año (de 0 a 30).
    *   Ilumina las bandas de probabilidad: el rango intercuartil del $50\%$ (P25 a P75) en azul oscuro y el rango del $80\%$ de confianza (P10 a P90) en azul claro.
    *   Se evidencia que el punto de equilibrio (cero pérdidas / break-even) se alcanza en promedio hacia el año 15.
