#!/bin/bash

# --- Script de ejecución automática de la simulación técnico-económica H2V ---

# Detener la ejecución si ocurre algún error
set -e

# Obtener el directorio donde reside el script para correrlo desde cualquier ubicación
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$DIR"

echo "========================================================================"
echo "      Simulación Técnico-Económica de Hidrógeno Verde y Amoníaco"
echo "========================================================================"

# 1. Verificar si existe el entorno virtual
if [ ! -d ".venv" ]; then
    echo "❌ Error: El entorno virtual '.venv' no existe. Ejecuta primero la instalación."
    exit 1
fi

# 2. Activar el entorno virtual
echo "🔄 Activando entorno virtual (.venv)..."
source .venv/bin/activate

# 3. Ejecutar el cuaderno de forma automática usando jupyter nbconvert
echo "🚀 Ejecutando todas las celdas del cuaderno Jupyter..."
jupyter nbconvert --to notebook --execute cuaderno_simulacion_h2v_amonia_ejecutado.ipynb --inplace

echo "✅ Cuaderno ejecutado y guardado correctamente con resultados actualizados."
echo "📊 Datos consolidados guardados en: resultados_simulacion_h2v_amonia.csv"
echo "========================================================================"
