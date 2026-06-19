"""
Script para corregir el parámetro custoHaberBosch en el notebook.
Usa el formato exacto del JSON del notebook.
"""

import os

NOTEBOOK_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 
    "cuaderno_simulacion_h2v_amonia_ejecutado.ipynb")

def fix_notebook():
    with open(NOTEBOOK_PATH, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Expected Case (P50)
    old = '\"custoHaberBosch\\": 0.0787,        # CAPEX de la planta Haber-Bosch para amoníaco (USD/kW)'
    new = '\"custoHaberBosch\\": 385.60,        # CAPEX Haber-Bosch (USD/kW) — Corregido según literatura (~$400/ton cap. anual)'
    assert old in content, f"P50 string not found!"
    content = content.replace(old, new)
    
    # Worst-Case (P10)
    old = '\"custoHaberBosch\\": 0.0905,       # CAPEX Haber-Bosch máximo'
    new = '\"custoHaberBosch\\": 482.00,       # CAPEX Haber-Bosch máximo — Corregido (~$500/ton cap. anual)'
    assert old in content, f"P10 string not found!"
    content = content.replace(old, new)
    
    # Best-Case (P90)
    old = '\"custoHaberBosch\\": 0.0669,       # CAPEX Haber-Bosch mínimo'
    new = '\"custoHaberBosch\\": 289.20,       # CAPEX Haber-Bosch mínimo — Corregido (~$300/ton cap. anual)'
    assert old in content, f"P90 string not found!"
    content = content.replace(old, new)
    
    # Monte Carlo
    old = 'haber_s  = np.random.uniform(0.0669, 0.0905, N_SIM)   # CAPEX Haber-Bosch USD/kW'
    new = 'haber_s  = np.random.uniform(289.20, 482.00, N_SIM)   # CAPEX Haber-Bosch USD/kW — Corregido según literatura'
    assert old in content, f"Monte Carlo string not found!"
    content = content.replace(old, new)
    
    with open(NOTEBOOK_PATH, 'w', encoding='utf-8') as f:
        f.write(content)
    
    print("✅ Notebook corregido exitosamente.")

if __name__ == "__main__":
    fix_notebook()
