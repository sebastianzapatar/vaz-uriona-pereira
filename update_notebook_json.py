import json
import os

NOTEBOOK_PATH = "cuaderno_simulacion_h2v_amonia_ejecutado.ipynb"

def update_notebook():
    if not os.path.exists(NOTEBOOK_PATH):
        print(f"Error: {NOTEBOOK_PATH} not found.")
        return

    with open(NOTEBOOK_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    updated_count = 0
    for cell in data.get("cells", []):
        if "source" in cell:
            new_source = []
            for line in cell["source"]:
                original = line
                # P50 replacement
                if '"custoHaberBosch": 0.0787' in line:
                    line = line.replace(
                        '"custoHaberBosch": 0.0787,        # CAPEX de la planta Haber-Bosch para amoníaco (USD/kW)',
                        '"custoHaberBosch": 385.60,        # CAPEX Haber-Bosch (USD/kW) — Corregido según literatura (~$400/ton cap. anual)'
                    )
                # P10 replacement
                if '"custoHaberBosch": 0.0905' in line:
                    line = line.replace(
                        '"custoHaberBosch": 0.0905,       # CAPEX Haber-Bosch máximo',
                        '"custoHaberBosch": 482.00,       # CAPEX Haber-Bosch máximo — Corregido (~$500/ton cap. anual)'
                    )
                # P90 replacement
                if '"custoHaberBosch": 0.0669' in line:
                    line = line.replace(
                        '"custoHaberBosch": 0.0669,       # CAPEX Haber-Bosch mínimo',
                        '"custoHaberBosch": 289.20,       # CAPEX Haber-Bosch mínimo — Corregido (~$300/ton cap. anual)'
                    )
                
                # Double check Monte Carlo line
                if "haber_s  = np.random.uniform(0.0669, 0.0905" in line:
                    line = line.replace(
                        "haber_s  = np.random.uniform(0.0669, 0.0905, N_SIM)   # CAPEX Haber-Bosch USD/kW (±15%)",
                        "haber_s  = np.random.uniform(289.20, 482.00, N_SIM)   # CAPEX Haber-Bosch USD/kW — Corregido según literatura ($300-500/ton cap. anual)"
                    )
                
                if line != original:
                    updated_count += 1
                new_source.append(line)
            cell["source"] = new_source

    with open(NOTEBOOK_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)

    print(f"Notebook updated. Performed {updated_count} replacements.")

if __name__ == "__main__":
    update_notebook()
