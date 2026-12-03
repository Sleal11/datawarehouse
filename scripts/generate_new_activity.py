"""Simula la operación diaria de ambas aplicaciones para demostrar la carga
INCREMENTAL del ETL (nuevos registros + actualizaciones de registros existentes).

    python scripts/generate_new_activity.py                 # 15 viajes y 12 pedidos nuevos
    python scripts/generate_new_activity.py --viajes 30 --pedidos 20

En cada ejecución:
  App de viajes (PostgreSQL)
    - Completa los viajes que estaban "en_curso" o "solicitado" (UPDATE + pago).
    - Registra viajes nuevos con fecha de hoy (algunos quedan en curso).
    - Cambia el teléfono de un cliente (cambio en una dimensión).
  App de delivery (MongoDB)
    - Entrega los pedidos que estaban "en_camino" (UPDATE de pedido, entrega y pago).
    - Registra pedidos nuevos (algunos quedan en camino).
    - Un cliente que solo usaba viajes se registra en delivery (misma cédula).
    - Un cliente nuevo (solo delivery) se registra y hace un pedido.
    - Cambia el precio de un producto.
Después ejecute:  python -m etl.main
"""
from __future__ import annotations

import argparse
import random
import sys
from datetime import datetime, timedelta, timezone

import _bootstrap  # noqa: F401
import catalogos as cat
from seed_data import (a_utc, sin_acentos, variante_documento, variante_nombre, variante_telefono,
                       variante_texto)

from etl.db import conectar_delivery, conectar_viajes
from etl.transformation.limpieza import normalizar_cedula, normalizar_email

rng = random.Random()
TIPO_CATEGORIA = {"moto": "Moto", "sedan": "Economico", "suv": "XL", "van": "XL"}


def hora_local_actual() -> datetime:
    """Hora actual de Venezuela (UTC-4) sin zona horaria, como la guarda la app de viajes."""
    return datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=4)


# ---------------------------------------------------------------------------
# APP DE VIAJES
# ---------------------------------------------------------------------------
def calcular_viaje(tarifa: dict, distancia: float, duracion: float) -> float:
    return round(max(float(tarifa["tarifa_minima"]), float(tarifa["tarifa_base"])
                     + float(tarifa["precio_km"]) * distancia + float(tarifa["precio_minuto"]) * duracion), 2)


def actividad_viajes(conn, n_viajes: int) -> dict:
    cur = conn.cursor()
    ahora = hora_local_actual()
    resumen = {"viajes_completados": 0, "viajes_nuevos": 0, "clientes_actualizados": 0}

    cur.execute("SELECT categoria, tarifa_id, tarifa_base, precio_km, precio_minuto, tarifa_minima "
                "FROM tarifas WHERE vigente_hasta IS NULL")
    tarifas = {f[0]: dict(zip(("categoria", "tarifa_id", "tarifa_base", "precio_km", "precio_minuto",
                                "tarifa_minima"), f)) for f in cur.fetchall()}

    # 1. Completar viajes pendientes de ejecuciones anteriores (UPDATE)
    cur.execute("SELECT v.viaje_id, v.fecha_inicio, v.fecha_solicitud, t.categoria FROM viajes v "
                "JOIN tarifas t ON t.tarifa_id = v.tarifa_id WHERE v.estado IN ('en_curso', 'solicitado')")
    for viaje_id, fecha_inicio, fecha_solicitud, categoria in cur.fetchall():
        inicio = fecha_inicio or fecha_solicitud + timedelta(minutes=5)
        distancia = round(rng.uniform(2, 14), 2)
        duracion = round(distancia / rng.uniform(18, 30) * 60, 1)
        fin = min(inicio + timedelta(minutes=duracion), ahora)
        monto = calcular_viaje(tarifas[categoria], distancia, duracion)
        cur.execute("""UPDATE viajes SET estado = 'completado', fecha_inicio = %s, fecha_fin = %s,
                       distancia_km = %s, duracion_min = %s, monto_tarifa = %s, monto_total = %s,
                       calificacion_cliente = %s WHERE viaje_id = %s""",
                    (inicio, max(fin, inicio), distancia, duracion, monto, monto, rng.choice([4, 5, 5]), viaje_id))
        cur.execute("INSERT INTO pagos (viaje_id, metodo_pago, monto, estado, referencia, fecha_pago) "
                    "VALUES (%s, 'PAGO_MOVIL', %s, 'aprobado', %s, %s)",
                    (viaje_id, monto, f"REF{rng.randint(10**9, 10**10 - 1)}", ahora))
        resumen["viajes_completados"] += 1

    # 2. Viajes nuevos (INSERT)
    cur.execute("SELECT cliente_id, ubicacion_id FROM clientes WHERE activo")
    clientes = cur.fetchall()
    cur.execute("SELECT ubicacion_id, ciudad FROM ubicaciones")
    zonas = cur.fetchall()
    cur.execute("SELECT c.conductor_id, v.vehiculo_id, v.tipo_vehiculo FROM conductores c "
                "JOIN vehiculos v ON v.conductor_id = c.conductor_id WHERE c.estado = 'activo' AND v.activo")
    conductores = cur.fetchall()
    for i in range(n_viajes):
        cliente_id, ubic_cliente = rng.choice(clientes)
        ciudad = next(c for u, c in zonas if u == ubic_cliente)
        en_ciudad = [u for u, c in zonas if c == ciudad]
        origen, destino = rng.sample(en_ciudad, 2)
        conductor_id, vehiculo_id, tipo = rng.choice(conductores)
        tarifa = tarifas[TIPO_CATEGORIA[tipo]]
        solicitud = ahora - timedelta(minutes=rng.randint(60, 240))
        estado = "en_curso" if i < 2 else ("cancelado_cliente" if i == 2 else "completado")
        valores = dict(cliente_id=cliente_id, conductor_id=conductor_id, vehiculo_id=vehiculo_id,
                       tarifa_id=tarifa["tarifa_id"], origen=origen, destino=destino, solicitud=solicitud,
                       inicio=None, fin=None, distancia=None, duracion=None, monto=0, estado=estado, calif=None)
        if estado == "en_curso":
            valores["inicio"] = solicitud + timedelta(minutes=6)
        elif estado == "completado":
            distancia = round(rng.uniform(2, 14), 2)
            duracion = round(distancia / rng.uniform(18, 30) * 60, 1)
            valores.update(inicio=solicitud + timedelta(minutes=5), distancia=distancia, duracion=duracion,
                           monto=calcular_viaje(tarifa, distancia, duracion), calif=rng.choice([None, 4, 5, 5]))
            valores["fin"] = valores["inicio"] + timedelta(minutes=duracion)
        cur.execute("""INSERT INTO viajes (cliente_id, conductor_id, vehiculo_id, tarifa_id, origen_ubicacion_id,
                       destino_ubicacion_id, fecha_solicitud, fecha_inicio, fecha_fin, distancia_km, duracion_min,
                       monto_tarifa, monto_total, estado, calificacion_cliente)
                       VALUES (%(cliente_id)s, %(conductor_id)s, %(vehiculo_id)s, %(tarifa_id)s, %(origen)s,
                       %(destino)s, %(solicitud)s, %(inicio)s, %(fin)s, %(distancia)s, %(duracion)s, %(monto)s,
                       %(monto)s, %(estado)s, %(calif)s) RETURNING viaje_id""", valores)
        viaje_id = cur.fetchone()[0]
        if estado == "completado":
            metodo = rng.choice(["EFECTIVO", "PAGO_MOVIL", "TARJETA_DEBITO", "TARJETA_CREDITO"])
            cur.execute("INSERT INTO pagos (viaje_id, metodo_pago, monto, estado, referencia, fecha_pago) "
                        "VALUES (%s, %s, %s, 'aprobado', %s, %s)",
                        (viaje_id, metodo, valores["monto"],
                         None if metodo == "EFECTIVO" else f"REF{rng.randint(10**9, 10**10 - 1)}",
                         valores["fin"] + timedelta(minutes=1)))
        resumen["viajes_nuevos"] += 1

    # 3. Un cliente cambia su teléfono (UPDATE en dimensión)
    cliente_id = rng.choice(clientes)[0]
    cur.execute("UPDATE clientes SET telefono = %s WHERE cliente_id = %s",
                (f"{rng.choice(cat.PREFIJOS_TELEFONO)}-{rng.randint(0, 9_999_999):07d}", cliente_id))
    resumen["clientes_actualizados"] = cur.rowcount
    conn.commit()
    cur.close()
    return resumen


# ---------------------------------------------------------------------------
# APP DE DELIVERY
# ---------------------------------------------------------------------------
def nuevo_pedido(db, cuenta: dict, momento_local: datetime, estado: str, codigo: str) -> None:
    direccion = cuenta["direcciones"][0]
    ciudad_txt = sin_acentos(direccion["ciudad"]).strip().lower()
    ciudad = next((c for c, alias in cat.VARIANTES_CIUDAD.items()
                   if ciudad_txt in {sin_acentos(a).strip().lower() for a in alias}), "Maracaibo")
    comercio = rng.choice(list(db.comercios.find({"direccion.ciudad": ciudad})))
    productos = list(db.productos.find({"comercio_id": comercio["_id"]}))
    detalles = []
    for prod in rng.sample(productos, min(len(productos), rng.randint(1, 3))):
        cantidad = rng.randint(1, 2)
        detalles.append({"producto_id": prod["_id"], "nombre_producto": prod["nombre"], "cantidad": cantidad,
                         "precio_unitario": prod["precio"], "subtotal": round(prod["precio"] * cantidad, 2),
                         "notas": None})
    subtotal = round(sum(d["subtotal"] for d in detalles), 2)
    distancia = round(rng.uniform(1, 7), 2)
    envio = round(1.0 + 0.30 * distancia, 2)
    total = round(subtotal + envio, 2)
    ahora = datetime.now(timezone.utc)
    pedido_id = db.pedidos.insert_one({
        "codigo": codigo, "cliente_id": cuenta["_id"], "comercio_id": comercio["_id"],
        "fecha_pedido": a_utc(momento_local), "estado": estado,
        "direccion_entrega": {"ciudad": direccion["ciudad"], "sector": direccion["sector"],
                              "referencia": direccion.get("referencia", "")},
        "detalles": detalles, "subtotal": subtotal, "costo_envio": envio, "descuento": 0.0, "propina": 0.0,
        "total": total, "cupon": None, "actualizado_en": ahora}).inserted_id
    repartidor = rng.choice(list(db.repartidores.find({"estado": "activo"})))
    metodo = rng.choice(["mobile_payment", "debit_card", "credit_card", "wallet"])
    db.pagos.insert_one({"pedido_id": pedido_id, "metodo": metodo, "monto": total, "moneda": "USD",
                         "estado": "approved", "referencia": f"TX{rng.randint(10**9, 10**10 - 1)}",
                         "fecha": a_utc(momento_local), "actualizado_en": ahora})
    entrega = {"pedido_id": pedido_id, "repartidor_id": repartidor["_id"], "estado": "en_ruta",
               "fecha_asignacion": a_utc(momento_local + timedelta(minutes=4)),
               "fecha_recogida": a_utc(momento_local + timedelta(minutes=20)), "fecha_entrega": None,
               "distancia_km": distancia, "tiempo_estimado_min": 35, "calificacion_repartidor": None,
               "actualizado_en": ahora}
    if estado == "entregado":
        entrega.update(estado="entregada", fecha_entrega=a_utc(momento_local + timedelta(minutes=38)),
                       calificacion_repartidor=rng.choice([None, 4, 5]))
    db.entregas.insert_one(entrega)


def crear_cuenta(db, nombre: str, apellido: str, cedula: int | None, correo: str, ciudad: str, zona: str) -> dict:
    total = db.clientes.count_documents({})
    numero = f"{rng.randint(0, 9_999_999):07d}"
    cuenta = {
        "codigo": f"CLI-D-{total + 1:05d}",
        "nombre_completo": variante_nombre(rng, nombre, apellido),
        "documento_identidad": variante_documento(rng, cedula) if cedula else None,
        "correo": correo,
        "telefono": variante_telefono(rng, rng.choice(cat.PREFIJOS_TELEFONO), numero),
        "direcciones": [{"alias": "Casa", "ciudad": rng.choice(cat.VARIANTES_CIUDAD[ciudad]),
                         "sector": variante_texto(rng, zona), "referencia": "Nueva dirección", "principal": True}],
        "fecha_registro": datetime.now(timezone.utc), "activo": True,
        "actualizado_en": datetime.now(timezone.utc),
    }
    cuenta["_id"] = db.clientes.insert_one(cuenta).inserted_id
    return cuenta


def actividad_delivery(db, conn_viajes, n_pedidos: int) -> dict:
    ahora_local = hora_local_actual()
    ahora = datetime.now(timezone.utc)
    resumen = {"pedidos_entregados": 0, "pedidos_nuevos": 0, "clientes_nuevos": 0, "productos_actualizados": 0}

    # 1. Entregar pedidos que estaban en camino (UPDATE en 3 colecciones)
    for pedido in db.pedidos.find({"estado": {"$in": ["pendiente", "preparando", "en_camino"]}}):
        db.pedidos.update_one({"_id": pedido["_id"]}, {"$set": {"estado": "entregado", "actualizado_en": ahora}})
        db.entregas.update_one({"pedido_id": pedido["_id"]},
                               {"$set": {"estado": "entregada", "fecha_entrega": ahora,
                                         "calificacion_repartidor": 5, "actualizado_en": ahora}})
        resumen["pedidos_entregados"] += 1

    # 2. Un cliente que solo usaba VIAJES se registra en DELIVERY con la misma cédula
    cuentas_delivery = list(db.clientes.find({}, {"documento_identidad": 1, "correo": 1}))
    cedulas_delivery = {normalizar_cedula(c.get("documento_identidad")) for c in cuentas_delivery}
    correos_delivery = {normalizar_email(c.get("correo")) for c in cuentas_delivery}
    with conn_viajes.cursor() as cur:
        cur.execute("SELECT c.nombre, c.apellido, c.cedula, c.email, u.ciudad, u.zona FROM clientes c "
                    "JOIN ubicaciones u ON u.ubicacion_id = c.ubicacion_id ORDER BY c.cliente_id")
        solo_viajes = [f for f in cur.fetchall() if normalizar_cedula(f[2]) not in cedulas_delivery
                       and normalizar_email(f[3]) not in correos_delivery]
    nuevas_cuentas = []
    if solo_viajes:
        nombre, apellido, cedula, email, ciudad, zona = rng.choice(solo_viajes)
        nuevas_cuentas.append(crear_cuenta(db, nombre, apellido, int(cedula.split("-")[1]), email.upper(),
                                           ciudad, zona))
    # 3. Un cliente completamente nuevo (solo delivery)
    nombre, apellido = rng.choice(cat.NOMBRES_F + cat.NOMBRES_M), rng.choice(cat.APELLIDOS)
    ciudad = rng.choice(list(cat.CIUDADES))
    zona = rng.choice(cat.CIUDADES[ciudad]["zonas"])[0]
    nuevas_cuentas.append(crear_cuenta(db, nombre, apellido, rng.randint(25_000_000, 33_000_000),
                                       f"{sin_acentos(nombre).lower()}.{sin_acentos(apellido).lower()}"
                                       f"{rng.randint(100, 999)}@gmail.com", ciudad, zona))
    resumen["clientes_nuevos"] = len(nuevas_cuentas)

    # 4. Pedidos nuevos (los dos primeros quedan "en_camino")
    cuentas = list(db.clientes.aggregate([{"$sample": {"size": n_pedidos}}]))
    consecutivo = db.pedidos.count_documents({})
    for i, cuenta in enumerate(nuevas_cuentas + cuentas[: max(0, n_pedidos - len(nuevas_cuentas))]):
        consecutivo += 1
        estado = "en_camino" if i < 2 else "entregado"
        momento = ahora_local - timedelta(minutes=rng.randint(45, 300))
        nuevo_pedido(db, cuenta, momento, estado, f"PED-{consecutivo:06d}")
        resumen["pedidos_nuevos"] += 1

    # 5. Cambio de precio de un producto (UPDATE en dimensión)
    producto = rng.choice(list(db.productos.find()))
    db.productos.update_one({"_id": producto["_id"]},
                            {"$set": {"precio": round(producto["precio"] * 1.05, 2), "actualizado_en": ahora}})
    resumen["productos_actualizados"] = 1
    return resumen


def main() -> int:
    parser = argparse.ArgumentParser(description="Simula actividad nueva en las apps de viajes y delivery")
    parser.add_argument("--viajes", type=int, default=15)
    parser.add_argument("--pedidos", type=int, default=12)
    args = parser.parse_args()

    conn = conectar_viajes()
    cliente_mongo, db = conectar_delivery()
    try:
        print("Actividad en la app de VIAJES:")
        for k, v in actividad_viajes(conn, max(args.viajes, 3)).items():
            print(f"  {k:<24} {v}")
        print("Actividad en la app de DELIVERY:")
        for k, v in actividad_delivery(db, conn, max(args.pedidos, 3)).items():
            print(f"  {k:<24} {v}")
        print("\nAhora ejecute el ETL incremental:  python -m etl.main")
        return 0
    finally:
        conn.close()
        cliente_mongo.close()


if __name__ == "__main__":
    sys.exit(main())
