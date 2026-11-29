# Simulador de vibraciones mecánicas

Trabajo investigativo de **Programación para Ingenieros** (Ingeniería Mecánica, Universidad de Córdoba).
Autor: **Alfonso Pineda Padilla**.

Aplicación de escritorio en Python (Tkinter + Matplotlib) con tres módulos:

1. **Vibración libre** de un sistema masa-resorte-amortiguador (1 GDL): ωn, fn, Tn, ζ, ωd, tipo de amortiguamiento, x(t), diagrama de fase, energía y RMSE contra la solución analítica.
2. **Vibración forzada** (1 GDL): fuerza armónica, desbalance rotatorio, movimiento de la base y paso por un reductor de velocidad. Presenta la respuesta en el tiempo, las curvas de M y TR contra r, el punto de operación y una advertencia de resonancia (0,8 < r < 1,2).
3. **Sistema de 2 GDL** (cuarto de vehículo): frecuencias naturales, modos de vibración, respuesta de las dos masas y opción de excitar un solo modo.

## Instalación y ejecución

Requiere Python 3.9 o superior. Tkinter viene con Python (en Linux: `sudo apt install python3-tk`).

```bash
pip install -r requirements.txt
python main.py
```

## Estructura

| Archivo | Contenido |
|---|---|
| `modelo.py` | Clases `SistemaVibratorio` (1 GDL) y `SistemaDosGDL`. No usa ventanas. |
| `solucionador.py` | Clase `Solucionador`: `solve_ivp`, RK4 propio, soluciones analíticas, RMSE, energía y decremento logarítmico. |
| `interfaz.py` | Clase `VentanaPrincipal` (Tkinter). Lee los datos, llama al modelo y dibuja. |
| `main.py` | Punto de entrada. |
| `Taller_Simulador_Vibraciones_Pineda.ipynb` | Desarrollo del taller, verificación en consola, resultados de los módulos y caso de estudio. |

Uso desde la consola (sin ventana):

```python
from modelo import SistemaVibratorio
from solucionador import Solucionador

s = SistemaVibratorio(masa=242, rigidez=16000, amortiguamiento=1000)
sol = Solucionador('RK45')
t = sol.malla_tiempo(5, s.fn)
x, v = sol.resolver_1gdl(s, t, 0.05, 0)
print(s.fn, s.zeta, s.tipo, sol.rmse(x, sol.analitica_libre(s, t, 0.05, 0)))
```

## Resumen de la interfaz

- Cada pestaña tiene parámetros con unidades y los botones **Simular**, **Limpiar** y **Exportar** (CSV + PNG).
- La casilla **Superponer** permite comparar varias simulaciones en la misma gráfica.
- Los datos inválidos (texto, m ≤ 0, k ≤ 0, c < 0, ζ < 0) muestran un mensaje de error y la aplicación no se cierra.
- Se acepta coma o punto decimal.
- El menú *Archivo* permite guardar y salir; *Ayuda* contiene las instrucciones y la información del programa.

## Verificación

Contra la solución analítica (RMSE): RK45 menor que 1e-12 m en vibración libre; RK4 propio, RK23 y LSODA menores que 2e-8 m; vibración forzada menor que 1e-11 m; y 2 GDL sin amortiguamiento (superposición modal) menor que 1e-7 m. Sin amortiguamiento, la energía se conserva (variación relativa menor que 2e-6). El notebook contiene las comprobaciones y las gráficas.

## Caso de estudio

Suspensión de un Renault Logan Intens CVT. El catálogo consultado reporta 1153 kg en orden de marcha. Para el modelo se estimaron 40 kg de masa no suspendida por rueda, por lo que la masa suspendida equivalente es **m = 248,25 kg por rueda** (1153/4 − 40). Se usaron **k = 16000 N/m** y **c = 1000 N·s/m**, estimados dentro de rangos de la literatura y no publicados como datos del fabricante. Se obtiene **fn = 1,278 Hz** y **ζ = 0,2509**. Para una carretera ondulada con λ = 5 m, la velocidad crítica es **23,00 km/h**. La mejora propuesta es reducir k a 14000 N/m: la aceleración máxima al pasar el reductor disminuye entre **8,5 % y 10,1 %** en las tres velocidades comparadas (20, 30 y 40 km/h), aunque aumenta la deflexión estática de la suspensión. Los valores del reductor (h = 8 cm, L = 3 m) y de la carretera (Y = 3 cm, λ = 5 m) son supuestos del estudio.

## Nota sobre el módulo de 2 GDL

Se usan las matrices M, C y K del enunciado (soporte — k1,c1 — m1 — k2,c2 — m2). Con ese orden m1 es la masa unida al suelo; en el cuarto de vehículo representa la **rueda** (k1 = llanta) y m2 la **carrocería** (k2, c2 = suspensión).

## Uso de herramientas de IA

Se utilizó Claude (modelo de lenguaje de Anthropic) como herramienta de apoyo para: (a) escribir y depurar el código en Python de las clases y de la interfaz; (b) probar el código con verificaciones automáticas por consola; y (c) buscar los datos del vehículo y del reductor de velocidad que aparecen en las referencias.
