"""
Figura del layout general en tierra (Fig. 2 del artículo).

Toma la planta baja de la tesis (Felicidade, 2024, Figura 46, extraída como
figures/fig_layout.png) y le añade los sectores rotulados y una barra de escala.

Escala: calibrada con los equipos dibujados en la planta (tesis, tablas de
dimensionamiento): rectificador 4,5 x 2,5 m ~ 12,5 x 7 px y electrolizador
2,3 x 8,5 m ~ 6 x 22 px -> ~0,37 m/px. Comprobación: el área ocupada en el
dibujo (~0,52 Mpx) da ~71 000 m2, consistente con la suma de los sectores
dibujados (175 182 m2 totales menos la subestación en tierra de 100 000 m2).
"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "figures"

INK, INK2 = "#0b0b0b", "#52514e"
plt.rcParams.update({"font.family": "serif", "font.size": 8,
                     "savefig.bbox": "tight", "savefig.dpi": 300})

M_PER_PX = 0.37

# (número, rótulo, cajas en px [(x0, y0, x1, y1), ...], posición del marcador, color)
SECTORS = [
    (1, "PEM electrolysers + rectifiers\n(600 units, 55,440 m$^2$)", [(30, 33, 493, 792)], (262, 410), "#2a78d6"),
    (2, "Cooling: chillers + towers\n(50 units, 10,444 m$^2$)", [(493, 33, 641, 446)], (567, 240), "#eb6834"),
    (3, "Cryogenic air separation\n(6,662 m$^2$)", [(641, 33, 737, 462)], (689, 250), "#1baf7a"),
    (4, "Open-air storage\n(N$_2$, H$_2$, NH$_3$; not sized)", [(493, 446, 737, 516), (493, 516, 520, 792)], (545, 545), "#9b59b6"),
    (5, "Water treatment (RO, 91.5 m$^2$)", [(12, 33, 30, 120)], (21, 135), "#17becf"),
    (6, "Support rooms and dispatch\ncontrol room", [(0, 0, 62, 30), (0, 722, 30, 792)], (75, 15), "#8a8984"),
]

img = Image.open(FIG / "fig_layout.png").convert("RGB")
w, h = img.size

fig = plt.figure(figsize=(7.0, 4.6))
ax = fig.add_axes([0.0, 0.0, 0.58, 1.0])
ax.imshow(img, interpolation="lanczos")
ax.set_xlim(-4, w + 4)
ax.set_ylim(h + 4, -4)
ax.axis("off")

for n, _, boxes, (mx, my), c in SECTORS:
    for x0, y0, x1, y1 in boxes:
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=c, ec=c, alpha=0.13, lw=0))
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="none", ec=c, lw=1.2))
    ax.text(mx, my, str(n), ha="center", va="center", fontsize=8, fontweight="bold", color="white",
            bbox=dict(boxstyle="circle,pad=0.25", fc=c, ec="white", lw=0.8), zorder=5)

# barra de escala de 50 m en la esquina inferior derecha (zona libre del dibujo)
L = 50 / M_PER_PX
x0, y0 = 575, 700
ax.add_patch(Rectangle((x0, y0), L / 2, 7, fc=INK, ec=INK, lw=0.6, zorder=6))
ax.add_patch(Rectangle((x0 + L / 2, y0), L / 2, 7, fc="white", ec=INK, lw=0.6, zorder=6))
for xx, lab in [(x0, "0"), (x0 + L / 2, "25"), (x0 + L, "50 m")]:
    ax.text(xx, y0 - 6, lab, ha="center", va="bottom", fontsize=7, color=INK)
ax.text(x0 + L / 2, y0 + 20, f"approx. {w * M_PER_PX:.0f} m $\\times$ {h * M_PER_PX:.0f} m",
        ha="center", va="top", fontsize=6.5, color=INK2)

# leyenda de sectores
lg = fig.add_axes([0.60, 0.0, 0.40, 1.0])
lg.axis("off")
lg.set_xlim(0, 1)
lg.set_ylim(0, 1)
y = 0.86
for n, label, _, _, c in SECTORS:
    lg.text(0.04, y, str(n), ha="center", va="center", fontsize=8, fontweight="bold", color="white",
            bbox=dict(boxstyle="circle,pad=0.25", fc=c, ec="white", lw=0.8))
    lg.text(0.12, y, label, ha="left", va="center", fontsize=7.5, color=INK, linespacing=1.25)
    y -= 0.135
lg.text(0.0, y + 0.02, "Wind farm, offshore and onshore\nsubstations not shown.",
        ha="left", va="top", fontsize=6.5, color=INK2, style="italic")

fig.savefig(FIG / "fig_layout_labeled.pdf")
fig.savefig(FIG / "fig_layout_labeled.png", dpi=200)
plt.close(fig)
print("ok:", FIG / "fig_layout_labeled.pdf")
