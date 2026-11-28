"""
interfaz.py
Interfaz gráfica (Tkinter + Matplotlib) del simulador de vibraciones mecánicas.
Toda la física está en modelo.py y solucionador.py; aquí solo se leen datos,
se llama al modelo y se dibujan los resultados.

"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
import matplotlib

from modelo import SistemaVibratorio, SistemaDosGDL, a_numero
from solucionador import Solucionador

COLORES = matplotlib.colormaps['tab10']
TIPOS_EXC = {
    'Fuerza armónica': 'armonica',
    'Desbalance rotatorio': 'desbalance',
    'Movimiento de la base': 'base',
    'Reductor de velocidad': 'reductor',
}

INSTRUCCIONES = (
    "1. Elija la pestaña del módulo (vibración libre, forzada o 2 GDL).\n"
    "2. Escriba los parámetros en las casillas (use las unidades que aparecen a la derecha).\n"
    "3. Presione 'Simular'. Las gráficas y los resultados aparecen en la misma ventana.\n"
    "4. Para comparar, marque 'Superponer' y simule con otros parámetros.\n"
    "5. 'Limpiar' borra las gráficas. 'Exportar' guarda un CSV y un PNG.\n"
    "6. Si escribe texto o un valor imposible (m <= 0, k <= 0, c < 0) saldrá un mensaje de error.\n"
    "7. Con la barra de Matplotlib puede hacer zoom, mover y guardar la gráfica."
)


def fmt(valor, cifras=4):
    """Da formato a un número con coma decimal (para mostrar en pantalla)."""
    if np.isinf(valor):
        return "∞"
    return f"{valor:.{cifras}g}".replace('.', ',')


class VentanaPrincipal:
    """Ventana principal con tres pestañas: vibración libre, forzada y 2 GDL."""

    def __init__(self, raiz):
        """Construye el menú, las tres pestañas y las gráficas."""
        self.raiz = raiz
        raiz.title("Simulador de vibraciones mecánicas")
        raiz.geometry("1320x800")

        self.ultimo = {}                    # último resultado de cada módulo (para exportar)
        self.contador = {1: 0, 2: 0, 3: 0}  # número de simulaciones superpuestas

        self._crear_menu()
        self.cuaderno = ttk.Notebook(raiz)
        self.cuaderno.pack(fill='both', expand=True)

        self._crear_modulo1()
        self._crear_modulo2()
        self._crear_modulo3()
        for modulo in (1, 2, 3):
            self._formatear_ejes(modulo)

    # ======================================================================
    # menú y utilidades generales
    # ======================================================================
    def _crear_menu(self):
        """Barra de menú con Archivo y Ayuda."""
        barra = tk.Menu(self.raiz)
        archivo = tk.Menu(barra, tearoff=0)
        archivo.add_command(label="Guardar resultados...", command=self.exportar)
        archivo.add_separator()
        archivo.add_command(label="Salir", command=self.raiz.destroy)
        ayuda = tk.Menu(barra, tearoff=0)
        ayuda.add_command(label="Instrucciones de uso",
                          command=lambda: messagebox.showinfo("Instrucciones de uso", INSTRUCCIONES))
        ayuda.add_command(label="Acerca de", command=self._acerca_de)
        barra.add_cascade(label="Archivo", menu=archivo)
        barra.add_cascade(label="Ayuda", menu=ayuda)
        self.raiz.config(menu=barra)

    def _acerca_de(self):
        """Ventana con información del programa."""
        messagebox.showinfo(
            "Acerca de",
            "Simulador de vibraciones mecánicas\n"
            "Programación para Ingenieros - Universidad de Córdoba\n"
            "Autor: Alfonso Pineda Padilla\n"
            "Python, Tkinter, NumPy, SciPy y Matplotlib")

    def _modulo_activo(self):
        """Devuelve el número de la pestaña seleccionada (1, 2 o 3)."""
        return self.cuaderno.index(self.cuaderno.select()) + 1

    def _fila_campo(self, padre, texto, valor, unidad, fila):
        """Crea una fila: etiqueta, casilla de texto y unidad. Devuelve la StringVar."""
        var = tk.StringVar(value=str(valor))
        ttk.Label(padre, text=texto).grid(row=fila, column=0, sticky='w', padx=4, pady=2)
        ttk.Entry(padre, textvariable=var, width=11).grid(row=fila, column=1, padx=4, pady=2)
        ttk.Label(padre, text=unidad).grid(row=fila, column=2, sticky='w')
        return var

    def _fila_deslizador(self, padre, texto, desde, hasta, valor, unidad, fila, decimales=1):
        """Crea una fila con un deslizador y el valor actual. Devuelve la DoubleVar."""
        var = tk.DoubleVar(value=valor)
        etiqueta = ttk.Label(padre, text=f"{fmt(valor, 3)} {unidad}")

        def actualizar(_evento=None):
            etiqueta.config(text=f"{fmt(round(var.get(), decimales), 3)} {unidad}")

        ttk.Label(padre, text=texto).grid(row=fila, column=0, sticky='w', padx=4, pady=2)
        ttk.Scale(padre, from_=desde, to=hasta, variable=var, orient='horizontal',
                  command=actualizar, length=110).grid(row=fila, column=1, padx=4, pady=2)
        etiqueta.grid(row=fila, column=2, sticky='w')
        return var

    def _fila_amortiguamiento(self, padre, c_defecto, fila):
        """Botones de opción para dar c o zeta, y la casilla del valor. Devuelve (modo, valor)."""
        modo = tk.StringVar(value='c')
        marco = ttk.Frame(padre)
        marco.grid(row=fila, column=0, columnspan=3, sticky='w', padx=4)
        ttk.Label(marco, text="Amortiguamiento dado como:").pack(side='left')
        ttk.Radiobutton(marco, text="c", variable=modo, value='c').pack(side='left')
        ttk.Radiobutton(marco, text="ζ", variable=modo, value='zeta').pack(side='left')
        valor = self._fila_campo(padre, "Valor (c [N·s/m] o ζ)", c_defecto, "", fila + 1)
        return modo, valor

    def _crear_zona_grafica(self, marco):
        """Crea la figura, la barra de navegación y el cuadro de resultados."""
        derecha = ttk.Frame(marco)
        derecha.pack(side='left', fill='both', expand=True)
        figura = Figure(figsize=(8, 6), dpi=100, layout='constrained')
        texto = tk.Text(derecha, height=11, state='disabled', wrap='word', font=('Courier', 10))
        texto.pack(side='bottom', fill='x')
        lienzo = FigureCanvasTkAgg(figura, master=derecha)
        barra = NavigationToolbar2Tk(lienzo, derecha, pack_toolbar=False)
        barra.update()
        barra.pack(side='bottom', fill='x')
        lienzo.get_tk_widget().pack(side='top', fill='both', expand=True)
        return figura, lienzo, texto

    def _botones(self, padre, modulo, fila):
        """Botones Simular, Limpiar y Exportar de cada pestaña (en la fila indicada del panel)."""
        marco = ttk.Frame(padre)
        marco.grid(row=fila, column=0, columnspan=3, sticky='w', pady=8)
        simular = {1: self.simular_modulo1, 2: self.simular_modulo2, 3: self.simular_modulo3}[modulo]
        ttk.Button(marco, text="Simular", command=simular).pack(side='left', padx=3)
        ttk.Button(marco, text="Limpiar", command=lambda: self.limpiar(modulo)).pack(side='left', padx=3)
        ttk.Button(marco, text="Exportar", command=self.exportar).pack(side='left', padx=3)

    @staticmethod
    def _escribir(texto, contenido):
        """Reemplaza el contenido de un cuadro de texto de solo lectura."""
        texto.config(state='normal')
        texto.delete('1.0', 'end')
        texto.insert('end', contenido)
        texto.config(state='disabled')

    @staticmethod
    def _leer(var, nombre, minimo=None, estricto=False):
        """Lee una casilla como número y valida que no sea menor que 'minimo'."""
        valor = a_numero(var.get(), nombre)
        if minimo is not None:
            if estricto and valor <= minimo:
                raise ValueError(f"'{nombre}' debe ser mayor que {fmt(minimo)}.")
            if not estricto and valor < minimo:
                raise ValueError(f"'{nombre}' no puede ser menor que {fmt(minimo)}.")
        return valor

    def _crear_sistema_1gdl(self, m, k, modo, valor):
        """Crea el SistemaVibratorio con c o con zeta según el botón de opción."""
        if modo.get() == 'zeta':
            return SistemaVibratorio(m, k, zeta=self._leer(valor, 'ζ', 0))
        return SistemaVibratorio(m, k, amortiguamiento=self._leer(valor, 'c', 0))

    def _preparar(self, modulo, superponer):
        """Limpia los ejes si no se va a superponer. Devuelve el número de la simulación."""
        if not superponer:
            self._formatear_ejes(modulo)
            self.contador[modulo] = 0
        self.contador[modulo] += 1
        return self.contador[modulo]

    def _manejar_error(self, error):
        """Muestra un mensaje de error sin cerrar la aplicación."""
        if isinstance(error, ValueError):
            messagebox.showerror("Error en los datos", str(error))
        elif isinstance(error, RuntimeError):
            messagebox.showerror("Error del solucionador", str(error))
        else:
            messagebox.showerror("Error inesperado", f"{type(error).__name__}: {error}")

    # ======================================================================
    # módulo 1: vibración libre
    # ======================================================================
    def _crear_modulo1(self):
        """Pestaña del módulo 1 (vibración libre de 1 GDL)."""
        marco = ttk.Frame(self.cuaderno)
        self.cuaderno.add(marco, text="Módulo 1. Vibración libre")
        panel = ttk.LabelFrame(marco, text="Parámetros")
        panel.pack(side='left', fill='y', padx=6, pady=6)

        self.m1_masa = self._fila_campo(panel, "Masa m", 242, "kg", 0)
        self.m1_rigidez = self._fila_campo(panel, "Rigidez k", 16000, "N/m", 1)
        self.m1_modo, self.m1_amort = self._fila_amortiguamiento(panel, 1000, 2)
        self.m1_x0 = self._fila_campo(panel, "Desplazamiento inicial x₀", 0.05, "m", 4)
        self.m1_v0 = self._fila_campo(panel, "Velocidad inicial v₀", 0, "m/s", 5)
        self.m1_tfinal = self._fila_deslizador(panel, "Tiempo de simulación", 1, 60, 5, "s", 6)

        ttk.Label(panel, text="Método numérico").grid(row=7, column=0, sticky='w', padx=4, pady=2)
        self.m1_metodo = tk.StringVar(value='RK45')
        ttk.Combobox(panel, textvariable=self.m1_metodo, values=list(Solucionador.METODOS),
                     state='readonly', width=11).grid(row=7, column=1, padx=4, pady=2)

        self.m1_superponer = tk.BooleanVar(value=False)
        ttk.Checkbutton(panel, text="Superponer con simulaciones anteriores",
                        variable=self.m1_superponer).grid(row=8, column=0, columnspan=3, sticky='w', padx=4)
        self._botones(panel, 1, 9)

        self.fig1, self.lienzo1, self.res1 = self._crear_zona_grafica(marco)
        gs = self.fig1.add_gridspec(2, 2)
        self.ax1_x = self.fig1.add_subplot(gs[0, :])
        self.ax1_fase = self.fig1.add_subplot(gs[1, 0])
        self.ax1_en = self.fig1.add_subplot(gs[1, 1])

    def simular_modulo1(self):
        """Simula la vibración libre, compara con la solución analítica y dibuja."""
        try:
            m = self._leer(self.m1_masa, 'masa m', 0, estricto=True)
            k = self._leer(self.m1_rigidez, 'rigidez k', 0, estricto=True)
            sistema = self._crear_sistema_1gdl(m, k, self.m1_modo, self.m1_amort)
            x0 = self._leer(self.m1_x0, 'x₀')
            v0 = self._leer(self.m1_v0, 'v₀')
            t_final = round(float(self.m1_tfinal.get()), 1)

            sol = Solucionador(self.m1_metodo.get())
            t = sol.malla_tiempo(t_final, sistema.fn)
            x, v = sol.resolver_1gdl(sistema, t, x0, v0)
            x_an = sol.analitica_libre(sistema, t, x0, v0)
            error = sol.rmse(x, x_an)
            ec, ep, e = sol.energia(sistema, x, v)
        except Exception as error_:
            self._manejar_error(error_)
            return

        n = self._preparar(1, self.m1_superponer.get())
        color = COLORES((n - 1) % 10)
        etiqueta = f"Sim {n}: ζ={fmt(sistema.zeta, 3)}"
        solo = n == 1
        self.ax1_x.plot(t, x, color=color, lw=1.6, label=f"{etiqueta} (numérica)")
        self.ax1_x.plot(t, x_an, '--', color='black' if solo else color, lw=1.0, alpha=0.8,
                        label="analítica" if solo else None)
        self.ax1_fase.plot(x, v, color=color, lw=1.2)
        self.ax1_en.plot(t, e, color=color, lw=1.6, label=f"{etiqueta}: E")
        if solo:
            self.ax1_en.plot(t, ec, ':', color='tab:red', lw=1.0, label="Ec")
            self.ax1_en.plot(t, ep, ':', color='tab:green', lw=1.0, label="Ep")
        for eje in (self.ax1_x, self.ax1_en):
            eje.legend(fontsize=8)
        self.lienzo1.draw()

        lineas = [
            f"Simulación {n}  (método: {sol.metodo})",
            f"ωn = {fmt(sistema.wn)} rad/s    fn = {fmt(sistema.fn)} Hz    Tn = {fmt(sistema.Tn)} s",
            f"cc = {fmt(sistema.cc)} N·s/m   c = {fmt(sistema.amortiguamiento)} N·s/m",
            f"ζ = {fmt(sistema.zeta)}    ωd = {fmt(sistema.wd)} rad/s",
            f"Tipo de amortiguamiento: {sistema.tipo}",
            f"RMSE (numérica contra analítica) = {fmt(error)} m",
        ]
        if sistema.amortiguamiento == 0:
            lineas.append(f"Variación relativa de la energía = {fmt((e.max() - e.min()) / e[0])}")
        self._escribir(self.res1, "\n".join(lineas))
        self.ultimo[1] = {'t [s]': t, 'x [m]': x, 'v [m/s]': v, 'E [J]': e}

    # ======================================================================
    # módulo 2: vibración forzada
    # ======================================================================
    def _crear_modulo2(self):
        """Pestaña del módulo 2 (vibración forzada de 1 GDL)."""
        marco = ttk.Frame(self.cuaderno)
        self.cuaderno.add(marco, text="Módulo 2. Vibración forzada")
        panel = ttk.LabelFrame(marco, text="Parámetros")
        panel.pack(side='left', fill='y', padx=6, pady=6)

        self.m2_masa = self._fila_campo(panel, "Masa m", 242, "kg", 0)
        self.m2_rigidez = self._fila_campo(panel, "Rigidez k", 16000, "N/m", 1)
        self.m2_modo, self.m2_amort = self._fila_amortiguamiento(panel, 1000, 2)
        self.m2_x0 = self._fila_campo(panel, "Desplazamiento inicial x₀", 0, "m", 4)
        self.m2_v0 = self._fila_campo(panel, "Velocidad inicial v₀", 0, "m/s", 5)
        self.m2_tfinal = self._fila_deslizador(panel, "Tiempo de simulación", 1, 60, 10, "s", 6)

        ttk.Label(panel, text="Tipo de excitación").grid(row=7, column=0, sticky='w', padx=4, pady=2)
        self.m2_tipo = tk.StringVar(value='Fuerza armónica')
        combo = ttk.Combobox(panel, textvariable=self.m2_tipo, values=list(TIPOS_EXC),
                             state='readonly', width=20)
        combo.grid(row=7, column=1, columnspan=2, padx=4, pady=2)
        combo.bind('<<ComboboxSelected>>', self._cambiar_excitacion)

        self.m2_r = self._fila_deslizador(panel, "Razón de frecuencias r = ω/ωn", 0.1, 3.0, 0.5, "", 8, 2)

        # marcos con los datos de cada tipo de excitación (se muestra solo el elegido)
        self.m2_zona = ttk.Frame(panel)
        self.m2_zona.grid(row=9, column=0, columnspan=3, sticky='w')
        self.m2_marcos = {}
        f = ttk.Frame(self.m2_zona)
        self.m2_F0 = self._fila_campo(f, "Amplitud de fuerza F₀", 500, "N", 0)
        self.m2_marcos['armonica'] = f
        f = ttk.Frame(self.m2_zona)
        self.m2_m0 = self._fila_campo(f, "Masa desbalanceada m₀", 5, "kg", 0)
        self.m2_e = self._fila_campo(f, "Excentricidad e", 0.02, "m", 1)
        self.m2_marcos['desbalance'] = f
        f = ttk.Frame(self.m2_zona)
        self.m2_Y = self._fila_campo(f, "Amplitud de la base Y", 0.03, "m", 0)
        self.m2_usar_vl = tk.BooleanVar(value=False)
        ttk.Checkbutton(f, text="Calcular ω = 2πV/λ (carretera ondulada)",
                        variable=self.m2_usar_vl).grid(row=1, column=0, columnspan=3, sticky='w', padx=4)
        self.m2_Vb = self._fila_campo(f, "Velocidad V", 30, "km/h", 2)
        self.m2_lam = self._fila_campo(f, "Longitud de onda λ", 5, "m", 3)
        self.m2_marcos['base'] = f
        f = ttk.Frame(self.m2_zona)
        self.m2_h = self._fila_campo(f, "Altura del resalto h", 0.08, "m", 0)
        self.m2_L = self._fila_campo(f, "Longitud del resalto L", 3, "m", 1)
        self.m2_Vr = self._fila_campo(f, "Velocidad V", 18, "km/h", 2)
        self.m2_marcos['reductor'] = f
        self._cambiar_excitacion()

        self.m2_superponer = tk.BooleanVar(value=False)
        ttk.Checkbutton(panel, text="Superponer con simulaciones anteriores",
                        variable=self.m2_superponer).grid(row=10, column=0, columnspan=3, sticky='w', padx=4)
        self.m2_aviso = ttk.Label(panel, text="", foreground='red', wraplength=270)
        self.m2_aviso.grid(row=11, column=0, columnspan=3, sticky='w', padx=4, pady=2)
        self._botones(panel, 2, 12)

        self.fig2, self.lienzo2, self.res2 = self._crear_zona_grafica(marco)
        gs = self.fig2.add_gridspec(2, 2)
        self.ax2_t = self.fig2.add_subplot(gs[0, :])
        self.ax2_M = self.fig2.add_subplot(gs[1, 0])
        self.ax2_TR = self.fig2.add_subplot(gs[1, 1])

    def _cambiar_excitacion(self, _evento=None):
        """Muestra solo los campos del tipo de excitación elegido."""
        tipo = TIPOS_EXC[self.m2_tipo.get()]
        for nombre, marco in self.m2_marcos.items():
            marco.pack_forget()
        self.m2_marcos[tipo].pack(anchor='w')

    def simular_modulo2(self):
        """Simula la vibración forzada y dibuja la respuesta, M contra r y TR contra r."""
        try:
            m = self._leer(self.m2_masa, 'masa m', 0, estricto=True)
            k = self._leer(self.m2_rigidez, 'rigidez k', 0, estricto=True)
            sistema = self._crear_sistema_1gdl(m, k, self.m2_modo, self.m2_amort)
            x0 = self._leer(self.m2_x0, 'x₀')
            v0 = self._leer(self.m2_v0, 'v₀')
            t_final = round(float(self.m2_tfinal.get()), 1)
            tipo = TIPOS_EXC[self.m2_tipo.get()]

            # parámetros de la excitación
            w = float(self.m2_r.get()) * sistema.wn
            if tipo == 'armonica':
                p = {'F0': self._leer(self.m2_F0, 'F₀', 0), 'w': w}
            elif tipo == 'desbalance':
                p = {'m0': self._leer(self.m2_m0, 'm₀', 0), 'e': self._leer(self.m2_e, 'e', 0), 'w': w}
            elif tipo == 'base':
                if self.m2_usar_vl.get():
                    V = self._leer(self.m2_Vb, 'V', 0, estricto=True) / 3.6
                    lam = self._leer(self.m2_lam, 'λ', 0, estricto=True)
                    w = 2 * np.pi * V / lam
                p = {'Y': self._leer(self.m2_Y, 'Y', 0), 'w': w}
            else:
                p = {'h': self._leer(self.m2_h, 'h', 0),
                     'L': self._leer(self.m2_L, 'L', 0, estricto=True),
                     'V': self._leer(self.m2_Vr, 'V', 0, estricto=True) / 3.6}

            sol = Solucionador('RK45')
            f_max = max(sistema.fn, w / (2 * np.pi)) if tipo != 'reductor' else \
                max(sistema.fn, p['V'] / p['L'])
            t = sol.malla_tiempo(t_final, f_max)
            fuerza = lambda tt: sistema.fuerza(tt, tipo, **p)
            x, v = sol.resolver_1gdl(sistema, t, x0, v0, fuerza)
            x_an = None
            error = None
            if tipo != 'reductor':
                x_an = sol.analitica_forzada(sistema, t, x0, v0, tipo, **p)
                error = sol.rmse(x, x_an)
        except Exception as error_:
            self._manejar_error(error_)
            return

        n = self._preparar(2, self.m2_superponer.get())
        color = COLORES((n - 1) % 10)
        zeta = sistema.zeta
        solo = n == 1
        self.ax2_t.plot(t, x, color=color, lw=1.5, label=f"Sim {n}: {self.m2_tipo.get()} (numérica)")
        if x_an is not None:
            self.ax2_t.plot(t, x_an, '--', color='black' if solo else color, lw=1.0, alpha=0.8,
                            label="analítica" if solo else None)
        est = sistema.estacionaria(tipo, **p) if tipo != 'reductor' else None
        if est is not None:
            A, psi = est
            self.ax2_t.plot(t, A * np.sin(w * t + psi), ':', color=color, lw=1.0, alpha=0.9,
                            label="estacionaria" if solo else None)
        self.ax2_t.legend(fontsize=8)

        # curvas M y TR contra r para varios zeta
        r_eje = np.linspace(0.0, 3.0, 600)
        if solo:
            for z in (0.05, 0.1, 0.25, 0.5, 1.0):
                self.ax2_M.plot(r_eje, SistemaVibratorio.factor_amplificacion(r_eje, z),
                                lw=0.9, label=f"ζ = {fmt(z, 2)}")
                self.ax2_TR.plot(r_eje, SistemaVibratorio.transmisibilidad(r_eje, z),
                                 lw=0.9, label=f"ζ = {fmt(z, 2)}")
            self.ax2_TR.axhline(1, color='gray', ls='--', lw=0.8)
            self.ax2_TR.axvline(np.sqrt(2), color='gray', ls='--', lw=0.8)
        if zeta > 0:
            self.ax2_M.plot(r_eje, SistemaVibratorio.factor_amplificacion(r_eje, zeta),
                            color=color, lw=2.2, label=f"Sim {n}: ζ = {fmt(zeta, 3)}")
            self.ax2_TR.plot(r_eje, SistemaVibratorio.transmisibilidad(r_eje, zeta),
                             color=color, lw=2.2, label=f"Sim {n}: ζ = {fmt(zeta, 3)}")
        r = w / sistema.wn
        if tipo != 'reductor':
            self._marcar_punto(self.ax2_M, r, SistemaVibratorio.factor_amplificacion(r, zeta), color)
            self._marcar_punto(self.ax2_TR, r, SistemaVibratorio.transmisibilidad(r, zeta), color)
        self.ax2_M.legend(fontsize=7)
        self.ax2_TR.legend(fontsize=7)
        self.lienzo2.draw()

        # advertencia de resonancia
        if tipo != 'reductor' and 0.8 < r < 1.2:
            self.m2_aviso.config(text=f"⚠ Cuidado: el sistema opera cerca de la resonancia (r = {fmt(r, 3)}).")
        else:
            self.m2_aviso.config(text="")

        lineas = [
            f"Simulación {n}: {self.m2_tipo.get()}",
            f"ωn = {fmt(sistema.wn)} rad/s   fn = {fmt(sistema.fn)} Hz   ζ = {fmt(zeta)} ({sistema.tipo})",
        ]
        if tipo != 'reductor':
            lineas.append(f"ω = {fmt(w)} rad/s   f = {fmt(w / (2 * np.pi))} Hz   r = {fmt(r)}")
            fase_txt = "indefinida" if est is None else \
                f"{fmt(float(np.degrees(SistemaVibratorio.fase(r, zeta))))}°"
            lineas.append(f"M = {fmt(float(SistemaVibratorio.factor_amplificacion(r, zeta)))}   "
                          f"TR = {fmt(float(SistemaVibratorio.transmisibilidad(r, zeta)))}   "
                          f"φ = {fase_txt}")
            if est is not None:
                lineas.append(f"Amplitud estacionaria X = {fmt(est[0])} m")
            else:
                lineas.append("Resonancia exacta sin amortiguamiento: la amplitud crece sin límite.")
            lineas.append(f"RMSE (numérica contra analítica) = {fmt(error)} m")
            lineas.append("Aislamiento (TR < 1): " + ("sí" if r > np.sqrt(2) else "no, r < √2"))
        else:
            T = p['L'] / p['V']
            lineas.append(f"V = {fmt(p['V'] * 3.6)} km/h   duración del paso = {fmt(T)} s")
            lineas.append(f"Desplazamiento máximo de la masa = {fmt(float(np.max(x)))} m")
            lineas.append(f"Velocidad crítica de una carretera ondulada de λ = {fmt(p['L'])} m: "
                          f"{fmt(sistema.fn * p['L'] * 3.6)} km/h")
        self._escribir(self.res2, "\n".join(lineas))
        e = 0.5 * sistema.masa * v ** 2 + 0.5 * sistema.rigidez * x ** 2
        self.ultimo[2] = {'t [s]': t, 'x [m]': x, 'v [m/s]': v, 'E [J]': e}

    @staticmethod
    def _marcar_punto(eje, r, valor, color):
        """Dibuja el punto de operación actual sobre una curva (si el valor es finito)."""
        if np.isfinite(valor):
            eje.plot([r], [valor], 'o', color=color, ms=8, mec='black', zorder=5)

    # ======================================================================
    # módulo 3: sistema de 2 GDL
    # ======================================================================
    def _crear_modulo3(self):
        """Pestaña del módulo 3 (2 GDL, cuarto de vehículo)."""
        marco = ttk.Frame(self.cuaderno)
        self.cuaderno.add(marco, text="Módulo 3. Sistema de 2 GDL")
        panel = ttk.LabelFrame(marco, text="Parámetros (soporte - k1,c1 - m1 - k2,c2 - m2)")
        panel.pack(side='left', fill='y', padx=6, pady=6)

        self.m3_m1 = self._fila_campo(panel, "m1 (rueda)", 36, "kg", 0)
        self.m3_m2 = self._fila_campo(panel, "m2 (carrocería)", 242, "kg", 1)
        self.m3_k1 = self._fila_campo(panel, "k1 (llanta)", 160000, "N/m", 2)
        self.m3_k2 = self._fila_campo(panel, "k2 (suspensión)", 16000, "N/m", 3)
        self.m3_c1 = self._fila_campo(panel, "c1", 0, "N·s/m", 4)
        self.m3_c2 = self._fila_campo(panel, "c2 (amortiguador)", 1000, "N·s/m", 5)

        marco_modo = ttk.Frame(panel)
        marco_modo.grid(row=6, column=0, columnspan=3, sticky='w', padx=4)
        ttk.Label(marco_modo, text="Condiciones iniciales:").pack(anchor='w')
        self.m3_modo = tk.StringVar(value='manual')
        ttk.Radiobutton(marco_modo, text="Escritas a mano", variable=self.m3_modo,
                        value='manual').pack(anchor='w')
        ttk.Radiobutton(marco_modo, text="Excitar solo el modo 1", variable=self.m3_modo,
                        value='modo1').pack(anchor='w')
        ttk.Radiobutton(marco_modo, text="Excitar solo el modo 2", variable=self.m3_modo,
                        value='modo2').pack(anchor='w')

        self.m3_amp = self._fila_campo(panel, "Amplitud del modo", 0.02, "m", 7)
        self.m3_x1 = self._fila_campo(panel, "x1(0)", 0.0, "m", 8)
        self.m3_x2 = self._fila_campo(panel, "x2(0)", 0.05, "m", 9)
        self.m3_v1 = self._fila_campo(panel, "v1(0)", 0.0, "m/s", 10)
        self.m3_v2 = self._fila_campo(panel, "v2(0)", 0.0, "m/s", 11)
        self.m3_tfinal = self._fila_deslizador(panel, "Tiempo de simulación", 1, 30, 3, "s", 12)
        self.m3_superponer = tk.BooleanVar(value=False)
        ttk.Checkbutton(panel, text="Superponer con simulaciones anteriores",
                        variable=self.m3_superponer).grid(row=13, column=0, columnspan=3, sticky='w', padx=4)
        self._botones(panel, 3, 14)

        self.fig3, self.lienzo3, self.res3 = self._crear_zona_grafica(marco)
        gs = self.fig3.add_gridspec(2, 2)
        self.ax3_modo = [self.fig3.add_subplot(gs[0, 0]), self.fig3.add_subplot(gs[0, 1])]
        self.ax3_t = self.fig3.add_subplot(gs[1, :])

    def simular_modulo3(self):
        """Calcula frecuencias y modos del sistema de 2 GDL y simula su respuesta en el tiempo."""
        try:
            datos = [self._leer(var, nombre) for var, nombre in (
                (self.m3_m1, 'm1'), (self.m3_m2, 'm2'), (self.m3_k1, 'k1'),
                (self.m3_k2, 'k2'), (self.m3_c1, 'c1'), (self.m3_c2, 'c2'))]
            sistema = SistemaDosGDL(*datos)
            w, f, modos = sistema.frecuencias_modos()
            modo = self.m3_modo.get()
            if modo == 'manual':
                x0 = np.array([self._leer(self.m3_x1, 'x1(0)'), self._leer(self.m3_x2, 'x2(0)')])
                v0 = np.array([self._leer(self.m3_v1, 'v1(0)'), self._leer(self.m3_v2, 'v2(0)')])
            else:
                amp = self._leer(self.m3_amp, 'amplitud del modo')
                x0 = amp * modos[:, 0 if modo == 'modo1' else 1]
                v0 = np.zeros(2)
            t_final = round(float(self.m3_tfinal.get()), 1)

            sol = Solucionador('RK45')
            t = sol.malla_tiempo(t_final, f[1])
            y = sol.resolver_2gdl(sistema, t, x0, v0)
            error = None
            if sistema.c1 == 0 and sistema.c2 == 0:
                x_an = sol.analitica_2gdl_sin_amortiguamiento(sistema, t, x0, v0)
                error = sol.rmse(y[:, :2].T, x_an)
        except Exception as error_:
            self._manejar_error(error_)
            return

        n = self._preparar(3, self.m3_superponer.get())
        color = COLORES((n - 1) % 10)
        for i, eje in enumerate(self.ax3_modo):
            eje.plot([1, 2], modos[:, i], 'o-', lw=1.5, ms=7, color=color,
                     label=f"Sim {n}: f{i + 1} = {fmt(f[i], 3)} Hz")
            en_fase = modos[0, i] * modos[1, i] > 0
            eje.set_title(f"Modo {i + 1} ({'en fase' if en_fase else 'en contrafase'})", fontsize=10)
            eje.legend(fontsize=7)
        self.ax3_t.plot(t, y[:, 0], color=color, lw=1.3, label=f"Sim {n}: x1 (m1, rueda)")
        self.ax3_t.plot(t, y[:, 1], '--', color=color, lw=1.3, label=f"Sim {n}: x2 (m2, carrocería)")
        self.ax3_t.legend(fontsize=8)
        self.lienzo3.draw()

        lineas = [
            f"Simulación {n}",
            f"ω1 = {fmt(w[0])} rad/s   f1 = {fmt(f[0])} Hz",
            f"ω2 = {fmt(w[1])} rad/s   f2 = {fmt(f[1])} Hz",
            f"Modo 1 (φ1) = [{fmt(modos[0, 0])}, {fmt(modos[1, 0])}]",
            f"Modo 2 (φ2) = [{fmt(modos[0, 1])}, {fmt(modos[1, 1])}]",
        ]
        if error is not None:
            lineas.append(f"RMSE (numérica contra analítica modal) = {fmt(error)} m")
        else:
            lineas.append("Con amortiguamiento no se compara con la analítica modal (solo vale con c1 = c2 = 0).")
        self._escribir(self.res3, "\n".join(lineas))
        self.ultimo[3] = {'t [s]': t, 'x1 [m]': y[:, 0], 'x2 [m]': y[:, 1],
                          'v1 [m/s]': y[:, 2], 'v2 [m/s]': y[:, 3]}

    # ======================================================================
    # formato de ejes, limpiar y exportar
    # ======================================================================
    def _formatear_ejes(self, modulo):
        """Borra los ejes del módulo y les pone título, etiquetas y rejilla."""
        if modulo == 1:
            ejes = [(self.ax1_x, "Desplazamiento (vibración libre)", "t [s]", "x [m]"),
                    (self.ax1_fase, "Diagrama de fase", "x [m]", "v [m/s]"),
                    (self.ax1_en, "Energía", "t [s]", "E [J]")]
        elif modulo == 2:
            ejes = [(self.ax2_t, "Respuesta en el tiempo (transitoria + estacionaria)", "t [s]", "x [m]"),
                    (self.ax2_M, "Factor de amplificación M", "r = ω/ωn", "M"),
                    (self.ax2_TR, "Transmisibilidad TR", "r = ω/ωn", "TR")]
        else:
            ejes = [(self.ax3_modo[0], "Modo 1", "masa", "desplazamiento relativo"),
                    (self.ax3_modo[1], "Modo 2", "masa", "desplazamiento relativo"),
                    (self.ax3_t, "Respuesta en el tiempo", "t [s]", "x [m]")]
        for eje, titulo, xl, yl in ejes:
            eje.clear()
            eje.set_title(titulo, fontsize=10)
            eje.set_xlabel(xl)
            eje.set_ylabel(yl)
            eje.grid(True, alpha=0.3)
        if modulo == 2:
            self.ax2_M.set_ylim(0, 6)
            self.ax2_TR.set_ylim(0, 6)
        if modulo == 3:
            for eje in self.ax3_modo:
                eje.axhline(0, color='gray', lw=0.8)
                eje.set_xticks([1, 2])
                eje.set_xticklabels(["m1", "m2"])
                eje.set_xlim(0.5, 2.5)
        self.lienzo_de(modulo).draw()

    def lienzo_de(self, modulo):
        """Devuelve el lienzo (canvas) del módulo."""
        return {1: self.lienzo1, 2: self.lienzo2, 3: self.lienzo3}[modulo]

    def limpiar(self, modulo):
        """Botón Limpiar: borra gráficas, resultados y avisos del módulo."""
        self._formatear_ejes(modulo)
        self.contador[modulo] = 0
        self.ultimo.pop(modulo, None)
        self._escribir({1: self.res1, 2: self.res2, 3: self.res3}[modulo], "")
        if modulo == 2:
            self.m2_aviso.config(text="")

    def exportar(self):
        """Botón Exportar: guarda los datos en CSV y la figura en PNG (mismo nombre)."""
        modulo = self._modulo_activo()
        if modulo not in self.ultimo:
            messagebox.showinfo("Exportar", "Primero presione 'Simular' en esta pestaña.")
            return
        ruta = filedialog.asksaveasfilename(
            title="Guardar resultados", defaultextension=".csv",
            initialfile=f"modulo{modulo}_resultados.csv", filetypes=[("CSV", "*.csv")])
        if not ruta:
            return
        try:
            ruta = Path(ruta)
            pd.DataFrame(self.ultimo[modulo]).to_csv(ruta, index=False)
            figura = {1: self.fig1, 2: self.fig2, 3: self.fig3}[modulo]
            png = ruta.with_suffix('.png')
            figura.savefig(png, dpi=150)
        except OSError as error:
            messagebox.showerror("Error al guardar", f"No se pudo guardar el archivo:\n{error}")
            return
        messagebox.showinfo("Exportar", f"Archivos guardados:\n{ruta}\n{png}")
