# 2. Bases de datos operativas (OLTP)

Las dos bases simulan sistemas transaccionales reales, cada uno con su propio equipo de desarrollo. Por eso usan
**convenciones distintas**, y el ETL debe homologarlas (sección 2.3).

## 2.1 App de viajes: PostgreSQL (`viajes_db`)

Archivo: [`databases/sql_travel/schema.sql`](../databases/sql_travel/schema.sql)

Modelo relacional normalizado (3FN):

```mermaid
erDiagram
    UBICACIONES ||--o{ CLIENTES : "reside en"
    UBICACIONES ||--o{ VIAJES : "origen"
    UBICACIONES ||--o{ VIAJES : "destino"
    CLIENTES ||--o{ VIAJES : solicita
    CONDUCTORES ||--o{ VEHICULOS : posee
    CONDUCTORES |o--o{ VIAJES : realiza
    VEHICULOS |o--o{ VIAJES : "se usa en"
    TARIFAS ||--o{ VIAJES : "se cobra con"
    VIAJES ||--o{ PAGOS : "se paga con"

    UBICACIONES {
        serial ubicacion_id PK
        varchar ciudad
        varchar zona "UNIQUE(ciudad,zona)"
        varchar estado
        numeric latitud
        numeric longitud
    }
    CLIENTES {
        serial cliente_id PK
        varchar cedula UK
        varchar nombre
        varchar apellido
        varchar email UK
        varchar telefono
        date fecha_nacimiento
        int ubicacion_id FK
        timestamp fecha_registro
    }
    CONDUCTORES {
        serial conductor_id PK
        varchar cedula UK
        varchar licencia UK
        date fecha_ingreso
        numeric calificacion_promedio
        varchar estado "activo|inactivo|suspendido"
    }
    VEHICULOS {
        serial vehiculo_id PK
        int conductor_id FK
        varchar placa UK
        varchar marca
        varchar modelo
        smallint anio
        varchar tipo_vehiculo "moto|sedan|suv|van"
    }
    TARIFAS {
        serial tarifa_id PK
        varchar categoria "Moto|Economico|Confort|XL"
        numeric tarifa_base
        numeric precio_km
        numeric precio_minuto
        numeric tarifa_minima
        numeric comision_pct
        date vigente_desde
        date vigente_hasta
    }
    VIAJES {
        serial viaje_id PK
        int cliente_id FK
        int conductor_id FK "NULL si se canceló antes de asignar"
        int vehiculo_id FK
        int tarifa_id FK
        int origen_ubicacion_id FK
        int destino_ubicacion_id FK
        timestamp fecha_solicitud
        timestamp fecha_inicio
        timestamp fecha_fin
        numeric distancia_km
        numeric duracion_min
        numeric monto_tarifa
        numeric propina
        numeric monto_total
        varchar estado
        smallint calificacion_cliente
    }
    PAGOS {
        serial pago_id PK
        int viaje_id FK
        varchar metodo_pago
        numeric monto
        varchar estado "aprobado|rechazado|reembolsado|pendiente"
        timestamp fecha_pago
    }
```

**Decisiones de diseño:**
- **Tarifas versionadas**: cada categoría tiene una versión 2025 y otra 2026 (aumento del 10 %). Cada viaje
  referencia la versión vigente en su fecha, lo que permite analizar el efecto del cambio de precios.
- **Varios pagos por viaje**: una tarjeta rechazada y luego un pago móvil aprobado. El monto cobrado es la suma de
  los pagos `aprobado`.
- **`conductor_id` admite NULL**: un viaje cancelado antes de asignar conductor no tiene conductor.
- **Restricciones de integridad**: `CHECK` sobre estados, montos ≥ 0, calificaciones entre 1 y 5, y
  `fecha_fin ≥ fecha_inicio`.
- **Auditoría**: cada tabla tiene `actualizado_en`, que un trigger mantiene en cada `UPDATE`. El ETL la usa para
  extraer solo lo nuevo o modificado.
- Las fechas se guardan en **hora local** (America/Caracas).

## 2.2 App de delivery: MongoDB (`delivery_db`)

Archivo: [`databases/mongodb_delivery/schema.json`](../databases/mongodb_delivery/schema.json) (validadores
`$jsonSchema` e índices, aplicados por `scripts/init_databases.py`).

```mermaid
flowchart LR
    C["clientes<br/>{direcciones: [ ... ] embebidas}"]
    CO["comercios<br/>{direccion: { } embebida}"]
    P["productos"]
    R["repartidores<br/>{vehiculo: { } embebido}"]
    PE["pedidos<br/>{detalles: [ ... ] embebidos,<br/>direccion_entrega: { }}"]
    PA["pagos"]
    EN["entregas"]
    PE -- cliente_id --> C
    PE -- comercio_id --> CO
    P -- comercio_id --> CO
    PE -. "detalles[].producto_id" .-> P
    PA -- pedido_id --> PE
    EN -- pedido_id --> PE
    EN -- repartidor_id --> R
```

**Embeber o referenciar.** Se siguió el criterio habitual de MongoDB:

| Dato | Decisión | Motivo |
|---|---|---|
| Detalles del pedido | **Embebidos** en `pedidos.detalles[]` | Se crean y se leen siempre junto con el pedido y no cambian después. |
| Direcciones del cliente | **Embebidas** en `clientes.direcciones[]` | Pertenecen al cliente y son pocas. |
| Dirección de entrega | **Copiada** en el pedido | Guarda la dirección usada en ese momento, aunque el cliente la cambie después. |
| Pagos | **Colección separada** | Un pedido puede tener varios intentos (rechazado y luego aprobado, o reembolsado). Los gestiona otro equipo (pasarela de pago). |
| Entregas | **Colección separada** | Tienen su propio ciclo de vida (asignada, en ruta, entregada) y las actualiza la app del repartidor. |
| Productos y comercios | **Colecciones separadas** | Catálogos que se comparten entre muchos pedidos. |

Ejemplo real de un pedido (documento `PED-000123` de la base generada, en notación Extended JSON):

```json
{
  "_id": {"$oid": "67aa55a6d06d87b8e5845f67"},
  "codigo": "PED-000123",
  "cliente_id": {"$oid": "66a435ec6d174dd3e7e9b018"},
  "comercio_id": {"$oid": "672c3b4091d594d0f8f7fc0b"},
  "fecha_pedido": {"$date": "2025-02-10T19:38:14Z"},
  "estado": "entregado",
  "direccion_entrega": {"ciudad": "Mcbo", "sector": "Indio Mara", "referencia": "Calle 39 casa 85"},
  "detalles": [
    {"producto_id": {"$oid": "672c3b40f2380cbeb6c2d4ad"}, "nombre_producto": "Vino tinto",
     "cantidad": 2, "precio_unitario": 12.22, "subtotal": 24.44, "notas": null},
    {"producto_id": {"$oid": "672c3b404381e3dbff7cf834"}, "nombre_producto": "Hielo 5 kg",
     "cantidad": 1, "precio_unitario": 2.39, "subtotal": 2.39, "notas": "Si no hay, sustituir por similar"},
    {"producto_id": {"$oid": "672c3b40da2c2b4339c7dff7"}, "nombre_producto": "Whisky 0.75 L",
     "cantidad": 1, "precio_unitario": 27.52, "subtotal": 27.52, "notas": "Revisar antes de enviar"},
    {"producto_id": {"$oid": "672c3b404b43e155a91ec123"}, "nombre_producto": "Refresco 2 L",
     "cantidad": 1, "precio_unitario": 2.88, "subtotal": 2.88, "notas": "Bien empacado"}
  ],
  "subtotal": 57.23, "costo_envio": 3.2, "descuento": 0.0, "propina": 0.0, "total": 60.43,
  "cupon": null
}
```

La `fecha_pedido` está en UTC (19:38 Z); en el DWH ese pedido queda a las **15:38 hora local**
(`fecha_key = 20250210`, `hora_key = 15`). La ciudad `"Mcbo"` se homologa a `Maracaibo`.

Ejemplo real de un cliente con datos "sucios", tal como los escribió el usuario (`CLI-D-00024`):

```json
{
  "codigo": "CLI-D-00024",
  "nombre_completo": "jorge molero",
  "documento_identidad": "14.199.616",
  "correo": "jorge.molero@hotmail.com",
  "telefono": "04126963008",
  "direcciones": [{"alias": "Casa", "ciudad": "maracaibo ", "sector": "La Lago",
                   "referencia": "Calle 38 casa 46", "principal": true}],
  "fecha_registro": {"$date": "2026-05-29T16:17:00Z"},
  "activo": true
}
```

En el DWH este cliente queda como `Jorge Molero`, cédula `V-14199616`, teléfono `+584126963008`,
residente en `Maracaibo / La Lago`. También tiene cuenta en la app de viajes con la misma cédula, así que ambas
cuentas se integran en un solo cliente con `tipo_cliente = 'Ambos servicios'`.

## 2.3 Diferencias entre las dos fuentes (lo que el ETL debe homologar)

| Aspecto | App de viajes (SQL) | App de delivery (MongoDB) | Valor homologado en el DWH |
|---|---|---|---|
| Identificador | `SERIAL` entero | `ObjectId` | Texto en `*_id_origen` |
| Cédula | `V-12345678` | `v-12.345.678`, `12345678`, `V 12345678`, o sin cédula | `V-12345678` |
| Nombre | `nombre` + `apellido` | `nombre_completo` en minúsculas, mayúsculas o con espacios extra | Nombre propio: `María González` |
| Teléfono | `0414-1234567`, `04141234567` | `+58 414 1234567`, `(0414) 123 45 67`, `584141234567` | E.164: `+584141234567` |
| Correo | minúsculas (algunos capitalizados) | mayúsculas o con espacios | minúsculas, sin espacios, validado |
| Ciudad | catálogo `ubicaciones` | texto libre: `Mcbo`, `MARACAIBO `, `Ccs` | `Maracaibo`, `Caracas`... |
| Zona / sector | catálogo oficial con acentos | `tierra negra`, `CIRCUNVALACION 2` | Zona oficial del catálogo maestro |
| Fechas | `TIMESTAMP` en hora local | `Date` en **UTC** | Hora local (UTC-4) → `fecha_key`, `hora_key` |
| Método de pago | `EFECTIVO`, `PAGO_MOVIL`... | `cash`, `mobile_payment`... | `dim_metodo_pago` (5 métodos) |
| Estado del pago | `aprobado`, `rechazado`... | `approved`, `declined`... | `APROBADO`, `RECHAZADO`... |
| Estado del servicio | `completado`, `cancelado_cliente`... | `entregado`, `rechazado_comercio`... | `COMPLETADO`, `CANCELADO`, `EN_PROCESO` |
| Detalle | (no aplica) | arreglo embebido | Filas de `fact_detalle_pedido` |
| Montos | `NUMERIC(10,2)` | `double` | `NUMERIC(12,2)` redondeado |

## 2.4 Datos de prueba

Archivo: [`scripts/seed_data.py`](../scripts/seed_data.py) (catálogos en [`scripts/catalogos.py`](../scripts/catalogos.py)).

Se usa una **semilla fija**, así que siempre genera los mismos datos y los resultados son reproducibles:

| App de viajes | Cantidad | App de delivery | Cantidad |
|---|---:|---|---:|
| ubicaciones | 23 | comercios | 30 |
| clientes | 160 | productos | 206 |
| conductores | 40 | repartidores | 32 |
| vehículos | 40 | clientes (cuentas) | 148 |
| tarifas | 8 | pedidos | 4.797 |
| viajes | 5.472 | pagos | 4.716 |
| pagos | 4.777 | entregas | 4.493 |

Características que permiten análisis interesantes:
- **Período** 2025-01-01 a 2026-11-30, con **crecimiento** (delivery crece más rápido que viajes) y
  **estacionalidad** (diciembre alto, enero bajo, vacaciones de julio y agosto).
- **Patrones semanales y horarios**: los viajes tienen picos a las 7–8 h y 17–19 h y más demanda los viernes y
  sábados. El delivery tiene picos al mediodía (12–13 h) y en la noche (19–20 h), con fines de semana fuertes.
- **Clientes con intensidad de uso desigual** (distribución de Pareto): pocos clientes muy frecuentes.
- **65 clientes usan ambas apps** (misma cédula). De ellos, **3 tienen una cuenta duplicada** en delivery y **2 no
  registraron cédula** en delivery (se integran por correo).
- **Estados variados**: ~86 % de viajes completados, cancelaciones por cliente o conductor, pedidos rechazados por
  el comercio, entregas fallidas, reembolsos y tarjetas rechazadas.
- **3 anomalías controladas** para demostrar la validación del ETL: un pedido con total negativo, uno con un
  cliente inexistente y una línea con un producto inexistente.

Para simular la operación diaria (registros nuevos y actualizaciones) se usa
[`scripts/generate_new_activity.py`](../scripts/generate_new_activity.py).
