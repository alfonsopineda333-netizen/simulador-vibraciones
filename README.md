# Simulador de vibraciones mecánicas

Trabajo investigativo de **Programación para Ingenieros** (Ingeniería Mecánica, Universidad de Córdoba).
Autor: **Alfonso Pineda Padilla**.

Aplicación de escritorio en Python (Tkinter + Matplotlib) con tres módulos:

1. **Vibración libre** de un sistema masa-resorte-amortiguador (1 GDL): ωn, fn, Tn, ζ, ωd, tipo de amortiguamiento, x(t), diagrama de fase, energía, RMSE contra la solución analítica.
2. **Vibración forzada** (1 GDL): fuerza armónica, desbalance rotatorio, movimiento de la base y paso por un reductor de velocidad. Respuesta en el tiempo, curvas de M y TR contra r, punto de operación y advertencia de resonancia (0,8 < r < 1,2).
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
| `solucionador.py` | Clase `Solucionador`: `solve_ivp`, RK4 propio, soluciones analíticas, RMSE, energía, decremento logarítmico. |
| `interfaz.py` | Clase `VentanaPrincipal` (Tkinter). Solo lee datos, llama al modelo y dibuja. |
| `main.py` | Punto de entrada. |
| `Taller_Simulador_Vibraciones_Pineda.ipynb` | Verificación en consola, resultados de los módulos y caso de estudio. |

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

- Cada pestaña tiene sus parámetros con unidades, y los botones **Simular**, **Limpiar** y **Exportar** (CSV + PNG).
- Casilla **Superponer** para comparar varias simulaciones en la misma gráfica.
- Los datos inválidos (texto, m ≤ 0, k ≤ 0, c < 0, ζ < 0) muestran un mensaje de error y la aplicación no se cierra.
- Se acepta coma o punto decimal.
- Menú *Archivo* (guardar, salir) y *Ayuda* (instrucciones, acerca de).

## Verificación

Contra la solución analítica (RMSE): RK45 menor que 1e-12 m en vibración libre; RK4 propio, RK23 y LSODA menores que 2e-8 m; vibración forzada menor que 1e-11 m; 2 GDL sin amortiguamiento (superposición modal) menor que 1e-7 m. Sin amortiguamiento la energía se conserva (variación relativa menor que 2e-6). Detalle en el notebook.

## Caso de estudio

Suspensión de un Renault Logan Intens (peso en vacío 1111 kg, versión de caja manual, según catálogo): m = 241,8 kg por rueda (peso/4 menos 36 kg de masa no suspendida estimada), k = 16000 N/m y c = 1000 N·s/m (**k, c y la masa no suspendida son estimados dentro de rangos de la literatura, no datos del fabricante**), lo que da fn = 1,29 Hz y ζ = 0,254. Paso por un reductor (h = 8 cm y L = 3 m, supuestos) y carretera ondulada. Velocidad crítica de 23,3 km/h para λ = 5 m. Mejora propuesta: k = 14000 N/m, que reduce la aceleración máxima al pasar el reductor entre 8,5 % y 10 %. Ver el notebook y el informe.

## Nota sobre el módulo de 2 GDL

Se usan las matrices M, C y K del enunciado (soporte — k1,c1 — m1 — k2,c2 — m2). Con ese orden m1 es la masa unida al suelo, por lo que en el cuarto de vehículo m1 es la **rueda** (k1 = llanta) y m2 es la **carrocería** (k2, c2 = suspensión).

## Uso de herramientas de IA

Se utilizó Claude (Anthropic) como herramienta de apoyo para: (a) buscar fuentes y casos similares que sirvieran de guía (datos del Renault Logan, valores típicos de un cuarto de vehículo y dimensiones del reductor de velocidad en Colombia); (b) explicar los errores que aparecieron en el código durante las pruebas y qué se había escrito mal; (c) ayudar en la creación de la interfaz gráfica.
