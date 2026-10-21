"""
Resumen gráfico (graphical abstract) para ECM: archivo aparte, >= 1328 px de ancho, legible a 13 cm.
Lee los resultados de articulo/resultados.json (generado por modelo_articulo.py).
"""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
R = json.loads((ROOT / "resultados.json").read_text())
num = lambda k: float(R[k].replace(",", ""))

BLUE, AQUA, ORANGE, INK, INK2 = "#2a78d6", "#1baf7a", "#eb6834", "#0b0b0b", "#52514e"
plt.rcParams.update({"font.family": "serif", "font.size": 10})

fig = plt.figure(figsize=(13 / 2.54 * 1.6, 5.2 / 2.54 * 1.6))
# panel izquierdo: mensaje
tx = fig.add_axes([0.0, 0.0, 0.36, 1.0]); tx.axis("off")
tx.text(0.04, 0.92, "Green ammonia export\nfrom Pecém, Brazil", fontsize=13, fontweight="bold", va="top", color=INK)
lines = [
    ("10 years of hourly ERA5 data", INK2),
    ("Least-cost design for 1 Mt NH$_3$/yr", INK2),
    (f"{R['HlullDays']}-day seasonal wind lull", ORANGE),
    (f"H$_2$ storage: {R['DoffStoKt']} kt offshore", BLUE),
    (f"vs {R['DonpvStoKt']} kt onshore wind + PV", AQUA),
]
for i, (t, c) in enumerate(lines):
    tx.text(0.06, 0.58 - 0.12 * i, "• " + t, fontsize=9.5, color=c, va="center")
# panel derecho: LCOA
ax = fig.add_axes([0.45, 0.17, 0.53, 0.68])
cases = [("Offshore wind\n(3 + 3 GW)", num("Hlcoa"), num("HthLcoa"), BLUE),
         ("Offshore wind\n(least cost)", num("DoffLcoa"), num("DoffThLcoa"), BLUE),
         ("Onshore wind\n+ solar PV", num("DonpvLcoa"), num("DonpvThLcoa"), AQUA)]
x = np.arange(len(cases))
for i, (lab, now, y30, col) in enumerate(cases):
    ax.bar(i - 0.19, now, 0.36, color=col, alpha=0.95)
    ax.bar(i + 0.19, y30, 0.36, color=col, alpha=0.45)
    ax.text(i - 0.19, now + 40, f"{now:,.0f}", ha="center", fontsize=8.5)
    ax.text(i + 0.19, y30 + 40, f"{y30:,.0f}", ha="center", fontsize=8.5)
ax.axhline(650, color=ORANGE, lw=1.4, ls="--")
ax.text(2.55, 650, "Price\n650", fontsize=8.5, color=ORANGE, va="center")
ax.set_xticks(x, [c[0] for c in cases], fontsize=8.5)
ax.set_ylabel("LCOA (USD/t NH$_3$)")
ax.set_xlim(-0.6, 2.9)
ax.spines[["top", "right"]].set_visible(False)
ax.set_title("Levelised cost of ammonia: current (solid) and 2030 (light)", fontsize=9.5)
fig.savefig(ROOT / "graphical_abstract.pdf")
fig.savefig(ROOT / "graphical_abstract.png", dpi=220)
print("ok")
