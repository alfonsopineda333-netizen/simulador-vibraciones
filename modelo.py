"""
modelo.py
Modelo físico de los sistemas vibratorios.
Este archivo no usa ninguna ventana: se puede importar y usar desde la consola.

"""

import numpy as np
from scipy.linalg import eigh

TOL_CRITICO = 1e-6  # tolerancia para decir que zeta es igual a 1


def a_numero(valor, nombre):
    """Convierte un dato a float. Si no es un número válido lanza ValueError.

    Acepta coma o punto decimal cuando el dato llega como texto.
    """
    try:
        if isinstance(valor, str):
            valor = valor.strip().replace(',', '.')
        numero = float(valor)
    except (TypeError, ValueError):
        raise ValueError(f"'{nombre}' debe ser un número (se recibió: {valor!r}).") from None
    if not np.isfinite(numero):
        raise ValueError(f"'{nombre}' debe ser un número finito.")
    return numero


class SistemaVibratorio:
    """Sistema masa-resorte-amortiguador de un grado de libertad.

    Ecuación de movimiento: m x'' + c x' + k x = F(t)

    Se puede dar el amortiguamiento como c [N·s/m] o como zeta (adimensional),
    pero no los dos a la vez. Si no se da ninguno, c = 0.
    """

    TIPOS_EXCITACION = ('armonica', 'desbalance', 'base', 'reductor')

    def __init__(self, masa, rigidez, amortiguamiento=None, zeta=None):
        """Crea el sistema y valida los datos (m > 0, k > 0, c >= 0)."""
        self.masa = a_numero(masa, 'masa m')
        self.rigidez = a_numero(rigidez, 'rigidez k')
        if self.masa <= 0:
            raise ValueError("La masa m debe ser mayor que cero.")
        if self.rigidez <= 0:
            raise ValueError("La rigidez k debe ser mayor que cero.")
        if amortiguamiento is not None and zeta is not None:
            raise ValueError("Indique el amortiguamiento como c o como zeta, no los dos.")

        if zeta is not None:
            z = a_numero(zeta, 'razón de amortiguamiento ζ')
            if z < 0:
                raise ValueError("La razón de amortiguamiento ζ no puede ser negativa.")
            self.amortiguamiento = z * self.cc  # c = zeta * cc
        else:
            c = 0.0 if amortiguamiento is None else a_numero(amortiguamiento, 'amortiguamiento c')
            if c < 0:
                raise ValueError("El amortiguamiento c no puede ser negativo.")
            self.amortiguamiento = c

    # ---------------- parámetros característicos ----------------
    @property
    def wn(self):
        """Frecuencia natural [rad/s]."""
        return np.sqrt(self.rigidez / self.masa)

    @property
    def fn(self):
        """Frecuencia natural [Hz]."""
        return self.wn / (2 * np.pi)

    @property
    def Tn(self):
        """Periodo natural [s]."""
        return 1.0 / self.fn

    @property
    def cc(self):
        """Amortiguamiento crítico [N·s/m]."""
        return 2 * np.sqrt(self.rigidez * self.masa)

    @property
    def zeta(self):
        """Razón de amortiguamiento (adimensional)."""
        return self.amortiguamiento / self.cc

    @property
    def wd(self):
        """Frecuencia amortiguada [rad/s]. Vale 0 si el sistema no oscila."""
        z = self.zeta
        if z < 1 - TOL_CRITICO:
            return self.wn * np.sqrt(1 - z ** 2)
        return 0.0

    @property
    def tipo(self):
        """Tipo de amortiguamiento (se identifica automáticamente con zeta)."""
        z = self.zeta
        if self.amortiguamiento == 0:
            return 'sin amortiguamiento'
        if z < 1 - TOL_CRITICO:
            return 'subamortiguado'
        if z <= 1 + TOL_CRITICO:
            return 'críticamente amortiguado'
        return 'sobreamortiguado'

    # ---------------- respuesta en frecuencia (r = w / wn) ----------------
    @staticmethod
    def factor_amplificacion(r, zeta):
        """Factor de amplificación M = 1 / sqrt((1 - r²)² + (2 ζ r)²)."""
        r = np.asarray(r, dtype=float)
        with np.errstate(divide='ignore'):   # si zeta = 0 y r = 1, M vale infinito
            return 1.0 / np.sqrt((1 - r ** 2) ** 2 + (2 * zeta * r) ** 2)

    @staticmethod
    def fase(r, zeta):
        """Ángulo de fase φ en radianes (0 <= φ <= π). Usa arctan2 para el cuadrante."""
        r = np.asarray(r, dtype=float)
        return np.arctan2(2 * zeta * r, 1 - r ** 2)

    @staticmethod
    def transmisibilidad(r, zeta):
        """Razón de transmisibilidad TR = sqrt(1 + (2ζr)²) * M."""
        r = np.asarray(r, dtype=float)
        return np.sqrt(1 + (2 * zeta * r) ** 2) * SistemaVibratorio.factor_amplificacion(r, zeta)

    @staticmethod
    def pico_resonancia(zeta):
        """Devuelve (r_pico, M_max). Solo es válido para zeta < 1/sqrt(2).

        Si zeta = 0 el pico es infinito. Si zeta >= 1/sqrt(2) devuelve None.
        """
        if zeta == 0:
            return 1.0, np.inf
        if zeta < 1 / np.sqrt(2):
            r_pico = np.sqrt(1 - 2 * zeta ** 2)
            m_max = 1.0 / (2 * zeta * np.sqrt(1 - zeta ** 2))
            return r_pico, m_max
        return None

    # ---------------- fuerzas de excitación ----------------
    def fuerza_armonica(self, t, F0, w):
        """F(t) = F0 cos(w t)."""
        return F0 * np.cos(w * np.asarray(t, dtype=float))

    def fuerza_desbalance(self, t, m0, e, w):
        """Desbalance rotatorio: F(t) = m0 e w² sin(w t)."""
        return m0 * e * w ** 2 * np.sin(w * np.asarray(t, dtype=float))

    def fuerza_base(self, t, Y, w):
        """Movimiento de la base y(t) = Y sin(w t). Fuerza equivalente: c y' + k y."""
        t = np.asarray(t, dtype=float)
        return self.rigidez * Y * np.sin(w * t) + self.amortiguamiento * Y * w * np.cos(w * t)

    def fuerza_reductor(self, t, h, L, V):
        """Paso por un reductor de velocidad (resalto) de altura h, longitud L y velocidad V.

        El perfil es y(t) = (h/2)(1 - cos(2π V t / L)) mientras el vehículo está sobre el resalto
        (0 <= t <= L/V). Fuerza equivalente: c y' + k y.
        """
        t = np.asarray(t, dtype=float)
        w = 2 * np.pi * V / L
        y = 0.5 * h * (1 - np.cos(w * t))
        ydot = 0.5 * h * w * np.sin(w * t)
        sobre_el_resalto = (t >= 0) & (t <= L / V)
        return np.where(sobre_el_resalto, self.rigidez * y + self.amortiguamiento * ydot, 0.0)

    def fuerza(self, t, tipo, **p):
        """Calcula F(t) según el tipo de excitación ('armonica', 'desbalance', 'base', 'reductor')."""
        if tipo == 'armonica':
            return self.fuerza_armonica(t, p['F0'], p['w'])
        if tipo == 'desbalance':
            return self.fuerza_desbalance(t, p['m0'], p['e'], p['w'])
        if tipo == 'base':
            return self.fuerza_base(t, p['Y'], p['w'])
        if tipo == 'reductor':
            return self.fuerza_reductor(t, p['h'], p['L'], p['V'])
        raise ValueError(f"Tipo de excitación desconocido: {tipo!r}")

    def estacionaria(self, tipo, **p):
        """Respuesta estacionaria x_ss(t) = A sin(w t + psi). Devuelve (A, psi).

        Recibe los mismos parámetros que fuerza(): la frecuencia w va dentro de p.

        Devuelve None si el sistema está en resonancia exacta sin amortiguamiento
        (en ese caso la amplitud crece con el tiempo y no hay estado estacionario).
        """
        w = p['w']
        r = w / self.wn
        z = self.zeta
        d = np.sqrt((1 - r ** 2) ** 2 + (2 * z * r) ** 2)
        if d < 1e-9:
            return None
        phi = float(np.arctan2(2 * z * r, 1 - r ** 2))
        if tipo == 'armonica':
            A = (p['F0'] / self.rigidez) / d
            psi = np.pi / 2 - phi            # X cos(wt - phi) = X sin(wt - phi + pi/2)
        elif tipo == 'desbalance':
            A = (p['m0'] * p['e'] / self.masa) * r ** 2 / d
            psi = -phi
        elif tipo == 'base':
            A = p['Y'] * np.sqrt(1 + (2 * z * r) ** 2) / d
            psi = -(phi - np.arctan(2 * z * r))
        else:
            raise ValueError("No hay respuesta estacionaria para este tipo de excitación.")
        return float(A), float(psi)

    # ---------------- formulación para la solución numérica ----------------
    def ecuacion_estado(self, t, y, fuerza=None):
        """Derivada del vector de estado y = [x, x'] (formulación de primer orden)."""
        F = 0.0 if fuerza is None else float(fuerza(t))
        return [y[1], (F - self.amortiguamiento * y[1] - self.rigidez * y[0]) / self.masa]

    def resumen(self):
        """Diccionario con los parámetros característicos del sistema."""
        return {
            'wn [rad/s]': self.wn, 'fn [Hz]': self.fn, 'Tn [s]': self.Tn,
            'cc [N·s/m]': self.cc, 'zeta': self.zeta, 'wd [rad/s]': self.wd,
            'tipo': self.tipo,
        }


class SistemaDosGDL:
    """Sistema de dos grados de libertad con las dos masas en serie.

    Soporte fijo --(k1, c1)-- m1 --(k2, c2)-- m2

    M x'' + C x' + K x = F(t) con
    M = [[m1, 0], [0, m2]], C = [[c1+c2, -c2], [-c2, c2]], K = [[k1+k2, -k2], [-k2, k2]].

    Para un cuarto de vehículo, m1 es la rueda (unida al suelo por la llanta k1, c1)
    y m2 es la carrocería (unida a la rueda por la suspensión k2, c2).
    """

    def __init__(self, m1, m2, k1, k2, c1, c2):
        """Crea el sistema y valida los datos (masas > 0, rigideces > 0, amortiguamientos >= 0)."""
        datos = {'m1': m1, 'm2': m2, 'k1': k1, 'k2': k2, 'c1': c1, 'c2': c2}
        v = {nombre: a_numero(valor, nombre) for nombre, valor in datos.items()}
        for nombre in ('m1', 'm2'):
            if v[nombre] <= 0:
                raise ValueError(f"La masa {nombre} debe ser mayor que cero.")
        for nombre in ('k1', 'k2'):
            if v[nombre] <= 0:
                raise ValueError(f"La rigidez {nombre} debe ser mayor que cero.")
        for nombre in ('c1', 'c2'):
            if v[nombre] < 0:
                raise ValueError(f"El amortiguamiento {nombre} no puede ser negativo.")

        self.m1, self.m2 = v['m1'], v['m2']
        self.k1, self.k2 = v['k1'], v['k2']
        self.c1, self.c2 = v['c1'], v['c2']

        self.M = np.array([[self.m1, 0.0], [0.0, self.m2]])
        self.C = np.array([[self.c1 + self.c2, -self.c2], [-self.c2, self.c2]])
        self.K = np.array([[self.k1 + self.k2, -self.k2], [-self.k2, self.k2]])

        # matriz del sistema de primer orden: y' = A y, con y = [x1, x2, v1, v2]
        Minv = np.linalg.inv(self.M)
        self.A = np.block([[np.zeros((2, 2)), np.eye(2)],
                           [-Minv @ self.K, -Minv @ self.C]])

    def valores_propios(self):
        """Resuelve det(K - w² M) = 0. Devuelve (w, Phi) con los modos normalizados por la masa."""
        w2, Phi = eigh(self.K, self.M)  # w2 ordenado de menor a mayor
        return np.sqrt(w2), Phi

    def frecuencias_modos(self):
        """Devuelve (w [rad/s], f [Hz], modos) con cada modo escalado a máximo valor absoluto 1.

        Cada columna de 'modos' es un modo. Se deja positivo el desplazamiento de m1.
        """
        w, Phi = self.valores_propios()
        modos = np.zeros_like(Phi)
        for i in range(2):
            col = Phi[:, i] / np.max(np.abs(Phi[:, i]))
            if col[0] < 0:
                col = -col
            modos[:, i] = col
        return w, w / (2 * np.pi), modos

    def ecuacion_estado(self, t, y):
        """Derivada del vector de estado y = [x1, x2, v1, v2] (sin fuerza externa)."""
        return self.A @ y
