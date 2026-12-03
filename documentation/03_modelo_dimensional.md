# 3. Diseño del Data Warehouse: modelo dimensional

Archivo: [`databases/data_warehouse/schema.sql`](../databases/data_warehouse/schema.sql)

El DWH **no copia** las tablas operativas. Se diseñó con la metodología de Kimball:
1. elegir los procesos de negocio,
2. declarar la granularidad,
3. identificar las dimensiones y
4. identificar los hechos (medidas).

## 3.1 Procesos de negocio y granularidad

| Proceso de negocio | Tabla de hechos | Granularidad: qué representa **una fila** | Filas (carga inicial) |
|---|---|---|---:|
| Viajes solicitados | `dwh.fact_viaje` | Un viaje solicitado en la app de viajes (completado, cancelado o en curso) | 5.472 |
| Pedidos de delivery | `dwh.fact_pedido` | Un pedido realizado en la app de delivery | 4.796 |
| Venta de productos | `dwh.fact_detalle_pedido` | Una línea de producto dentro de un pedido | 9.762 |

**¿Por qué tres tablas de hechos y no una sola?**
- Un viaje y un pedido son procesos distintos con **medidas distintas**: el viaje tiene distancia, duración, espera y
  tarifa; el pedido tiene subtotal, envío, descuento e ítems. Unirlos en una sola tabla llenaría la mitad de las
  columnas con NULL.
- El detalle del pedido tiene una **granularidad más fina** que el pedido. Si se mezclaran, el costo de envío o la
  propina se repetirían en cada línea y las sumas saldrían infladas. Por eso el detalle tiene su propia tabla de hechos.
- Los dos procesos se comparan a través de las **dimensiones conformadas** (compartidas) y de la vista
  `dwh.vw_actividad_servicios`, que hace un *drill-across* al nivel común "una transacción de servicio".

## 3.2 Matriz de bus (procesos × dimensiones)

| Dimensión | fact_viaje | fact_pedido | fact_detalle_pedido | Tipo |
|---|:---:|:---:|:---:|---|
| `dim_fecha` | ✔ | ✔ | ✔ | **Conformada** |
| `dim_hora` | ✔ | ✔ | | **Conformada** |
| `dim_cliente` (integrado) | ✔ | ✔ | ✔ | **Conformada** |
| `dim_ubicacion` | ✔ origen / destino | ✔ entrega / comercio | ✔ entrega | **Conformada**, con roles |
| `dim_metodo_pago` | ✔ | ✔ | | **Conformada** (homologada) |
| `dim_conductor` | ✔ | | | Propia de viajes |
| `dim_vehiculo` | ✔ | | | Propia de viajes |
| `dim_tarifa` | ✔ | | | Propia de viajes |
| `dim_comercio` | | ✔ | ✔ | Propia de delivery |
| `dim_repartidor` | | ✔ | | Propia de delivery |
| `dim_producto` | | | ✔ | Propia de delivery |

## 3.3 Esquemas estrella

### Estrella de viajes

```mermaid
erDiagram
    FACT_VIAJE }o--|| DIM_FECHA : fecha_key
    FACT_VIAJE }o--|| DIM_HORA : hora_key
    FACT_VIAJE }o--|| DIM_CLIENTE : cliente_key
    FACT_VIAJE }o--|| DIM_CONDUCTOR : conductor_key
    FACT_VIAJE }o--|| DIM_VEHICULO : vehiculo_key
    FACT_VIAJE }o--|| DIM_TARIFA : tarifa_key
    FACT_VIAJE }o--|| DIM_UBICACION : "ubicacion_origen_key"
    FACT_VIAJE }o--|| DIM_UBICACION : "ubicacion_destino_key"
    FACT_VIAJE }o--|| DIM_METODO_PAGO : metodo_pago_key

    FACT_VIAJE {
        bigint viaje_key PK
        varchar sistema_origen "SQL_VIAJES"
        varchar viaje_id_origen "dim. degenerada"
        varchar estado "COMPLETADO|CANCELADO|EN_PROCESO"
        smallint cantidad_viajes "1"
        smallint es_completado "0/1"
        smallint es_cancelado "0/1"
        numeric distancia_km
        numeric duracion_min
        numeric tiempo_espera_min
        numeric monto_tarifa
        numeric propina
        numeric monto_total
        numeric monto_pagado
        numeric ingreso_plataforma
        smallint calificacion
        bigint etl_ejecucion_id
    }
```

### Estrella de delivery (pedido y detalle)

```mermaid
erDiagram
    FACT_PEDIDO }o--|| DIM_FECHA : fecha_key
    FACT_PEDIDO }o--|| DIM_HORA : hora_key
    FACT_PEDIDO }o--|| DIM_CLIENTE : cliente_key
    FACT_PEDIDO }o--|| DIM_COMERCIO : comercio_key
    FACT_PEDIDO }o--|| DIM_REPARTIDOR : repartidor_key
    FACT_PEDIDO }o--|| DIM_UBICACION : "ubicacion_entrega_key"
    FACT_PEDIDO }o--|| DIM_UBICACION : "ubicacion_comercio_key"
    FACT_PEDIDO }o--|| DIM_METODO_PAGO : metodo_pago_key
    FACT_DETALLE_PEDIDO }o--|| DIM_FECHA : fecha_key
    FACT_DETALLE_PEDIDO }o--|| DIM_CLIENTE : cliente_key
    FACT_DETALLE_PEDIDO }o--|| DIM_COMERCIO : comercio_key
    FACT_DETALLE_PEDIDO }o--|| DIM_PRODUCTO : producto_key
    FACT_DETALLE_PEDIDO }o--|| DIM_UBICACION : ubicacion_entrega_key

    FACT_PEDIDO {
        bigint pedido_key PK
        varchar sistema_origen "MONGO_DELIVERY"
        varchar pedido_id_origen "ObjectId"
        varchar codigo_pedido "dim. degenerada"
        varchar estado
        smallint es_completado
        smallint es_cancelado
        int cantidad_items
        int cantidad_lineas
        numeric subtotal
        numeric costo_envio
        numeric descuento
        numeric propina
        numeric monto_total
        numeric monto_pagado
        numeric ingreso_plataforma
        numeric distancia_km
        numeric tiempo_entrega_min
        smallint calificacion_repartidor
    }
    FACT_DETALLE_PEDIDO {
        bigint detalle_key PK
        varchar pedido_id_origen
        smallint linea
        varchar estado_pedido
        int cantidad
        numeric precio_unitario
        numeric monto_linea
    }
```

### Vista general (constelación de hechos)

```mermaid
flowchart TB
    F1(["fact_viaje"]):::hecho
    F2(["fact_pedido"]):::hecho
    F3(["fact_detalle_pedido"]):::hecho
    DF["dim_fecha"]:::conf
    DH["dim_hora"]:::conf
    DC["dim_cliente"]:::conf
    DU["dim_ubicacion"]:::conf
    DM["dim_metodo_pago"]:::conf
    DCo["dim_conductor"]
    DV["dim_vehiculo"]
    DT["dim_tarifa"]
    DCm["dim_comercio"]
    DR["dim_repartidor"]
    DP["dim_producto"]
    MAP["map_cliente_origen<br/>(trazabilidad)"]
    F1 --- DF & DH & DC & DU & DM & DCo & DV & DT
    F2 --- DF & DH & DC & DU & DM & DCm & DR
    F3 --- DF & DC & DU & DCm & DP
    DC --- MAP
    classDef hecho fill:#fde68a,stroke:#b45309,color:#111
    classDef conf fill:#bfdbfe,stroke:#1d4ed8,color:#111
```

Azul: dimensiones compartidas por ambos servicios. Amarillo: tablas de hechos.

## 3.4 Dimensiones

| Dimensión | Clave natural | Atributos principales | Notas |
|---|---|---|---|
| `dim_fecha` | la fecha (`fecha_key` = AAAAMMDD) | día, día de la semana, fin de semana, semana, mes, año-mes, trimestre, semestre, año | Se genera con la función `dwh.poblar_dim_fecha()`; el ETL la amplía si llegan fechas fuera del rango. |
| `dim_hora` | hora 0–23 | franja horaria (Madrugada, Mañana, Mediodía, Tarde, Noche) y hora pico | Separada de la fecha para que `dim_fecha` no crezca 24 veces. |
| `dim_cliente` | `clave_integracion` (`CED:V-12345678` o `EMAIL:...`) | nombre, cédula, correo, teléfono, residencia, fecha de registro, `es_cliente_viajes`, `es_cliente_delivery`, `tipo_cliente` (columna calculada) | **Cliente integrado** de ambas apps. |
| `map_cliente_origen` | (`sistema_origen`, `id_origen`) | `cliente_key` | Tabla puente de trazabilidad: qué cuenta de cada app corresponde a cada cliente integrado (incluye las cuentas duplicadas). |
| `dim_ubicacion` | (`ciudad`, `zona`) | estado, país, latitud, longitud y `fuente` (sistema que la reportó primero) | Homologada con el catálogo maestro de la app de viajes. |
| `dim_metodo_pago` | `codigo` | descripción y tipo (Efectivo / Electrónico) | Catálogo estático homologado. |
| `dim_conductor` | `conductor_id_origen` | nombre, cédula, licencia, ingreso, calificación, estado | |
| `dim_vehiculo` | `vehiculo_id_origen` | placa, marca, modelo, año, color, tipo | |
| `dim_tarifa` | `tarifa_id_origen` | categoría, precios, comisión, vigencia | Cada versión de tarifa es un miembro distinto. |
| `dim_comercio` | `comercio_id_origen` | nombre, categoría, tipo de cocina, ciudad, zona, comisión | |
| `dim_producto` | `producto_id_origen` | nombre, categoría, comercio (desnormalizado), precio actual | El precio histórico se guarda en el hecho (`precio_unitario`). |
| `dim_repartidor` | `repartidor_id_origen` | nombre, tipo de vehículo, ciudad, calificación, estado | |

### Técnicas de modelado aplicadas

- **Claves sustitutas** (`*_key`, `SERIAL`): el DWH no depende de los IDs de origen, que además son de tipos distintos
  (entero y `ObjectId`).
- **Miembro desconocido (`key = -1`)** en todas las dimensiones. Si un hecho referencia algo que no existe (por ejemplo,
  un pedido con un cliente inexistente), se carga con -1 en lugar de perderse, y se registra una advertencia.
  La integridad referencial (FK) queda garantizada.
- **Dimensiones con roles** (*role-playing*): `dim_ubicacion` funciona como origen y destino del viaje, y como zona
  de entrega y zona del comercio del pedido.
- **Dimensiones degeneradas**: `viaje_id_origen` y `codigo_pedido` se guardan en el hecho, sin una dimensión propia.
- **SCD tipo 1**: cuando un atributo cambia en el origen (teléfono, precio, calificación), se sobrescribe. Se eligió
  por simplicidad; el historial de precios relevante ya está en los hechos.
- **Medidas aditivas y banderas 0/1** (`es_completado`, `es_cancelado`, `cantidad_viajes`): permiten contar con
  `SUM`. La tasa de cancelación sale de `SUM(es_cancelado) / SUM(cantidad)`.
- **Medidas derivadas por el ETL**: `monto_pagado` (pagos aprobados), `ingreso_plataforma` (comisión de MoviGo),
  `tiempo_espera_min` y `tiempo_entrega_min`.

## 3.5 Integración de los dos servicios

### Cliente integrado

Un mismo cliente puede aparecer con datos diferentes en cada app. El ETL lo identifica así:

```mermaid
flowchart LR
    A["Cuenta app viajes<br/>V-14199616<br/>jorge.molero@hotmail.com"] --> N1["normalizar cédula<br/>V-14199616"]
    B["Cuenta app delivery<br/>'14.199.616'<br/>'jorge molero'"] --> N2["normalizar cédula<br/>V-14199616"]
    C["Cuenta delivery SIN cédula<br/>correo = correo de viajes"] --> N3["buscar por correo"]
    N1 --> K["clave_integracion<br/>CED:V-14199616"]
    N2 --> K
    N3 --> K
    K --> D["dim_cliente<br/>1 fila · tipo 'Ambos servicios'"]
    A -. map_cliente_origen .-> D
    B -. map_cliente_origen .-> D
```

**Regla de supervivencia** cuando los datos difieren: la app de **viajes tiene prioridad**, porque valida con
restricciones SQL. Delivery solo completa lo que falta. La fecha de registro es la más antigua, y las banderas de uso
se acumulan.

Resultado con los datos de prueba: **308 cuentas de origen → 240 clientes únicos**.
- 160 cuentas de viajes y 148 de delivery.
- 65 clientes usan ambos servicios.
- 3 cuentas duplicadas se fusionan.
- 2 clientes se integran por correo porque no tienen cédula en delivery.

### Ubicación conformada

La app de viajes tiene un catálogo oficial de 23 zonas. En delivery, el usuario escribe la ciudad y el sector
libremente (`"Mcbo"`, `"tierra negra"`, `"CIRCUNVALACION 2"`). El ETL compara el texto sin acentos, sin mayúsculas
y sin espacios extra contra el catálogo, y asigna la zona oficial. Así, las 23 zonas de `dim_ubicacion` sirven para
los dos servicios, y se puede comparar en qué zonas hay más viajes y más entregas.

### Vista consolidada `dwh.vw_actividad_servicios`

Es una vista `UNION ALL` de `fact_viaje` y `fact_pedido`, solo con las columnas que tienen el mismo significado en
ambos procesos:

| Columna | Viajes | Delivery |
|---|---|---|
| `servicio` | `'Viajes'` | `'Delivery'` |
| `fecha_key`, `hora_key`, `cliente_key`, `metodo_pago_key`, `estado` | iguales (dimensiones conformadas) | iguales |
| `ubicacion_key` | zona de origen del viaje | zona de entrega del pedido |
| `monto_total`, `monto_pagado`, `ingreso_plataforma`, `es_completado`, `es_cancelado` | medidas homologadas | medidas homologadas |

Permite responder con una sola consulta "¿cuántos servicios y cuántos ingresos tuvo la empresa?" sin crear una
tabla de hechos artificial.

## 3.6 Trazabilidad del origen

| Elemento | Dónde |
|---|---|
| Sistema de origen de cada hecho | `sistema_origen` (`SQL_VIAJES` / `MONGO_DELIVERY`) |
| Registro de origen | `viaje_id_origen`, `pedido_id_origen` (ObjectId), `*_id_origen` en las dimensiones |
| Cuentas de origen de cada cliente | `dwh.map_cliente_origen` |
| Primera fuente de cada ubicación | `dim_ubicacion.fuente` |
| Ejecución que cargó o actualizó el dato | `etl_ejecucion_id` → `etl_control.etl_ejecucion` |
| Fecha de carga y de última actualización | `fecha_carga`, `fecha_actualizacion` |
| Registros rechazados o corregidos | `etl_control.etl_rechazo` (con el registro original en JSON) |

## 3.7 Preguntas de negocio que responde el modelo

| Pregunta | Consulta | Tablas usadas |
|---|---|---|
| ¿Cuántos viajes y pedidos se realizaron? | `01_resumen_general.sql` | vista consolidada |
| ¿Cuáles son los ingresos por servicio? | `02_ingresos_por_servicio_y_anio.sql` | vista + `dim_fecha` |
| ¿Cómo se distribuyen los ingresos entre viajes y delivery? | `03_distribucion_ingresos.sql` | vista + `dim_fecha` |
| ¿Qué días y meses tienen mayor actividad? | `04_...dia_semana.sql`, `05_meses_mayor_actividad.sql` | vista + `dim_fecha` |
| ¿A qué horas hay más demanda? | `06_actividad_por_franja_horaria.sql` | vista + `dim_hora` |
| ¿Qué zonas tienen más viajes y entregas? | `07_zonas_mayor_actividad.sql` | `fact_viaje`, `fact_pedido`, `dim_ubicacion` |
| ¿Qué clientes usan más los servicios? | `08_top_clientes.sql` | vista + `dim_cliente` |
| ¿Valen más los clientes que usan ambos servicios? | `09_clientes_por_segmento.sql` | vista + `dim_cliente` |
| ¿Cómo evoluciona la empresa en el tiempo? | `10_tendencia_mensual.sql` | vista + `dim_fecha` (LAG, promedio móvil) |
| Métodos de pago, productos, comercios, conductores y categorías | `11` a `15` | estrellas específicas |
| Trazabilidad y calidad de datos | `16_trazabilidad_etl.sql`, `17_incidencias_calidad_datos.sql` | `etl_control` |

Los resultados reales de todas las consultas están en [06_resultados_consultas.md](06_resultados_consultas.md).
