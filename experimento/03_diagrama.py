"""Figura del flujo del verificador (para el artículo y la presentación)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

pasos = [("Datos abiertos\nSRI y SERCOP\n(14 tablas reales)", "#e2e8f0"),
         ("Perfil estadístico\nde verdad\n(archivo completo)", "#e2e8f0"),
         ("Descripciones de 79\ncolumnas con Haiku,\nSonnet y Opus (237)", "#fefcbf"),
         ("Anotación\ncon_error / sin_error\n+ tipo de error", "#fefcbf"),
         ("Reglas y 34 features\ncontra el perfil\n(+ alcance «muestra»)", "#c6f6d5"),
         ("Árbol de decisión y\nrandom forest\n(GridSearchCV)", "#bee3f8"),
         ("Evaluación en familias\nretenidas: métricas,\nmatriz, línea base", "#bee3f8")]
fig, ax = plt.subplots(figsize=(13, 2.6), dpi=200)
ax.set_xlim(0, 13); ax.set_ylim(0, 2.6); ax.axis("off")
w, h, gap = 1.62, 1.5, 0.22
for i, (t, c) in enumerate(pasos):
    x = 0.1 + i * (w + gap)
    ax.add_patch(FancyBboxPatch((x, 0.55), w, h, boxstyle="round,pad=0.04,rounding_size=0.12", fc=c, ec="#2d3748", lw=1))
    ax.text(x + w / 2, 0.55 + h / 2, t, ha="center", va="center", fontsize=8.6)
    ax.text(x + w / 2, 2.25, str(i + 1), ha="center", va="center", fontsize=10, fontweight="bold", color="#2b6cb0")
    if i < len(pasos) - 1:
        ax.annotate("", xy=(x + w + gap - 0.02, 1.3), xytext=(x + w + 0.02, 1.3), arrowprops=dict(arrowstyle="->", lw=1.4))
ax.text(6.5, 0.2, "Partición por familias completas: 10 tablas para entrenar (validación cruzada agrupada) y 4 tablas retenidas para la prueba",
        ha="center", fontsize=8.5, style="italic", color="#4a5568")
fig.tight_layout(); fig.savefig("experimento/resultados/figuras/flujo_verificador.png", bbox_inches="tight")
