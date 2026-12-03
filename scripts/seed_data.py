"""Genera datos de prueba realistas y coherentes para las dos bases operativas.

    python scripts/seed_data.py            # carga datos (falla si ya existen)
    python scripts/seed_data.py --reset    # vacía las bases operativas y vuelve a cargar
    python scripts/seed_data.py --semilla 7

Características de los datos generados:
- Período: 2025-01-01 a 2026-11-30 (23 meses) con crecimiento, estacionalidad
  (diciembre alto, enero bajo), efecto fin de semana y horas pico.
- Ciudades: Maracaibo, San Francisco y Caracas.
- 65 clientes usan AMBAS aplicaciones (misma cédula): permiten demostrar la
  integración de clientes en el Data Warehouse.
- La app de delivery recibe datos "sucios" (mayúsculas, espacios, cédulas y
  teléfonos con distintos formatos, ciudades abreviadas, fechas en UTC) para que
  el ETL tenga que limpiar y homologar.
- 3 clientes tienen una cuenta duplicada en delivery y 7 no registraron cédula
  (2 de ellos también usan viajes y se integran por correo electrónico).
- 3 pedidos con anomalías controladas (total negativo, cliente inexistente,
  producto inexistente) para demostrar el manejo de rechazos y advertencias.
La generación es determinista (semilla fija): siempre produce los mismos datos.
"""
from __future__ import annotations

import argparse
import math
import random
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone

import _bootstrap  # noqa: F401
import catalogos as cat
from bson import ObjectId
from psycopg2.extras import execute_values

from etl.db import conectar_delivery, conectar_viajes

FECHA_INICIO = date(2025, 1, 1)
FECHA_FIN = date(2026, 11, 30)
DESFASE_UTC = timedelta(hours=4)  # hora local Venezuela = UTC-4

N_CLIENTES_VIAJES = 160
N_CLIENTES_SOLO_DELIVERY = 80
N_CLIENTES_COMPARTIDOS = 65
N_CONDUCTORES = 40
N_REPARTIDORES = 32

CATEGORIA_TIPOS = {
    "Moto": {"moto"},
    "Economico": {"sedan"},
    "Confort": {"sedan_reciente", "suv"},
    "XL": {"suv", "van"},
}


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def sin_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def a_utc(dt_local: datetime) -> datetime:
    """Convierte una hora local de Venezuela a UTC (como la guarda la app de delivery)."""
    return (dt_local + DESFASE_UTC).replace(tzinfo=timezone.utc)


def dias(desde: date, hasta: date):
    d = desde
    while d <= hasta:
        yield d
        d += timedelta(days=1)


class Generador:
    def __init__(self, semilla: int):
        self.rng = random.Random(semilla)

    # -- utilidades aleatorias ------------------------------------------------
    def poisson(self, lam: float) -> int:
        limite, k, p = math.exp(-lam), 0, 1.0
        while True:
            p *= self.rng.random()
            if p <= limite:
                return k
            k += 1

    def fecha_entre(self, desde: date, hasta: date) -> date:
        return desde + timedelta(days=self.rng.randint(0, (hasta - desde).days))

    def momento(self, dia: date, pesos_hora) -> datetime:
        hora = self.rng.choices(range(24), weights=pesos_hora)[0]
        return datetime(dia.year, dia.month, dia.day, hora, self.rng.randint(0, 59), self.rng.randint(0, 59))

    def oid(self, dt_local: datetime) -> ObjectId:
        """ObjectId determinista cuyo timestamp coincide con la fecha de creación."""
        segundos = int(a_utc(dt_local).timestamp())
        return ObjectId(segundos.to_bytes(4, "big") + self.rng.randbytes(8))

    def ciudad_aleatoria(self) -> str:
        nombres = list(cat.CIUDADES)
        return self.rng.choices(nombres, weights=[cat.CIUDADES[c]["peso"] for c in nombres])[0]

    def zona_aleatoria(self, ciudad: str) -> str:
        return self.rng.choice(cat.CIUDADES[ciudad]["zonas"])[0]

    def factor_demanda(self, dia: date, factores_dia, crecimiento: float) -> float:
        t = (dia - FECHA_INICIO).days / (FECHA_FIN - FECHA_INICIO).days
        return (1 + crecimiento * t) * factores_dia[dia.weekday()] * cat.FACTOR_MES[dia.month]

    # -- personas -----------------------------------------------------------
    def generar_personas(self, cantidad: int) -> list[dict]:
        personas, cedulas, correos = [], set(), set()
        while len(personas) < cantidad:
            sexo = self.rng.choice("FM")
            nombre = self.rng.choice(cat.NOMBRES_F if sexo == "F" else cat.NOMBRES_M)
            apellido = self.rng.choice(cat.APELLIDOS)
            cedula = self.rng.randint(8_000_000, 31_000_000)
            if cedula in cedulas:
                continue
            base = f"{sin_acentos(nombre).lower()}.{sin_acentos(apellido).lower()}"
            correo = f"{base}@{self.rng.choice(cat.DOMINIOS_CORREO)}"
            n = 1
            while correo in correos:
                n += 1
                correo = f"{base}{n}@{self.rng.choice(cat.DOMINIOS_CORREO)}"
            cedulas.add(cedula)
            correos.add(correo)
            ciudad = self.ciudad_aleatoria()
            personas.append({
                "nombre": nombre,
                "apellido": apellido,
                "cedula": cedula,
                "correo": correo,
                "prefijo": self.rng.choice(cat.PREFIJOS_TELEFONO),
                "numero": f"{self.rng.randint(0, 9_999_999):07d}",
                "fecha_nacimiento": self.fecha_entre(date(1962, 1, 1), date(2006, 12, 31)),
                "ciudad": ciudad,
                "zona": self.zona_aleatoria(ciudad),
                # Intensidad de uso (distribución de Pareto: pocos clientes muy frecuentes)
                "peso": min(self.rng.paretovariate(1.8), 8.0),
            })
        return personas

    def fecha_registro(self) -> datetime:
        if self.rng.random() < 0.55:
            d = self.fecha_entre(date(2024, 3, 1), date(2024, 12, 31))
        else:
            d = self.fecha_entre(date(2025, 1, 1), date(2026, 10, 31))
        return datetime(d.year, d.month, d.day, self.rng.randint(7, 22), self.rng.randint(0, 59))


# ---------------------------------------------------------------------------
# BASE DE DATOS DE VIAJES (PostgreSQL)
# ---------------------------------------------------------------------------
def sembrar_viajes(g: Generador, conn, personas_viajes: list[dict]) -> dict:
    rng = g.rng
    cur = conn.cursor()

    # Ubicaciones
    filas = [(c, z, info["estado"], lat, lon)
             for c, info in cat.CIUDADES.items() for z, lat, lon in info["zonas"]]
    ids = execute_values(cur, "INSERT INTO ubicaciones (ciudad, zona, estado, latitud, longitud) "
                              "VALUES %s RETURNING ubicacion_id", filas, page_size=len(filas), fetch=True)
    ubic = {(f[0], f[1]): i[0] for f, i in zip(filas, ids)}

    # Clientes
    filas = []
    for p in personas_viajes:
        formato = rng.random()
        if formato < 0.7:
            tel = f"{p['prefijo']}-{p['numero']}"
        elif formato < 0.9:
            tel = f"{p['prefijo']}{p['numero']}"
        else:
            tel = f"{p['prefijo']} {p['numero'][:3]} {p['numero'][3:]}"
        correo = p["correo"]
        if rng.random() < 0.1:  # algunos usuarios escriben su correo con mayúsculas
            correo = correo.capitalize()
        p["registro_viajes"] = g.fecha_registro()
        filas.append((f"V-{p['cedula']}", p["nombre"], p["apellido"], correo, tel,
                      p["fecha_nacimiento"], ubic[(p["ciudad"], p["zona"])], p["registro_viajes"]))
    ids = execute_values(cur, "INSERT INTO clientes (cedula, nombre, apellido, email, telefono, "
                              "fecha_nacimiento, ubicacion_id, fecha_registro) VALUES %s RETURNING cliente_id",
                         filas, page_size=len(filas), fetch=True)
    for p, i in zip(personas_viajes, ids):
        p["cliente_id_viajes"] = i[0]

    # Conductores y vehículos
    tipos = ["moto"] * 9 + ["sedan"] * 21 + ["suv"] * 7 + ["van"] * 3
    conductores = g.generar_personas(N_CONDUCTORES)
    filas_c = []
    for idx, (c, tipo) in enumerate(zip(conductores, tipos)):
        # Los primeros de cada tipo ingresan temprano para garantizar disponibilidad
        temprano = idx % 7 == 0 or rng.random() < 0.7
        ingreso = g.fecha_entre(date(2023, 6, 1), date(2024, 12, 15)) if temprano \
            else g.fecha_entre(date(2025, 1, 1), date(2025, 9, 30))
        c.update(tipo=tipo, ingreso=ingreso)
        estado = "activo"
        if idx in (5, 17, 29):
            estado = "inactivo"
        elif idx == 33:
            estado = "suspendido"
        filas_c.append((f"V-{c['cedula']}", c["nombre"], c["apellido"], f"{c['prefijo']}-{c['numero']}",
                        f"LIC-{c['cedula']}", ingreso, estado))
    ids = execute_values(cur, "INSERT INTO conductores (cedula, nombre, apellido, telefono, licencia, "
                              "fecha_ingreso, estado) VALUES %s RETURNING conductor_id",
                         filas_c, page_size=len(filas_c), fetch=True)
    placas = set()
    filas_v = []
    for c, i in zip(conductores, ids):
        c["conductor_id"] = i[0]
        marca, modelo = rng.choice(cat.VEHICULOS[c["tipo"]])
        anio = rng.randint(2008, 2024)
        while True:
            letras = "".join(rng.choice("ABCDEFGHJKLMNPRSTUVWXYZ") for _ in range(3))
            placa = f"{letras}{rng.randint(10, 99)}{rng.choice('ABCDEFGH')}" if c["tipo"] != "moto" \
                else f"{letras}{rng.randint(100, 999)}"
            if placa not in placas:
                placas.add(placa)
                break
        c["anio"] = anio
        filas_v.append((c["conductor_id"], placa, marca, modelo, anio, rng.choice(cat.COLORES), c["tipo"]))
    ids = execute_values(cur, "INSERT INTO vehiculos (conductor_id, placa, marca, modelo, anio, color, "
                              "tipo_vehiculo) VALUES %s RETURNING vehiculo_id", filas_v,
                         page_size=len(filas_v), fetch=True)
    for c, i in zip(conductores, ids):
        c["vehiculo_id"] = i[0]
        c["tipos_servicio"] = {c["tipo"]} | ({"sedan_reciente"} if c["tipo"] == "sedan" and c["anio"] >= 2016 else set())

    # Tarifas (dos versiones: 2025 y 2026 con aumento de 10 %)
    tarifas = {}
    for anio, factor, desde, hasta in ((2025, 1.0, date(2025, 1, 1), date(2025, 12, 31)),
                                       (2026, cat.AJUSTE_TARIFAS_2026, date(2026, 1, 1), None)):
        for categoria, (base, km, minuto, minima, comision) in cat.TARIFAS_2025.items():
            valores = (round(base * factor, 2), round(km * factor, 2), round(minuto * factor, 2),
                       round(minima * factor, 2))
            cur.execute("INSERT INTO tarifas (categoria, tarifa_base, precio_km, precio_minuto, tarifa_minima, "
                        "comision_pct, vigente_desde, vigente_hasta) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) "
                        "RETURNING tarifa_id", (categoria, *valores, comision, desde, hasta))
            tarifas[(categoria, anio)] = (cur.fetchone()[0], *valores)

    # Viajes
    clientes_ordenados = sorted(personas_viajes, key=lambda p: p["registro_viajes"])
    viajes, pagos_por_viaje = [], []
    calificaciones = {}
    for dia in dias(FECHA_INICIO, FECHA_FIN):
        n = g.poisson(5.2 * g.factor_demanda(dia, cat.FACTOR_DIA_VIAJES, 0.8))
        for _ in range(n):
            solicitud = g.momento(dia, cat.PESO_HORA_VIAJES)
            elegibles = [p for p in clientes_ordenados if p["registro_viajes"] <= solicitud]
            if not elegibles:
                continue
            cliente = rng.choices(elegibles, weights=[p["peso"] for p in elegibles])[0]
            ciudad = cliente["ciudad"] if rng.random() < 0.92 else g.ciudad_aleatoria()
            origen = cliente["zona"] if ciudad == cliente["ciudad"] and rng.random() < 0.5 else g.zona_aleatoria(ciudad)
            destino = g.zona_aleatoria(ciudad)
            while destino == origen:
                destino = g.zona_aleatoria(ciudad)

            categoria = rng.choices(["Moto", "Economico", "Confort", "XL"], weights=[25, 45, 20, 10])[0]
            disponibles = [c for c in conductores
                           if c["ingreso"] <= dia and c["tipos_servicio"] & CATEGORIA_TIPOS[categoria]]
            if not disponibles:
                categoria = "Economico"
                disponibles = [c for c in conductores if c["ingreso"] <= dia and "sedan" in c["tipos_servicio"]]
            tarifa_id, base, precio_km, precio_min, minima = tarifas[(categoria, 2025 if dia.year == 2025 else 2026)]

            estado = rng.choices(["completado", "cancelado_cliente", "cancelado_conductor"], weights=[86, 9, 5])[0]
            conductor = rng.choice(disponibles)
            if estado == "cancelado_cliente" and rng.random() < 0.5:
                conductor = None  # canceló antes de que se asignara un conductor

            fila = {
                "cliente_id": cliente["cliente_id_viajes"],
                "conductor_id": conductor["conductor_id"] if conductor else None,
                "vehiculo_id": conductor["vehiculo_id"] if conductor else None,
                "tarifa_id": tarifa_id,
                "origen": ubic[(ciudad, origen)],
                "destino": ubic[(ciudad, destino)],
                "solicitud": solicitud,
                "inicio": None, "fin": None, "distancia": None, "duracion": None,
                "monto_tarifa": 0, "propina": 0, "monto_total": 0,
                "estado": estado, "calificacion": None,
            }
            pagos = []
            if estado == "completado":
                distancia = round(max(1.2, rng.gauss(7.0, 3.5)), 2)
                velocidad = rng.uniform(18, 32) * (0.7 if solicitud.hour in (7, 8, 17, 18, 19) else 1.0)
                duracion = round(distancia / velocidad * 60 + rng.uniform(1, 4), 1)
                inicio = solicitud + timedelta(minutes=rng.uniform(2, 12))
                fin = inicio + timedelta(minutes=duracion)
                monto = round(max(minima, base + precio_km * distancia + precio_min * duracion), 2)
                metodo = rng.choices(["EFECTIVO", "TARJETA_CREDITO", "TARJETA_DEBITO", "PAGO_MOVIL", "BILLETERA"],
                                     weights=[28, 14, 20, 32, 6])[0]
                propina = 0.0
                if metodo != "EFECTIVO" and rng.random() < 0.25:
                    propina = round(rng.uniform(0.5, 3.0), 2)
                elif metodo == "EFECTIVO" and rng.random() < 0.10:
                    propina = 1.0
                total = round(monto + propina, 2)
                calif = rng.choices([5, 4, 3, 2, 1], weights=[55, 28, 10, 4, 3])[0] if rng.random() < 0.8 else None
                fila.update(inicio=inicio, fin=fin, distancia=distancia, duracion=duracion,
                            monto_tarifa=monto, propina=propina, monto_total=total, calificacion=calif)
                if calif:
                    calificaciones.setdefault(conductor["conductor_id"], []).append(calif)
                momento_pago = fin + timedelta(minutes=1)
                if metodo.startswith("TARJETA") and rng.random() < 0.04:
                    # tarjeta rechazada; el cliente paga luego con pago móvil
                    pagos.append((metodo, total, "rechazado", momento_pago))
                    metodo, momento_pago = "PAGO_MOVIL", momento_pago + timedelta(minutes=3)
                estado_pago = "reembolsado" if rng.random() < 0.01 else "aprobado"
                pagos.append((metodo, total, estado_pago, momento_pago))
            viajes.append(fila)
            pagos_por_viaje.append(pagos)

    columnas = ("cliente_id", "conductor_id", "vehiculo_id", "tarifa_id", "origen", "destino", "solicitud",
                "inicio", "fin", "distancia", "duracion", "monto_tarifa", "propina", "monto_total",
                "estado", "calificacion")
    filas = [tuple(v[c] for c in columnas) for v in viajes]
    ids = []
    for i in range(0, len(filas), 1000):
        lote = filas[i:i + 1000]
        ids += execute_values(
            cur,
            "INSERT INTO viajes (cliente_id, conductor_id, vehiculo_id, tarifa_id, origen_ubicacion_id, "
            "destino_ubicacion_id, fecha_solicitud, fecha_inicio, fecha_fin, distancia_km, duracion_min, "
            "monto_tarifa, propina, monto_total, estado, calificacion_cliente) VALUES %s RETURNING viaje_id",
            lote, page_size=len(lote), fetch=True)

    filas_pago = []
    for (viaje_id,), pagos in zip(ids, pagos_por_viaje):
        for metodo, monto, estado, momento in pagos:
            ref = None if metodo == "EFECTIVO" else f"REF{rng.randint(10**9, 10**10 - 1)}"
            filas_pago.append((viaje_id, metodo, monto, estado, ref, momento))
    execute_values(cur, "INSERT INTO pagos (viaje_id, metodo_pago, monto, estado, referencia, fecha_pago) "
                        "VALUES %s", filas_pago, page_size=1000)

    # Calificación promedio de cada conductor según sus viajes
    for conductor_id, notas in calificaciones.items():
        cur.execute("UPDATE conductores SET calificacion_promedio = %s WHERE conductor_id = %s",
                    (round(sum(notas) / len(notas), 2), conductor_id))
    conn.commit()
    cur.close()
    return {"ubicaciones": len(ubic), "clientes": len(personas_viajes), "conductores": len(conductores),
            "vehiculos": len(conductores), "tarifas": len(tarifas), "viajes": len(viajes),
            "pagos": len(filas_pago)}


# ---------------------------------------------------------------------------
# BASE DE DATOS DE DELIVERY (MongoDB)
# ---------------------------------------------------------------------------
def variante_texto(rng, texto: str) -> str:
    """Escritura libre del usuario: minúsculas, mayúsculas, sin acentos o espacios extra."""
    return rng.choice([texto, texto, texto.lower(), texto.upper(), sin_acentos(texto), f" {texto}  "])


def variante_nombre(rng, nombre: str, apellido: str) -> str:
    completo = f"{nombre} {apellido}"
    return rng.choice([completo, completo, sin_acentos(completo).lower(), completo.upper(),
                       f"{nombre}  {apellido} ", sin_acentos(completo)])


def variante_documento(rng, cedula: int) -> str:
    puntos = f"{cedula:,}".replace(",", ".")
    return rng.choice([f"V-{cedula}", f"V{cedula}", puntos, f"v-{puntos}", str(cedula), f"V {cedula}"])


def variante_telefono(rng, prefijo: str, numero: str) -> str:
    sin_cero = prefijo[1:]
    return rng.choice([f"+58 {sin_cero} {numero}", f"+58-{sin_cero}-{numero[:3]}-{numero[3:]}",
                       f"{prefijo}{numero}", f"({prefijo}) {numero[:3]} {numero[3:5]} {numero[5:]}",
                       f"58{sin_cero}{numero}"])


def sembrar_delivery(g: Generador, db, compartidos: list[dict], solo_delivery: list[dict]) -> dict:
    rng = g.rng
    ahora = datetime.now(timezone.utc)

    # Comercios y productos
    comercios, productos = [], []
    for i, (nombre, categoria, cocina, ciudad, plantilla) in enumerate(cat.COMERCIOS, start=1):
        alta = datetime.combine(g.fecha_entre(date(2024, 1, 1), date(2024, 12, 1)), datetime.min.time())
        com = {
            "_id": g.oid(alta), "codigo": f"COM-{i:03d}", "nombre": nombre, "categoria": categoria,
            "tipo_cocina": cocina,
            "direccion": {"ciudad": ciudad, "sector": g.zona_aleatoria(ciudad), "referencia": "Local comercial"},
            "telefono": f"{rng.choice(cat.PREFIJOS_TELEFONO)}-{rng.randint(0, 9_999_999):07d}",
            "calificacion": round(rng.uniform(3.6, 4.9), 1),
            "comision_pct": float(rng.choice([12, 15, 18, 20, 22, 25])),
            "activo": True, "fecha_alta": a_utc(alta), "actualizado_en": ahora,
            "_popularidad": rng.uniform(0.5, 3.0),
        }
        comercios.append(com)
        factor_ciudad = 1.10 if ciudad == "Caracas" else 1.0
        com["_productos"] = []
        for nombre_p, cat_p, precio in cat.PRODUCTOS[plantilla]:
            prod = {
                "_id": g.oid(alta), "codigo": f"PRD-{len(productos) + 1:04d}", "comercio_id": com["_id"],
                "nombre": nombre_p, "categoria": cat_p,
                "precio": round(precio * factor_ciudad * rng.uniform(0.92, 1.12), 2),
                "disponible": rng.random() > 0.05, "actualizado_en": ahora,
            }
            productos.append(prod)
            com["_productos"].append(prod)
    comercios_por_ciudad = {c: [m for m in comercios if m["direccion"]["ciudad"] == c] for c in cat.CIUDADES}

    # Repartidores
    repartidores = []
    for i, p in enumerate(g.generar_personas(N_REPARTIDORES), start=1):
        ciudad = "Caracas" if i % 4 == 0 else ("San Francisco" if i % 7 == 0 else "Maracaibo")
        ingreso = datetime.combine(g.fecha_entre(date(2024, 6, 1), date(2025, 8, 31)) if i > 4
                                   else date(2024, 6, 1), datetime.min.time())
        tipo = rng.choices(["moto", "bicicleta", "carro"], weights=[75, 10, 15])[0]
        repartidores.append({
            "_id": g.oid(ingreso), "codigo": f"REP-{i:03d}", "nombre_completo": f"{p['nombre']} {p['apellido']}",
            "documento_identidad": f"V-{p['cedula']}", "telefono": f"{p['prefijo']}-{p['numero']}",
            "vehiculo": {"tipo": tipo, "placa": None if tipo == "bicicleta" else f"AB{rng.randint(100, 999)}CD"},
            "ciudad": ciudad, "calificacion": round(rng.uniform(3.8, 5.0), 1),
            "estado": "inactivo" if i in (9, 21) else "activo",
            "fecha_ingreso": a_utc(ingreso), "actualizado_en": ahora, "_ingreso": ingreso.date(),
        })
    # Cada ciudad necesita repartidores desde el inicio
    for ciudad, idx in (("Maracaibo", 0), ("Caracas", 3), ("San Francisco", 6)):
        repartidores[idx]["ciudad"] = ciudad
        repartidores[idx]["_ingreso"] = date(2024, 6, 1)
        repartidores[idx]["fecha_ingreso"] = a_utc(datetime(2024, 6, 1))

    # Clientes (cuentas). Los compartidos usan la MISMA cédula que en la app de viajes.
    cuentas = []

    def crear_cuenta(p: dict, con_documento: bool = True, correo: str | None = None) -> dict:
        registro = g.fecha_registro()
        cuenta = {
            "_id": g.oid(registro),
            "codigo": f"CLI-D-{len(cuentas) + 1:05d}",
            "nombre_completo": variante_nombre(rng, p["nombre"], p["apellido"]),
            "documento_identidad": variante_documento(rng, p["cedula"]) if con_documento else None,
            "correo": correo or p["correo"],
            "telefono": variante_telefono(rng, p["prefijo"], p["numero"]),
            "direcciones": [{
                "alias": "Casa",
                "ciudad": rng.choice(cat.VARIANTES_CIUDAD[p["ciudad"]]),
                "sector": variante_texto(rng, p["zona"]),
                "referencia": f"Calle {rng.randint(1, 99)} casa {rng.randint(1, 200)}",
                "principal": True,
            }],
            "fecha_registro": a_utc(registro),
            "activo": True,
            "actualizado_en": ahora,
            "_persona": p, "_registro": registro,
        }
        if rng.random() < 0.3:
            otra = g.zona_aleatoria(p["ciudad"])
            cuenta["direcciones"].append({"alias": "Trabajo", "ciudad": p["ciudad"], "sector": otra,
                                          "referencia": "Oficina", "principal": False})
        cuentas.append(cuenta)
        return cuenta

    for i, p in enumerate(compartidos):
        sin_cedula = i in (10, 11)  # 2 clientes compartidos sin cédula: se integran por su correo
        if sin_cedula or rng.random() < 0.45:  # mismo correo, pero escrito distinto
            correo = rng.choice([p["correo"].upper(), f" {p['correo']} ", p["correo"].capitalize(), p["correo"]])
        else:  # otro correo
            usuario = p["correo"].split("@")[0]
            correo = f"{usuario}{rng.randint(1, 99)}@{rng.choice(cat.DOMINIOS_CORREO)}"
        crear_cuenta(p, con_documento=not sin_cedula, correo=correo)
    for i, p in enumerate(solo_delivery):
        crear_cuenta(p, con_documento=i >= 5,  # 5 clientes sin cédula: se integran por correo
                     correo=p["correo"].upper() if rng.random() < 0.15 else p["correo"])
    # 3 clientes compartidos abrieron una SEGUNDA cuenta en delivery (cuenta duplicada)
    for p in compartidos[:3]:
        usuario = p["correo"].split("@")[0]
        crear_cuenta(p, correo=f"{usuario}.nuevo@{rng.choice(cat.DOMINIOS_CORREO)}")

    # Pedidos, pagos y entregas
    cuentas_ordenadas = sorted(cuentas, key=lambda c: c["_registro"])
    pedidos, pagos, entregas = [], [], []
    for dia in dias(FECHA_INICIO, FECHA_FIN):
        n = g.poisson(3.6 * g.factor_demanda(dia, cat.FACTOR_DIA_DELIVERY, 1.4))
        for _ in range(n):
            momento = g.momento(dia, cat.PESO_HORA_DELIVERY)
            elegibles = [c for c in cuentas_ordenadas if c["_registro"] <= momento]
            if not elegibles:
                continue
            cuenta = rng.choices(elegibles, weights=[c["_persona"]["peso"] for c in elegibles])[0]
            persona = cuenta["_persona"]
            ciudad = persona["ciudad"]
            if rng.random() < 0.85:
                direccion = {k: cuenta["direcciones"][0][k] for k in ("ciudad", "sector", "referencia")}
            else:
                direccion = {"ciudad": ciudad, "sector": g.zona_aleatoria(ciudad), "referencia": "Otra dirección"}
            candidatos = comercios_por_ciudad[ciudad]
            comercio = rng.choices(candidatos, weights=[c["_popularidad"] for c in candidatos])[0]

            n_lineas = min(rng.choices([1, 2, 3, 4], weights=[35, 35, 20, 10])[0], len(comercio["_productos"]))
            factor_precio = 1 / 1.08 if dia.year == 2025 else 1.0  # los precios subieron 8 % en 2026
            detalles = []
            for prod in rng.sample(comercio["_productos"], n_lineas):
                cantidad = rng.choices([1, 2, 3, 4], weights=[60, 25, 10, 5])[0]
                precio = round(prod["precio"] * factor_precio, 2)
                detalles.append({"producto_id": prod["_id"], "nombre_producto": prod["nombre"],
                                 "cantidad": cantidad, "precio_unitario": precio,
                                 "subtotal": round(precio * cantidad, 2),
                                 "notas": rng.choice([None, None, None, "Bien empacado", "Si no hay, sustituir por similar",
                                                            "Revisar antes de enviar"])})
            subtotal = round(sum(d["subtotal"] for d in detalles), 2)
            distancia = round(rng.uniform(0.8, 8.5), 2)
            costo_envio = round(1.0 + 0.30 * distancia, 2)
            cupon = rng.choice(list(cat.CUPONES)) if rng.random() < 0.12 else None
            descuento = round(subtotal * cat.CUPONES[cupon], 2) if cupon else 0.0
            propina = round(rng.uniform(0.5, 2.5), 2) if rng.random() < 0.3 else 0.0
            total = round(subtotal + costo_envio - descuento + propina, 2)

            resultado = rng.choices(["entregado", "cancelado", "rechazado_comercio", "fallida"],
                                    weights=[89, 6, 3, 2])[0]
            estado = "cancelado" if resultado == "fallida" else resultado
            pedido_id = g.oid(momento)
            pedidos.append({
                "_id": pedido_id, "codigo": f"PED-{len(pedidos) + 1:06d}", "cliente_id": cuenta["_id"],
                "comercio_id": comercio["_id"], "fecha_pedido": a_utc(momento), "estado": estado,
                "direccion_entrega": direccion, "detalles": detalles, "subtotal": subtotal,
                "costo_envio": costo_envio, "descuento": descuento, "propina": propina, "total": total,
                "cupon": cupon, "actualizado_en": ahora,
            })

            # Pago
            metodo = rng.choices(["cash", "credit_card", "debit_card", "mobile_payment", "wallet"],
                                 weights=[20, 15, 20, 35, 10])[0]
            ref = None if metodo == "cash" else f"TX{rng.randint(10**9, 10**10 - 1)}"
            if metodo in ("credit_card", "debit_card") and rng.random() < 0.03:
                pagos.append({"pedido_id": pedido_id, "metodo": metodo, "monto": total, "moneda": "USD",
                              "estado": "declined", "referencia": ref, "fecha": a_utc(momento),
                              "actualizado_en": ahora})
                metodo, ref = "mobile_payment", f"TX{rng.randint(10**9, 10**10 - 1)}"

            # Entrega
            asignacion = momento + timedelta(minutes=rng.uniform(2, 8))
            recogida = asignacion + timedelta(minutes=rng.uniform(8, 25))
            llegada = recogida + timedelta(minutes=distancia * rng.uniform(2.5, 4.0) + rng.uniform(2, 6))
            repartidores_ciudad = [r for r in repartidores if r["ciudad"] == ciudad and r["_ingreso"] <= dia] \
                or [r for r in repartidores if r["_ingreso"] <= dia]
            repartidor = rng.choice(repartidores_ciudad)
            entrega = {"pedido_id": pedido_id, "repartidor_id": repartidor["_id"],
                       "fecha_asignacion": a_utc(asignacion), "fecha_recogida": None, "fecha_entrega": None,
                       "distancia_km": distancia, "tiempo_estimado_min": int(round((llegada - momento).seconds / 60)),
                       "calificacion_repartidor": None, "actualizado_en": ahora}

            if resultado == "entregado":
                momento_pago = llegada if metodo == "cash" else momento
                pagos.append({"pedido_id": pedido_id, "metodo": metodo, "monto": total, "moneda": "USD",
                              "estado": "approved", "referencia": ref, "fecha": a_utc(momento_pago),
                              "actualizado_en": ahora})
                entrega.update(estado="entregada", fecha_recogida=a_utc(recogida), fecha_entrega=a_utc(llegada),
                               calificacion_repartidor=rng.choices([5, 4, 3, 2, 1], weights=[60, 25, 9, 4, 2])[0]
                               if rng.random() < 0.55 else None)
                entregas.append(entrega)
            else:
                if metodo != "cash":  # se cobró al pedir y luego se reembolsó
                    pagos.append({"pedido_id": pedido_id, "metodo": metodo, "monto": total, "moneda": "USD",
                                  "estado": "refunded", "referencia": ref, "fecha": a_utc(momento),
                                  "actualizado_en": ahora})
                if resultado == "fallida":
                    entrega.update(estado="fallida", fecha_recogida=a_utc(recogida))
                    entregas.append(entrega)
                elif resultado == "cancelado" and rng.random() < 0.5:
                    entrega.update(estado="cancelada", distancia_km=None)
                    entregas.append(entrega)

    # Anomalías controladas para demostrar la validación del ETL
    pedidos[150]["total"] = -abs(pedidos[150]["total"])            # total negativo -> RECHAZO
    pedidos[900]["cliente_id"] = g.oid(datetime(2025, 6, 1))       # cliente inexistente -> ADVERTENCIA
    pedidos[1800]["detalles"][0]["producto_id"] = g.oid(datetime(2025, 6, 1))  # producto inexistente

    def limpiar(docs):
        return [{k: v for k, v in d.items() if not k.startswith("_") or k == "_id"} for d in docs]

    db.comercios.insert_many(limpiar(comercios))
    db.productos.insert_many(limpiar(productos))
    db.repartidores.insert_many(limpiar(repartidores))
    db.clientes.insert_many(limpiar(cuentas))
    for i in range(0, len(pedidos), 1000):
        db.pedidos.insert_many(pedidos[i:i + 1000])
    db.pagos.insert_many(pagos)
    db.entregas.insert_many(entregas)
    return {"comercios": len(comercios), "productos": len(productos), "repartidores": len(repartidores),
            "clientes": len(cuentas), "pedidos": len(pedidos), "pagos": len(pagos), "entregas": len(entregas)}


# ---------------------------------------------------------------------------
def main() -> int:
    parser = argparse.ArgumentParser(description="Genera datos de prueba para las bases operativas de MoviGo")
    parser.add_argument("--reset", action="store_true", help="vacía las bases operativas antes de cargar")
    parser.add_argument("--semilla", type=int, default=2025, help="semilla aleatoria (por defecto 2025)")
    args = parser.parse_args()

    conn = conectar_viajes()
    cliente_mongo, db = conectar_delivery()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM viajes")
            hay_viajes = cur.fetchone()[0] > 0
        hay_pedidos = db.pedidos.estimated_document_count() > 0
        if (hay_viajes or hay_pedidos) and not args.reset:
            print("Las bases operativas ya tienen datos. Use --reset para regenerarlos.", file=sys.stderr)
            return 1
        if args.reset:
            print("Vaciando bases operativas...")
            with conn.cursor() as cur:
                cur.execute("TRUNCATE pagos, viajes, vehiculos, tarifas, conductores, clientes, ubicaciones "
                            "RESTART IDENTITY CASCADE")
            conn.commit()
            for nombre in ("clientes", "comercios", "productos", "repartidores", "pedidos", "pagos", "entregas"):
                db[nombre].delete_many({})

        g = Generador(args.semilla)
        personas = g.generar_personas(N_CLIENTES_VIAJES + N_CLIENTES_SOLO_DELIVERY)
        personas_viajes = personas[:N_CLIENTES_VIAJES]
        compartidos = g.rng.sample(personas_viajes, N_CLIENTES_COMPARTIDOS)
        solo_delivery = personas[N_CLIENTES_VIAJES:]

        print("Generando base de VIAJES (PostgreSQL)...")
        resumen_v = sembrar_viajes(g, conn, personas_viajes)
        for k, v in resumen_v.items():
            print(f"  {k:<14} {v:>7,}")
        print("Generando base de DELIVERY (MongoDB)...")
        resumen_d = sembrar_delivery(g, db, compartidos, solo_delivery)
        for k, v in resumen_d.items():
            print(f"  {k:<14} {v:>7,}")
        print(f"\nClientes que usan ambas aplicaciones: {N_CLIENTES_COMPARTIDOS}")
        if args.reset:
            print("\nNOTA: si el Data Warehouse ya tenía datos de una carga anterior, reinícielo con\n"
                  "      python scripts/init_databases.py --reset --solo dwh   y luego ejecute el ETL.")
        print("\nDatos de prueba generados correctamente.")
        return 0
    finally:
        conn.close()
        cliente_mongo.close()


if __name__ == "__main__":
    sys.exit(main())
