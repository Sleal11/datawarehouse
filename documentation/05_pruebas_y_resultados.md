# 5. Pruebas y resultados

Todas las salidas de este documento son **reales**: se obtuvieron ejecutando los scripts del repositorio sobre las
bases levantadas con `docker compose`. La instalación local (sin Docker) se probó por separado (sección 5.8). Los valores de la actividad simulada varían en cada ejecución, porque
`generate_new_activity.py` es aleatorio a propósito.

Las secciones 5.3 a 5.5 muestran las primeras ejecuciones del proyecto, en orden. Las secciones 5.6 y 5.7
reflejan el **estado actual** del Data Warehouse (16 ejecuciones del ETL, 3 de diciembre de 2026).

## 5.1 Estrategia de pruebas

| Nivel | Qué se prueba | Cómo |
|---|---|---|
| Unitarias | Reglas de limpieza, homologación e integración de clientes (sin bases de datos) | `python -m unittest discover -s tests -v` |
| Conexiones | Que las 3 bases respondan | `scripts/validate_etl.py` |
| Reconciliación | Conteos y sumas de dinero del origen = DWH | `scripts/validate_etl.py` |
| Integración | Clientes únicos, clientes compartidos y trazabilidad de cada cuenta | `scripts/validate_etl.py` |
| Homologación | Conversión UTC → hora local de cada pedido | `scripts/validate_etl.py` |
| Calidad | Sin duplicados, sin huérfanos y miembros "Desconocido" justificados | `scripts/validate_etl.py` |
| Idempotencia | Repetir el ETL completo no cambia nada | `scripts/validate_etl.py` |
| Atomicidad | Una falla a mitad de la carga no deja datos parciales | `scripts/validate_etl.py` |
| Incremental | Solo se procesa lo nuevo o modificado | `scripts/validate_etl.py --con-actividad` |

## 5.2 Pruebas unitarias

```
$ python -m unittest discover -s tests -v
test_ciudades ... ok
test_codigos_de_pago_y_estados ... ok
test_zonas_contra_catalogo_maestro ... ok
test_misma_cedula_es_el_mismo_cliente ... ok
test_sin_cambios_no_reescribe ... ok
test_sin_cedula_se_integra_por_correo ... ok
test_cedula_en_todos_los_formatos ... ok
test_decimal ... ok
test_email ... ok
test_nombre_propio ... ok
test_telefono_a_e164 ... ok
test_utc_a_hora_local_venezuela ... ok
----------------------------------------------------------------------
Ran 12 tests in 0.001s

OK
```

## 5.3 Carga inicial

```
$ python -m etl.main
=== ETL MoviGo - ejecución #1 (modo COMPLETO) ===
[2/3] TRANSFORMACIÓN Y HOMOLOGACIÓN
  RECHAZO MONGO_DELIVERY/pedidos 67b130659d91833313bcf1c5: Importe negativo (total=-3.57)
  308 clientes, 5472 viajes, 4796 pedidos, 9762 líneas de pedido transformados
[3/3] CARGA EN EL DATA WAREHOUSE
  ADVERTENCIA MONGO_DELIVERY/pedidos 6874138db2f0d3303fa287d5: Cliente '683bd0403bfcdd619e47f6b0' no existe en el origen; se asigna 'Desconocido' (-1)
  ADVERTENCIA MONGO_DELIVERY/pedidos.detalles 692f86f4f987de27c1a69ed2#1: Producto '683bd040de96fd1bf336b8aa' no existe en el origen; se asigna 'Desconocido' (-1)
  dim_ubicacion          insertadas:     23  actualizadas:      0
  dim_cliente            insertadas:    240  actualizadas:      0
  dim_conductor          insertadas:     40  actualizadas:      0
  dim_vehiculo           insertadas:     40  actualizadas:      0
  dim_tarifa             insertadas:      8  actualizadas:      0
  dim_comercio           insertadas:     30  actualizadas:      0
  dim_producto           insertadas:    206  actualizadas:      0
  dim_repartidor         insertadas:     32  actualizadas:      0
  fact_viaje             insertadas:   5472  actualizadas:      0
  fact_pedido            insertadas:   4796  actualizadas:      0
  fact_detalle_pedido    insertadas:   9762  actualizadas:      0
=== ETL #1 finalizado con ÉXITO: 1 rechazos, 2 advertencias, 2.7 s ===
```

El ETL detectó las 3 anomalías que se sembraron a propósito:
- **Pedido con total negativo**: se rechaza (4.797 documentos → 4.796 hechos).
- **Pedido con cliente inexistente**: se carga con `cliente_key = -1`.
- **Línea con producto inexistente**: se carga con `producto_key = -1`.

Además, las 148 cuentas de delivery con datos "sucios" (cédulas, teléfonos, ciudades y zonas en distintos formatos)
se asociaron a las **23 zonas oficiales**. No se creó ninguna zona espuria. Las 308 cuentas se integraron en
**240 clientes únicos**.

## 5.4 Repetir el ETL no genera duplicados

```
$ python -m etl.main
=== ETL MoviGo - ejecución #2 (modo INCREMENTAL) ===
  [SQL viajes] clientes          0 filas extraídas
  [SQL viajes] viajes            0 filas extraídas
  [Mongo delivery] pedidos           0 documentos extraídos
  ...
  fact_viaje             insertadas:      0  actualizadas:      0
  fact_pedido            insertadas:      0  actualizadas:      0
  fact_detalle_pedido    insertadas:      0  actualizadas:      0
=== ETL #2 finalizado con ÉXITO: 0 rechazos, 0 advertencias, 0.1 s ===
```

Lo mismo ocurre con `python -m etl.main --completo`: relee los 5.472 viajes y 4.797 pedidos, pero inserta 0 y
actualiza 0, porque el `UPSERT` solo escribe si algún valor cambió.

## 5.5 Carga incremental: nuevos registros y actualizaciones

**Ronda 1.** Actividad nueva en ambas apps:

```
$ python scripts/generate_new_activity.py
Actividad en la app de VIAJES:
  viajes_completados       0
  viajes_nuevos            15
  clientes_actualizados    1
Actividad en la app de DELIVERY:
  pedidos_entregados       0
  pedidos_nuevos           12
  clientes_nuevos          2
  productos_actualizados   1

$ python -m etl.main
=== ETL MoviGo - ejecución #3 (modo INCREMENTAL) ===
  [SQL viajes] clientes          1 filas extraídas
  [SQL viajes] viajes           15 filas extraídas
  [Mongo delivery] clientes          2 documentos extraídos
  [Mongo delivery] productos         1 documentos extraídos
  [Mongo delivery] pedidos          12 documentos extraídos
  dim_cliente            insertadas:      1  actualizadas:      2
  dim_producto           insertadas:      0  actualizadas:      1
  fact_viaje             insertadas:     15  actualizadas:      0
  fact_pedido            insertadas:     12  actualizadas:      0
  fact_detalle_pedido    insertadas:     25  actualizadas:      0
```

En `dim_cliente` hay:
- **1 inserción**: un cliente nuevo que solo usa delivery.
- **2 actualizaciones**:
  - un cliente de viajes cambió su teléfono;
  - un cliente que solo usaba viajes se registró en delivery con su cédula escrita en otro formato. El ETL lo
    reconoció y cambió su tipo a *Ambos servicios*, sin crear un cliente nuevo.

**Ronda 2.** Los viajes que estaban `en_curso` y los pedidos `en_camino` se completan en el origen:

```
$ python scripts/generate_new_activity.py --viajes 5 --pedidos 4
  viajes_completados       2
  viajes_nuevos            5
  pedidos_entregados       2
  pedidos_nuevos           4

$ python -m etl.main
  dim_cliente            insertadas:      1  actualizadas:      2
  fact_viaje             insertadas:      5  actualizadas:      2
  fact_pedido            insertadas:      4  actualizadas:      2
  fact_detalle_pedido    insertadas:     10  actualizadas:      4
```

Los 2 viajes y los 2 pedidos que cambiaron de estado se **actualizaron** sin duplicarse: conservan su clave
sustituta y ahora son `COMPLETADO`. Las 4 líneas de detalle de esos pedidos actualizaron su `estado_pedido`.

## 5.6 Bitácora del ETL

`SELECT ejecucion_id, modo, estado, filas_cargadas->'fact_viaje', filas_cargadas->'fact_pedido', mensaje FROM etl_control.etl_ejecucion;`

| ejecucion_id | modo | estado | fact_viaje | fact_pedido | mensaje |
|---:|---|---|---|---|---|
| 1 | COMPLETO | EXITOSO | `{"insertadas": 5472, "actualizadas": 0}` | `{"insertadas": 4796, "actualizadas": 0}` | 1 rechazos, 2 advertencias, 2.7 s |
| 2 | INCREMENTAL | EXITOSO | `{"insertadas": 0, "actualizadas": 0}` | `{"insertadas": 0, "actualizadas": 0}` | 0 rechazos, 0 advertencias, 0.1 s |
| 3 | INCREMENTAL | EXITOSO | `{"insertadas": 15, "actualizadas": 0}` | `{"insertadas": 12, "actualizadas": 0}` | 0 rechazos, 0 advertencias, 0.1 s |
| 4 | INCREMENTAL | EXITOSO | `{"insertadas": 5, "actualizadas": 2}` | `{"insertadas": 4, "actualizadas": 2}` | 0 rechazos, 0 advertencias, 0.1 s |
| 5 | INCREMENTAL | EXITOSO | `{"insertadas": 10, "actualizadas": 2}` | `{"insertadas": 8, "actualizadas": 2}` | 0 rechazos, 0 advertencias, 0.1 s |
| 6 | COMPLETO | EXITOSO | `{"insertadas": 0, "actualizadas": 0}` | `{"insertadas": 0, "actualizadas": 0}` | 1 rechazos, 2 advertencias, 1.7 s |
| 7 | COMPLETO | FALLIDO |  |  | RuntimeError: falla simulada durante la carga de fact_detalle_pedido |
| 8 | INCREMENTAL | EXITOSO | `{"insertadas": 0, "actualizadas": 0}` | `{"insertadas": 0, "actualizadas": 0}` | 0 rechazos, 0 advertencias, 0.1 s |
| 9 | INCREMENTAL | EXITOSO | `{"insertadas": 15, "actualizadas": 2}` | `{"insertadas": 12, "actualizadas": 2}` | 0 rechazos, 0 advertencias, 0.2 s |
| 10 | INCREMENTAL | EXITOSO | `{"insertadas": 0, "actualizadas": 0}` | `{"insertadas": 0, "actualizadas": 0}` | 0 rechazos, 0 advertencias, 0.1 s |
| 11 | COMPLETO | EXITOSO | `{"insertadas": 0, "actualizadas": 0}` | `{"insertadas": 0, "actualizadas": 0}` | 1 rechazos, 2 advertencias, 2.5 s |
| 12 | COMPLETO | FALLIDO |  |  | RuntimeError: falla simulada durante la carga de fact_detalle_pedido |
| 13 | INCREMENTAL | EXITOSO | `{"insertadas": 10, "actualizadas": 2}` | `{"insertadas": 8, "actualizadas": 2}` | 0 rechazos, 0 advertencias, 0.2 s |
| 14 | COMPLETO | EXITOSO | `{"insertadas": 0, "actualizadas": 0}` | `{"insertadas": 0, "actualizadas": 0}` | 1 rechazos, 2 advertencias, 2.3 s |
| 15 | COMPLETO | FALLIDO |  |  | RuntimeError: falla simulada durante la carga de fact_detalle_pedido |
| 16 | INCREMENTAL | EXITOSO | `{"insertadas": 0, "actualizadas": 0}` | `{"insertadas": 0, "actualizadas": 0}` | 0 rechazos, 0 advertencias, 0.1 s |

Origen de cada ejecución:

| Ejecuciones | Origen |
|---|---|
| 1 | Carga inicial completa (sección 5.3) |
| 2 | ETL repetido sin cambios: 0 insertadas, 0 actualizadas (sección 5.4) |
| 3 y 4 | Rondas 1 y 2 de actividad simulada (sección 5.5) |
| 5, 6 y 7 | `validate_etl.py --con-actividad`: carga incremental, idempotencia y atomicidad (falla simulada) |
| 8 | ETL incremental sin actividad nueva: 0 cambios |
| 9 y 10 | Panel web: «Simular actividad nueva» + «Ejecutar ETL incremental», y luego otra vez el ETL sin cambios (ver [07_panel_web.md](07_panel_web.md)) |
| 11 y 12 | `validate_etl.py`: idempotencia y atomicidad (falla simulada) |
| 13, 14 y 15 | `validate_etl.py --con-actividad` (salida de la sección 5.7) |
| 16 | ETL incremental final sin actividad nueva: 0 cambios |

Todas las ejecuciones completas de verificación (6, 11 y 14) insertan y actualizan 0 filas. Las tres ejecuciones
FALLIDO (7, 12 y 15) son la prueba de atomicidad: la transacción se revirtió y el DWH no cambió.

Marcas de agua (`etl_control.etl_marca_agua`): cada fuente usa su propia convención horaria. Viajes guarda la hora
local y MongoDB guarda UTC; por eso las marcas difieren en 4 horas.

| entidad | ultima_marca |
|---|---|
| viajes.viajes | 2026-12-03 09:14:58.819644 |
| delivery.pedidos | 2026-12-03 13:14:59.081 |

## 5.7 Validación automática de punta a punta

Salida de la última ejecución (ejecuciones 13 a 15 de la bitácora):

```
$ python scripts/validate_etl.py --con-actividad

1. Conexiones
  [PASA ] PostgreSQL de viajes responde
  [PASA ] MongoDB de delivery responde
  [PASA ] PostgreSQL del Data Warehouse responde

2. Carga incremental: actividad nueva en ambas apps + ETL incremental
  [PASA ] La ejecución fue incremental (usa marcas de agua)
  [PASA ] Solo se extrajeron los viajes nuevos o modificados  (12 extraídos)
  [PASA ] Se incorporaron los viajes nuevos  (5517 -> 5527)
  [PASA ] Se incorporaron los pedidos nuevos  (4832 -> 4840)

3. Reconciliación de la app de VIAJES (PostgreSQL -> fact_viaje)
  [PASA ] Cantidad de viajes origen = DWH  (5527 vs 5527)
  [PASA ] Suma de monto_total origen = DWH  (35845.48 vs 35845.48)
  [PASA ] Suma de pagos aprobados origen = DWH (monto_pagado)  (35499.97 vs 35499.97)
  [PASA ] Viajes completados origen = DWH (estado homologado)  (4760 vs 4760)

4. Reconciliación de la app de DELIVERY (MongoDB -> fact_pedido / fact_detalle_pedido)
  [PASA ] Pedidos válidos origen = DWH  (4840 válidos de 4841 documentos vs 4840)
  [PASA ] Suma de pagos aprobados origen = DWH  (99563.73 vs 99563.73)
  [PASA ] Líneas de detalle (arreglo embebido) origen = DWH  (9855 vs 9855)
  [PASA ] Unidades vendidas origen = DWH  (15892 vs 15892)
  [PASA ] Pedidos entregados origen = DWH (estado homologado)  (4284 vs 4284)

5. Integración de clientes (cédula normalizada; correo si no hay cédula)
  [PASA ] Clientes únicos integrados = personas distintas en ambas apps  (318 cuentas -> 245 personas; DWH 245)
  [PASA ] Clientes que usan ambos servicios  (esperados 70, DWH 70)
  [PASA ] Cada cuenta de origen tiene trazabilidad en map_cliente_origen  (318 de 318)

6. Homologación de fechas (MongoDB UTC -> hora local)
  [PASA ] fecha_key y hora_key de cada pedido corresponden a la hora local  (0 diferencias)

7. Duplicados e integridad referencial en el DWH
  [PASA ] Sin duplicados en dwh.fact_viaje  (0 claves repetidas)
  [PASA ] Sin duplicados en dwh.fact_pedido  (0 claves repetidas)
  [PASA ] Sin duplicados en dwh.fact_detalle_pedido  (0 claves repetidas)
  [PASA ] Sin duplicados en dwh.dim_cliente  (0 claves repetidas)
  [PASA ] Sin duplicados en dwh.dim_ubicacion  (0 claves repetidas)
  [PASA ] Sin duplicados en dwh.dim_conductor  (0 claves repetidas)
  [PASA ] Sin duplicados en dwh.dim_producto  (0 claves repetidas)
  [PASA ] Toda línea de detalle pertenece a un pedido cargado  (0 huérfanas)
  [PASA ] Hechos con miembro 'Desconocido' (-1) = advertencias registradas por el ETL  (1 hechos, 1 advertencias)

8. Idempotencia: ejecutar de nuevo el ETL COMPLETO no debe cambiar nada
  [PASA ] El ETL repetido no inserta ni actualiza filas  (0 cambios)
  [PASA ] Conteos, sumas y claves máximas idénticos antes y después

9. Atomicidad: si el ETL falla a mitad de la carga, el DWH no cambia
  [PASA ] La falla se propaga y el proceso termina con error
  [PASA ] Rollback total: el DWH quedó exactamente como estaba
  [PASA ] La ejecución quedó registrada como FALLIDO en la bitácora  (FALLIDO)

======================================================================
RESULTADO: 34 de 34 pruebas superadas
```

Sin `--con-actividad` se ejecutan las mismas pruebas, excepto la sección de carga incremental (30 pruebas).

Estado del DWH después de esta validación:

| Medida | Valor |
|---|---:|
| Viajes (`fact_viaje`) | 5,527 |
| Pedidos válidos (`fact_pedido`) | 4,840 de 4,841 documentos |
| Líneas de pedido (`fact_detalle_pedido`) | 9,855 |
| Cuentas de clientes en las dos apps | 318 |
| Clientes únicos integrados | 245 (70 usan ambos servicios) |
| Pagos aprobados de viajes | $35,499.97 |
| Pagos aprobados de delivery | $99,563.73 |

## 5.8 Pruebas del panel web

El panel (`python dashboard/server.py`) se probó contra el DWH real con Chromium (Playwright):

| Prueba | Resultado |
|---|---|
| Las cifras del panel coinciden con SQL directo | 2025 + Viajes: 2,440 viajes y $14,776.35 en ambos |
| Las 5 secciones en tema claro y oscuro | Sin errores en la consola del navegador |
| Tooltip, filtros (guardados en la URL), vista de tabla y cambio de tema | Funcionan |
| Simular actividad → ETL incremental desde la interfaz | Ejecución #9: 57 filas insertadas y 11 actualizadas |
| Repetir el ETL desde la interfaz | Ejecución #10: 0 insertadas y 0 actualizadas |
| Vista móvil (390 px) | Sin desplazamiento horizontal |
| Parámetro inválido (`anio=abc`) y ruta `/../.env` | `400` y `404` |

Detalle en [07_panel_web.md](07_panel_web.md).

### Instalación sin Docker

Para comprobar la opción A del README se usó un servidor PostgreSQL limpio (sólo el usuario `postgres`, sin bases
creadas, con el servidor en UTC) y un MongoDB sin autenticación, en los puertos por defecto (5432 y 27017), con la
plantilla `.env.sin_docker.example`:

| Prueba | Resultado |
|---|---|
| `python scripts/preparar_proyecto.py` desde cero | Creó `viajes_db` y `datawarehouse`, generó los datos y cargó el DWH en 7 s: 5,472 viajes, 4,796 pedidos, 308 cuentas → 240 clientes (los mismos números que con Docker) |
| Zona horaria de las bases creadas | `America/Caracas` (igual que los contenedores) |
| `python scripts/validate_etl.py --con-actividad` | 34 de 34 pruebas superadas |
| Repetir `preparar_proyecto.py` | Conserva los datos y el ETL no inserta ni actualiza nada |
| Panel web sobre esa instalación | Responde con los datos del DWH |
| Servidor apagado | Mensaje claro en lugar de un error de Python |

## 5.9 Errores encontrados y corregidos durante el desarrollo

| Problema detectado en las pruebas | Corrección |
|---|---|
| La ejecución incremental volvía a leer todas las filas: la marca de agua usaba `>=` y todas las filas sembradas tenían el mismo `actualizado_en`. | Comparación estricta `>` / `$gt`. Las filas no se pierden porque la marca es el máximo realmente procesado. |
| La concentración de clientes era irreal (un cliente con más de 600 servicios). | Distribución de Pareto acotada (`paretovariate(1.8)`, máximo 8). |
| El simulador podía "registrar en delivery" a un cliente que ya estaba integrado por correo, sin cambiar el conteo de clientes compartidos. | El simulador excluye también por correo. |
| En la consulta 01, la fila "TOTAL EMPRESA" quedaba en medio de la tabla. | `ORDER BY GROUPING(servicio), servicio`. |
| El formato numérico mostraba los años como `2,025`. | Las columnas de año, mes y claves se muestran sin separador de miles. |
| El botón «Simular actividad» del panel fallaba con `No module named '_bootstrap'`. El panel mostró el error correctamente y no se modificó ningún dato. | El servidor agrega la carpeta `scripts/` al `sys.path` antes de importar el simulador. |
| En el gráfico mensual del panel, el mes en curso (pocos días de datos) parecía una caída brusca de ventas. | El mes parcial se omite del gráfico y queda en la tabla con la marca «(parcial)» y una nota. |
