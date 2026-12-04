# 4. Proceso ETL

Código: carpeta [`etl/`](../etl). Se ejecuta con un solo comando y no necesita que el usuario ingrese datos:

```bash
python -m etl.main            # incremental (lo nuevo o modificado desde la última carga)
python -m etl.main --completo # reprocesa todo el histórico (sigue siendo idempotente)
```

## 4.1 Estructura del código

```
etl/
├── main.py                    Orquestador: extracción → transformación → carga, transacción y bitácora
├── config.py                  Lee el .env (credenciales, desfase horario, nivel de log)
├── db.py                      Conexiones a PostgreSQL (psycopg2) y MongoDB (pymongo)
├── extraction/
│   ├── sql_viajes.py          Consultas SQL incrementales (JOIN y resumen de pagos con LATERAL)
│   └── mongo_delivery.py      Lecturas incrementales de colecciones; pedidos afectados por pagos y entregas
├── transformation/
│   ├── limpieza.py            Funciones puras: cédula, teléfono, correo, nombres, montos, UTC → local
│   ├── homologacion.py        Diccionarios de homologación y catálogo de ubicaciones
│   ├── clientes.py            Integración de clientes (clave de integración y regla de supervivencia)
│   ├── viajes.py              Dimensiones y hechos del servicio de viajes
│   ├── delivery.py            Dimensiones y hechos de delivery (pedido + detalle)
│   └── incidencias.py         Registro de rechazos y advertencias
└── loading/
    ├── comun.py               UPSERT genérico idempotente
    ├── dimensiones.py         Carga de dimensiones y mapas de claves sustitutas
    ├── hechos.py              Resolución de claves y carga de hechos
    └── control.py             Ejecuciones, marcas de agua e incidencias
```

## 4.2 Flujo

```mermaid
flowchart TD
    I([Inicio]) --> R["Registrar ejecución<br/>etl_ejecucion = EN_CURSO"]
    R --> W["Leer marcas de agua<br/>(etl_marca_agua)"]
    W --> X1["Extraer SQL viajes<br/>WHERE actualizado_en > marca"]
    W --> X2["Extraer MongoDB delivery<br/>{actualizado_en: {$gt: marca}}"]
    X1 --> T["Transformar<br/>limpieza · homologación · validación"]
    X2 --> T
    T --> C["Integrar clientes y ubicaciones"]
    C --> LD["UPSERT dimensiones<br/>(ubicación, cliente, conductor, vehículo,<br/>tarifa, comercio, producto, repartidor)"]
    LD --> K["Sustituir claves naturales<br/>por claves sustitutas (-1 si no existe)"]
    K --> LF["UPSERT hechos<br/>fact_viaje · fact_pedido · fact_detalle_pedido"]
    LF --> G["Guardar incidencias y nuevas marcas de agua"]
    G --> CM{"¿Error en<br/>algún paso?"}
    CM -- No --> OK["COMMIT<br/>ejecución = EXITOSO"]
    CM -- Sí --> RB["ROLLBACK<br/>ejecución = FALLIDO<br/>el DWH queda intacto"]
```

## 4.3 Extracción

| Fuente | Qué se extrae | Técnica |
|---|---|---|
| SQL `ubicaciones`, `tarifas` | Todo, siempre | Catálogos pequeños; las ubicaciones son el **catálogo maestro** de zonas. |
| SQL `clientes`, `conductores`, `vehiculos` | Filas con `actualizado_en > marca` | `clientes` incluye su ciudad y zona de residencia mediante JOIN. |
| SQL `viajes` + `pagos` | Viajes cuyo registro **o cuyos pagos** cambiaron | `LEFT JOIN LATERAL` que resume los pagos: monto aprobado, método efectivo y última modificación. |
| Mongo `comercios` | Todo, siempre | Catálogo necesario para la comisión y la zona del comercio. |
| Mongo `clientes`, `productos`, `repartidores` | `{actualizado_en: {$gt: marca}}` | |
| Mongo `pedidos` + `pagos` + `entregas` | Pedidos cuyo documento, pago **o** entrega cambió | Se unen los `pedido_id` afectados de las tres colecciones y se leen completos. |

**Marcas de agua** (`etl_control.etl_marca_agua`): después de una carga exitosa se guarda, por entidad, el mayor
`actualizado_en` procesado. Nunca retrocede (`GREATEST`). En la primera ejecución no hay marcas y la carga es completa.

## 4.4 Transformación

### Limpieza (`limpieza.py`)

| Regla | Ejemplo de entrada | Salida |
|---|---|---|
| Cédula | `v-12.345.678`, `12345678`, `V 12345678` | `V-12345678` |
| Teléfono (E.164) | `(0414) 123 45 67`, `+58-414-123-4567`, `584141234567` | `+584141234567` |
| Correo | `" Maria.Perez@GMAIL.com "` | `maria.perez@gmail.com` (se valida con expresión regular) |
| Nombre propio | `"maria  PEREZ de la rosa "` | `Maria Perez de la Rosa` |
| Montos | `double` de Mongo, `NUMERIC` de SQL | `Decimal` con 2 decimales (redondeo `HALF_UP`) |
| Fecha y hora | `2025-02-10T19:38:14Z` (UTC) | `2025-02-10 15:38:14` local → `fecha_key 20250210`, `hora_key 15` |

### Homologación (`homologacion.py`)

| Concepto | Viajes | Delivery | DWH |
|---|---|---|---|
| Estado | `completado` | `entregado` | `COMPLETADO` |
| | `cancelado_cliente`, `cancelado_conductor` | `cancelado`, `rechazado_comercio` | `CANCELADO` |
| | `solicitado`, `en_curso` | `pendiente`, `preparando`, `en_camino` | `EN_PROCESO` |
| Pago | `EFECTIVO` | `cash` | `EFECTIVO` |
| | `TARJETA_CREDITO` / `TARJETA_DEBITO` | `credit_card` / `debit_card` | `TARJETA_CREDITO` / `TARJETA_DEBITO` |
| | `PAGO_MOVIL` | `mobile_payment` | `PAGO_MOVIL` |
| | `BILLETERA` | `wallet` | `BILLETERA` |
| Estado del pago | `aprobado`, `rechazado`, `reembolsado` | `approved`, `declined`, `refunded` | `APROBADO`, `RECHAZADO`, `REEMBOLSADO` |
| Ciudad | catálogo | `Mcbo`, `MARACAIBO `, `Ccs` | `Maracaibo`, `Caracas` |
| Zona | catálogo con acentos | `tierra negra`, `CIRCUNVALACION 2` | `Tierra Negra`, `Circunvalación 2` |

### Cambios de estructura

- **Documento embebido → filas**: cada elemento de `pedidos.detalles[]` se convierte en una fila de
  `fact_detalle_pedido`, con su número de `linea`.
- **Colecciones separadas → medidas del pedido**: `pagos` se resume en `monto_pagado` y en el método de pago usado
  (el último pago no rechazado). `entregas` aporta repartidor, distancia, tiempo de entrega y calificación.
- **Nombre + apellido (SQL) y `nombre_completo` (Mongo)** se unifican en `nombre_completo`.
- **Medidas derivadas**: `ingreso_plataforma` = comisión de la tarifa (viajes), o comisión del comercio + costo de
  envío (delivery). También se calculan `tiempo_espera_min` y `tiempo_entrega_min`.

### Validación y calidad de datos

| Situación | Acción | Tipo |
|---|---|---|
| Sin fecha, estado desconocido, importe negativo o pedido sin productos | No se carga | `RECHAZO` |
| Cliente sin cédula ni correo válidos | No se carga | `RECHAZO` |
| Referencia a cliente, producto, comercio o ubicación inexistente | Se carga con la clave `-1` (Desconocido) | `ADVERTENCIA` |
| Subtotal o total que no coincide con la suma de las líneas | Se usa el valor recalculado | `ADVERTENCIA` |
| Línea con cantidad ≤ 0 | Se omite la línea | `ADVERTENCIA` |
| Cédula con formato irrecuperable | Se integra por correo | `ADVERTENCIA` |

Todas las incidencias quedan en `etl_control.etl_rechazo`, con el motivo y el registro original en JSON.

### Integración de clientes (`clientes.py`)

1. La **clave de integración** es la cédula normalizada (`CED:V-12345678`).
2. Si la cuenta no tiene cédula, se busca su correo entre los clientes ya identificados por cédula (en el lote y en
   el DWH). Si no aparece, la clave es `EMAIL:<correo>`.
3. Se agrupan todas las versiones del mismo cliente (cuentas duplicadas incluidas) y se fusionan con la **regla de
   supervivencia** (prioridad de la app de viajes).
4. Se compara el resultado con la fila existente en el DWH y **solo se escribe si cambió algo**.
5. Cada cuenta de origen se registra en `map_cliente_origen`.

## 4.5 Carga

### Orden

1. Dimensiones: ubicación → cliente → conductor, vehículo, tarifa, comercio, producto, repartidor.
2. `dim_fecha` se amplía si hace falta (`dwh.poblar_dim_fecha`).
3. Hechos: `fact_viaje` → `fact_pedido` → `fact_detalle_pedido`.
4. Incidencias y marcas de agua.
5. `COMMIT`. Todo ocurre en **una sola transacción**: si cualquier paso falla se hace `ROLLBACK` y el DWH queda como
   estaba.

### UPSERT idempotente (`loading/comun.py`)

```sql
INSERT INTO dwh.fact_viaje AS t (sistema_origen, viaje_id_origen, fecha_key, ..., etl_ejecucion_id)
VALUES (...), (...), ...
ON CONFLICT (sistema_origen, viaje_id_origen) DO UPDATE
   SET fecha_key = EXCLUDED.fecha_key, ..., fecha_actualizacion = now()
 WHERE (t.fecha_key, t.estado, t.monto_total, ...)
       IS DISTINCT FROM (EXCLUDED.fecha_key, EXCLUDED.estado, EXCLUDED.monto_total, ...)
RETURNING (xmax = 0) AS insertada;
```

- **Registro nuevo** → `INSERT`.
- **Registro que cambió en el origen** (por ejemplo, un viaje que pasa de `en_curso` a `completado`) → `UPDATE`
  conservando la misma clave sustituta.
- **Registro idéntico** → no se toca. Por eso, ejecutar el ETL varias veces **no crea duplicados ni reescribe filas**.
- `RETURNING (xmax = 0)` permite contar cuántas filas se insertaron y cuántas se actualizaron.
- Si un pedido pierde líneas en el origen, las líneas sobrantes se eliminan de `fact_detalle_pedido`.

### Bitácora (`etl_control`)

| Tabla | Contenido |
|---|---|
| `etl_ejecucion` | Una fila por ejecución: modo, estado, inicio, fin, filas extraídas y cargadas (JSON) y mensaje. |
| `etl_marca_agua` | Última marca procesada por entidad de origen. |
| `etl_rechazo` | Rechazos y advertencias con el registro original. |

Además, cada ejecución escribe un log en `logs/etl_AAAAMMDD.log`.

## 4.6 Ejemplo de ejecución real

Primera carga (completa):

```
=== ETL MoviGo - ejecución #1 (modo COMPLETO) ===
[1/3] EXTRACCIÓN
  [SQL viajes] viajes         5472 filas extraídas
  [Mongo delivery] pedidos        4797 documentos extraídos
  ...
[2/3] TRANSFORMACIÓN Y HOMOLOGACIÓN
  RECHAZO MONGO_DELIVERY/pedidos 67b130659d91833313bcf1c5: Importe negativo (total=-3.57)
  308 clientes, 5472 viajes, 4796 pedidos, 9762 líneas de pedido transformados
[3/3] CARGA EN EL DATA WAREHOUSE
  ADVERTENCIA MONGO_DELIVERY/pedidos 6874138db2f0d3303fa287d5: Cliente '683bd0403bfcdd619e47f6b0' no existe en el origen; se asigna 'Desconocido' (-1)
  ADVERTENCIA MONGO_DELIVERY/pedidos.detalles 692f86f4f987de27c1a69ed2#1: Producto '683bd040de96fd1bf336b8aa' no existe en el origen; se asigna 'Desconocido' (-1)
  dim_ubicacion          insertadas:     23  actualizadas:      0
  dim_cliente            insertadas:    240  actualizadas:      0
  ...
  fact_viaje             insertadas:   5472  actualizadas:      0
  fact_pedido            insertadas:   4796  actualizadas:      0
  fact_detalle_pedido    insertadas:   9762  actualizadas:      0
=== ETL #1 finalizado con ÉXITO: 1 rechazos, 2 advertencias, 2.8 s ===
```

Segunda ejecución sin cambios en el origen (incremental): extrae 0 filas y no inserta ni actualiza nada.

Después de `scripts/generate_new_activity.py` (incremental):

```
  [SQL viajes] clientes          1 filas extraídas
  [SQL viajes] viajes           15 filas extraídas
  [Mongo delivery] clientes          2 documentos extraídos
  [Mongo delivery] pedidos          12 documentos extraídos
  dim_cliente            insertadas:      1  actualizadas:      2
  dim_producto           insertadas:      0  actualizadas:      1
  fact_viaje             insertadas:     15  actualizadas:      0
  fact_pedido            insertadas:     12  actualizadas:      0
  fact_detalle_pedido    insertadas:     25  actualizadas:      0
```

En la siguiente ronda, los 2 viajes que estaban `en_curso` y los 2 pedidos `en_camino` se completan en el origen, y
el ETL los **actualiza** sin duplicarlos:

```
  fact_viaje             insertadas:      5  actualizadas:      2
  fact_pedido            insertadas:      4  actualizadas:      2
```

(Las cantidades de la actividad simulada varían en cada ejecución porque ese script es aleatorio a propósito.)
