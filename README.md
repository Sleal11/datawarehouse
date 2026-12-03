# Data Warehouse MoviGo: integración de viajes (SQL) y delivery (MongoDB)

Proyecto final de **Base de Datos II**. Contiene un Data Warehouse que integra la información de dos aplicaciones
de una misma empresa ficticia, **MoviGo** (modelo de negocio similar a Yummy):

- **MoviGo Viajes**: solicitud de viajes. Base operativa **PostgreSQL** (SQL).
- **MoviGo Delivery**: pedidos de comida y otros productos. Base operativa **MongoDB** (NoSQL).

Un **proceso ETL en Python** extrae los datos de ambas bases, los limpia, homologa e integra (incluido el *mismo
cliente* en las dos apps), y los carga sin duplicados en un **Data Warehouse PostgreSQL** con modelo dimensional.

---

## Contenido

1. [Objetivo general](#1-objetivo-general)
2. [Tecnologías utilizadas](#2-tecnologías-utilizadas)
3. [Arquitectura del sistema](#3-arquitectura-del-sistema)
4. [Diseño de las bases de datos operativas](#4-diseño-de-las-bases-de-datos-operativas)
5. [Diseño del Data Warehouse (modelo dimensional)](#5-diseño-del-data-warehouse-modelo-dimensional)
6. [Funcionamiento del proceso ETL](#6-funcionamiento-del-proceso-etl)
7. [Estructura del repositorio](#7-estructura-del-repositorio)
8. [Requisitos para ejecutar el proyecto](#8-requisitos-para-ejecutar-el-proyecto)
9. [Instalación y configuración](#9-instalación-y-configuración)
10. [Cómo iniciar las bases de datos](#10-cómo-iniciar-las-bases-de-datos)
11. [Cómo generar los datos de prueba](#11-cómo-generar-los-datos-de-prueba)
12. [Cómo ejecutar el proceso ETL](#12-cómo-ejecutar-el-proceso-etl)
13. [Cómo realizar las consultas analíticas](#13-cómo-realizar-las-consultas-analíticas)
14. [Panel web de análisis](#14-panel-web-de-análisis)
15. [Pruebas y verificación](#15-pruebas-y-verificación)
16. [Guion de demostración](#16-guion-de-demostración)
17. [Solución de problemas](#17-solución-de-problemas)

Documentación detallada en [`documentation/`](documentation):

| Documento | Contenido |
|---|---|
| [01_analisis_y_arquitectura.md](documentation/01_analisis_y_arquitectura.md) | Análisis inicial, decisiones tecnológicas, arquitectura y requisitos |
| [02_bases_datos_operativas.md](documentation/02_bases_datos_operativas.md) | Modelo ER de viajes, colecciones de MongoDB, diferencias entre fuentes y datos de prueba |
| [03_modelo_dimensional.md](documentation/03_modelo_dimensional.md) | Granularidad, matriz de bus, estrellas, dimensiones, integración y trazabilidad |
| [04_proceso_etl.md](documentation/04_proceso_etl.md) | Extracción incremental, reglas de limpieza y homologación, UPSERT, bitácora |
| [05_pruebas_y_resultados.md](documentation/05_pruebas_y_resultados.md) | Estrategia de pruebas y resultados reales |
| [06_resultados_consultas.md](documentation/06_resultados_consultas.md) | Resultados reales de las 17 consultas analíticas |
| [07_panel_web.md](documentation/07_panel_web.md) | Interfaz web: arquitectura, secciones, API y decisiones de diseño |

---

## 1. Objetivo general

Diseñar y construir un Data Warehouse que centralice la información de las aplicaciones de viajes y de delivery de
MoviGo, para analizar la actividad de la empresa desde distintas perspectivas: tiempo, cliente, zona, servicio,
método de pago, conductor, comercio y producto. Las dos bases operativas se mantienen independientes y el DWH se
alimenta con un proceso ETL automático, repetible y trazable.

**Objetivos específicos** (requisitos del profesor):

| # | Requisito | Resultado |
|---|---|---|
| R1 | Construir el Data Warehouse | Modelo dimensional con 3 tablas de hechos, 11 dimensiones (5 compartidas), vista consolidada y trazabilidad |
| R2 | Bases de datos operativas | PostgreSQL de viajes (7 tablas) y MongoDB de delivery (7 colecciones), con más de 20.000 registros de prueba |
| R3 | Script ETL automático | `python -m etl.main`: incremental, idempotente, transaccional, con limpieza, homologación e integración |

## 2. Tecnologías utilizadas

| Componente | Tecnología | Uso |
|---|---|---|
| BD operativa de viajes | PostgreSQL 16 | Modelo relacional normalizado, restricciones y triggers |
| BD operativa de delivery | MongoDB 7 | Documentos con validación `$jsonSchema` |
| Data Warehouse | PostgreSQL 16 | Modelo estrella, funciones de ventana, `ROLLUP` y `GROUPING SETS` |
| ETL y scripts | Python 3.10+ | `psycopg2-binary`, `pymongo`, `python-dotenv` (sin frameworks) |
| Infraestructura | Instalación local o Docker Compose | Los tres servidores: instalados en el equipo o en contenedores |
| Panel web | Python `http.server` + HTML/CSS/JS | Interfaz sobre el DWH, gráficos SVG propios (sin dependencias nuevas) |
| Diagramas | Mermaid | GitHub los muestra directamente en los archivos `.md` |

## 3. Arquitectura del sistema

```mermaid
flowchart LR
    subgraph OLTP["Bases operativas independientes"]
        A[("PostgreSQL<br/>viajes_db<br/>puerto 5433")]
        B[("MongoDB<br/>delivery_db<br/>puerto 27018")]
    end
    subgraph ETL["ETL en Python  ·  python -m etl.main"]
        E1["Extracción<br/>incremental"] --> E2["Transformación<br/>limpieza · homologación<br/>integración"] --> E3["Carga<br/>UPSERT en una<br/>transacción"]
    end
    subgraph DW["Data Warehouse · PostgreSQL · puerto 5434"]
        D1["dwh: dimensiones,<br/>hechos y vista consolidada"]
        D2["etl_control: ejecuciones,<br/>marcas de agua y rechazos"]
    end
    A --> E1
    B --> E1
    E3 --> D1
    E3 --> D2
    D1 --> Q["17 consultas analíticas<br/>scripts/run_queries.py"]
```

- Cada base corre en **su propio contenedor** (`movigo_viajes_db`, `movigo_delivery_db`, `movigo_dwh_db`).
- El ETL se conecta a las tres. Las bases operativas solo se **leen**; nunca se modifican.
- Las credenciales están en `.env`, que no se sube al repositorio.

Más detalle en [documentation/01_analisis_y_arquitectura.md](documentation/01_analisis_y_arquitectura.md).

## 4. Diseño de las bases de datos operativas

### 4.1 Viajes: PostgreSQL

```mermaid
erDiagram
    UBICACIONES ||--o{ CLIENTES : "reside en"
    UBICACIONES ||--o{ VIAJES : "origen / destino"
    CLIENTES ||--o{ VIAJES : solicita
    CONDUCTORES ||--o{ VEHICULOS : posee
    CONDUCTORES |o--o{ VIAJES : realiza
    VEHICULOS |o--o{ VIAJES : "se usa en"
    TARIFAS ||--o{ VIAJES : "se cobra con"
    VIAJES ||--o{ PAGOS : "se paga con"
```

| Tabla | Descripción | Restricciones destacadas |
|---|---|---|
| `ubicaciones` | Zonas donde opera el servicio (catálogo maestro) | `UNIQUE(ciudad, zona)` |
| `clientes` | Pasajeros | `UNIQUE(cedula)`, `UNIQUE(email)`, FK a ubicación de residencia |
| `conductores` | Conductores afiliados | `UNIQUE(cedula)`, `UNIQUE(licencia)`, `CHECK` de estado y calificación |
| `vehiculos` | Vehículo de cada conductor | `UNIQUE(placa)`, `CHECK` de tipo y año |
| `tarifas` | Precio por categoría con **vigencia** (versión 2025 y 2026) | `UNIQUE(categoria, vigente_desde)` |
| `viajes` | Transacción principal | 6 FK, `CHECK` de estado, montos ≥ 0 y orden de fechas |
| `pagos` | Intentos de pago de cada viaje (puede haber rechazados) | `CHECK` de método y estado |

Todas las tablas tienen `actualizado_en`, mantenida por un **trigger**, que permite la extracción incremental.

### 4.2 Delivery: MongoDB

| Colección | Contenido | Diseño |
|---|---|---|
| `clientes` | Usuarios de la app | `direcciones[]` **embebidas** |
| `comercios` | Restaurantes, farmacias, supermercados, licorerías | `direccion{}` embebida |
| `productos` | Catálogo de cada comercio | Referencia `comercio_id` |
| `repartidores` | Repartidores | `vehiculo{}` embebido |
| `pedidos` | Pedido con sus **detalles embebidos** (`detalles[]`) y la dirección de entrega | Referencias `cliente_id` y `comercio_id` |
| `pagos` | Intentos de pago (aprobado, rechazado, reembolsado) | Colección separada, referencia `pedido_id` |
| `entregas` | Ciclo de vida de la entrega | Colección separada, referencias `pedido_id` y `repartidor_id` |

Cada colección tiene un **validador `$jsonSchema`** e índices (`codigo` único, claves de referencia y `actualizado_en`).

A propósito, las dos apps **no usan las mismas convenciones**, como pasaría en una empresa real:

| | Viajes (SQL) | Delivery (MongoDB) |
|---|---|---|
| Fechas | hora local | **UTC** |
| Métodos de pago | `EFECTIVO`, `PAGO_MOVIL` | `cash`, `mobile_payment` |
| Cédula | `V-12345678` | `v-12.345.678`, `12345678`... |
| Ciudad / zona | catálogo | texto libre (`Mcbo`, `tierra negra`) |
| Detalle | — | arreglo embebido |

Más detalle, con ejemplos reales de documentos, en
[documentation/02_bases_datos_operativas.md](documentation/02_bases_datos_operativas.md).

## 5. Diseño del Data Warehouse (modelo dimensional)

### Granularidad de las tablas de hechos

| Tabla de hechos | Una fila representa | Medidas principales |
|---|---|---|
| `dwh.fact_viaje` | **un viaje** solicitado | distancia, duración, espera, tarifa, propina, total, monto pagado, ingreso de la plataforma, calificación, banderas completado/cancelado |
| `dwh.fact_pedido` | **un pedido** de delivery | ítems, subtotal, envío, descuento, propina, total, monto pagado, ingreso de la plataforma, tiempo de entrega, distancia, calificación |
| `dwh.fact_detalle_pedido` | **una línea de producto** dentro de un pedido | cantidad, precio unitario, monto de la línea |

No se mezclan granularidades: el detalle va en su propia tabla para no repetir el envío ni la propina en cada línea.

### Modelo (constelación de estrellas con dimensiones conformadas)

```mermaid
flowchart TB
    F1(["fact_viaje"]):::hecho
    F2(["fact_pedido"]):::hecho
    F3(["fact_detalle_pedido"]):::hecho
    DF["dim_fecha"]:::conf
    DH["dim_hora"]:::conf
    DC["dim_cliente<br/>(integrado)"]:::conf
    DU["dim_ubicacion"]:::conf
    DM["dim_metodo_pago"]:::conf
    DCo["dim_conductor"]
    DV["dim_vehiculo"]
    DT["dim_tarifa"]
    DCm["dim_comercio"]
    DR["dim_repartidor"]
    DP["dim_producto"]
    F1 --- DF & DH & DC & DU & DM & DCo & DV & DT
    F2 --- DF & DH & DC & DU & DM & DCm & DR
    F3 --- DF & DC & DU & DCm & DP
    classDef hecho fill:#fde68a,stroke:#b45309,color:#111
    classDef conf fill:#bfdbfe,stroke:#1d4ed8,color:#111
```

- **Dimensiones compartidas** (azul): `dim_fecha`, `dim_hora`, `dim_cliente`, `dim_ubicacion` y `dim_metodo_pago`.
  Permiten comparar ambos servicios con los mismos criterios.
- **`dim_cliente` integrada**: un cliente que usa las dos apps es **una sola fila**, identificada por su cédula
  normalizada (o por su correo si no registró cédula). `map_cliente_origen` guarda qué cuenta de cada app
  corresponde a cada cliente.
- **`dim_ubicacion` con roles**: origen y destino del viaje, zona de entrega y zona del comercio.
- **Miembro `-1` (Desconocido)** en cada dimensión, para no perder hechos con referencias inválidas.
- **Vista `dwh.vw_actividad_servicios`**: une viajes y pedidos al nivel común "una transacción de servicio" (*drill-across*).
- **Trazabilidad**: `sistema_origen`, `*_id_origen`, `etl_ejecucion_id`, `fecha_carga` y `fecha_actualizacion` en
  cada hecho.

Diagramas completos y justificación en [documentation/03_modelo_dimensional.md](documentation/03_modelo_dimensional.md).

## 6. Funcionamiento del proceso ETL

```mermaid
flowchart LR
    X1["SQL viajes"] --> T
    X2["MongoDB delivery"] --> T
    T["Transformar<br/>• limpiar cédula, teléfono, correo, nombres<br/>• UTC → hora local<br/>• homologar estados, pagos, ciudades y zonas<br/>• aplanar detalles embebidos<br/>• integrar clientes<br/>• validar (rechazos / advertencias)"] --> L["Cargar<br/>dimensiones → hechos<br/>UPSERT · 1 transacción"]
    L --> DW[("Data Warehouse")]
```

1. **Extracción**
   - **SQL**: consultas con `JOIN` y `LEFT JOIN LATERAL` para resumir los pagos de cada viaje.
   - **MongoDB**: lecturas con `find`. Un pedido se vuelve a leer si cambió su documento, su pago o su entrega.
   - Es **incremental**: solo se lee lo que tiene `actualizado_en` posterior a la última marca de agua.
2. **Transformación y limpieza**: normalización de los datos personales, conversión de UTC a hora local, montos a
   `Decimal`, recálculo de subtotales y validaciones.
3. **Homologación**: los códigos distintos de cada app pasan a un vocabulario común (por ejemplo, `cash` y
   `EFECTIVO` → `EFECTIVO`; `entregado` y `completado` → `COMPLETADO`). Las ciudades y zonas escritas libremente
   se asocian al catálogo oficial.
4. **Integración**: los clientes de ambas apps se fusionan con una regla de supervivencia (la app de viajes tiene
   prioridad), las cuentas duplicadas se unifican y todas las zonas comparten `dim_ubicacion`.
5. **Carga**: `INSERT ... ON CONFLICT DO UPDATE ... WHERE IS DISTINCT FROM`. Los registros nuevos se insertan, los
   modificados se actualizan y los idénticos no se tocan. **Nunca se duplican.**
6. **Control**: todo ocurre en una sola transacción (si falla, `ROLLBACK`). Cada ejecución, sus marcas de agua y sus
   incidencias quedan registradas en `etl_control`.

Detalle completo en [documentation/04_proceso_etl.md](documentation/04_proceso_etl.md).

## 7. Estructura del repositorio

```
datawarehouse/
├── databases/
│   ├── sql_travel/schema.sql            # DDL de la BD de viajes (PostgreSQL)
│   ├── mongodb_delivery/schema.json     # Validadores e índices de MongoDB
│   └── data_warehouse/schema.sql        # DDL del Data Warehouse (dimensiones, hechos, vista, control)
├── etl/
│   ├── main.py                          # Punto de entrada del ETL
│   ├── config.py, db.py                 # Configuración (.env) y conexiones
│   ├── extraction/                      # sql_viajes.py, mongo_delivery.py
│   ├── transformation/                  # limpieza, homologación, clientes, viajes, delivery, incidencias
│   └── loading/                         # UPSERT genérico, dimensiones, hechos, bitácora
├── scripts/
│   ├── preparar_proyecto.py             # Un solo comando: estructuras + datos de prueba + ETL
│   ├── init_databases.py                # Crea las estructuras de las 3 bases
│   ├── seed_data.py                     # Genera los datos de prueba
│   ├── catalogos.py                     # Nombres, zonas, comercios y productos para los datos de prueba
│   ├── generate_new_activity.py         # Simula actividad nueva (demostración de la carga incremental)
│   ├── run_queries.py                   # Ejecuta las consultas analíticas
│   └── validate_etl.py                  # Pruebas de reconciliación, idempotencia y atomicidad
├── dashboard/
│   ├── server.py                        # Servidor HTTP + API JSON (sólo biblioteca estándar)
│   ├── consultas.py                     # Consultas del panel sobre el DWH
│   └── static/                          # index.html, styles.css, app.js, charts.js (gráficos SVG)
├── sql/analytical_queries/              # 17 consultas analíticas (.sql)
├── tests/test_transformacion.py         # Pruebas unitarias de limpieza, homologación e integración
├── documentation/                       # Documentación detallada y resultados
├── docker-compose.yml                   # 3 servidores de bases de datos (opción Docker)
├── requirements.txt                     # Dependencias de Python
├── .env.sin_docker.example              # Plantilla para PostgreSQL y MongoDB instalados en el equipo
├── .env.example                         # Plantilla para Docker (copiar a .env)
└── README.md
```

## 8. Requisitos para ejecutar el proyecto

Hay dos formas de tener las bases de datos. Las dos cumplen igual los requisitos del proyecto: PostgreSQL para viajes
y para el DWH, y MongoDB para delivery.

| Opción | Qué instalar | Recomendada para |
|---|---|---|
| **A. Instalación local** | [PostgreSQL 16+](https://www.postgresql.org/download/windows/) y [MongoDB Community 7+](https://www.mongodb.com/try/download/community), con sus instaladores normales | **Windows** (no necesita virtualización ni WSL) |
| **B. Docker** | [Docker Desktop](https://www.docker.com/products/docker-desktop/) | Equipos que ya usan Docker, Linux y macOS |

En ambos casos se necesita además:

| Software | Versión | Para qué |
|---|---|---|
| [Python](https://www.python.org/downloads/) | 3.10 o superior (en Windows, marque *Add python.exe to PATH*) | ETL, scripts y panel web |
| Git | cualquiera | Clonar el repositorio |

## 9. Instalación y configuración

```bash
# 1. Clonar el repositorio
git clone https://github.com/Sleal11/datawarehouse.git
cd datawarehouse

# 2. Instalar las dependencias de Python (opcional: dentro de un entorno virtual)
pip install -r requirements.txt
```

### Opción A: PostgreSQL y MongoDB instalados en el equipo (sin Docker)

1. **PostgreSQL**: ejecute el instalador y acepte las opciones por defecto (puerto **5432**). **Anote la contraseña**
   que elija para el usuario `postgres`. No hace falta instalar Stack Builder.
2. **MongoDB Community Server**: ejecute el instalador `.msi`, elija *Complete* y deje marcada la opción
   *Install MongoD as a Service* (puerto **27017**, sin usuario). MongoDB Compass es opcional.
3. Cree el archivo de configuración a partir de la plantilla para instalación local:

   ```bash
   copy .env.sin_docker.example .env       # Windows (PowerShell)
   cp .env.sin_docker.example .env         # Linux / macOS
   ```

4. Abra `.env` y escriba la contraseña de `postgres` en `VIAJES_DB_PASSWORD` y `DWH_DB_PASSWORD`.

Las dos bases PostgreSQL (`viajes_db` y `datawarehouse`) se crean solas en el mismo servidor, y en ellas se fija la
zona horaria de Venezuela.

### Opción B: Docker

```bash
cp .env.example .env            # en Windows (PowerShell): copy .env.example .env
# cambie las contraseñas de .env y levante los 3 contenedores:
docker compose up -d --wait
```

Usa los puertos **5433** (viajes), **5434** (DWH) y **27018** (MongoDB), para no chocar con instalaciones locales.

### Variables de `.env`

| Variable | Opción A (local) | Opción B (Docker) | Descripción |
|---|---|---|---|
| `VIAJES_DB_HOST/PORT/NAME/USER/PASSWORD` | `localhost`, `5432`, `viajes_db`, `postgres` | `localhost`, `5433`, `viajes_db`, `viajes_admin` | PostgreSQL de viajes |
| `DELIVERY_DB_HOST/PORT/NAME/USER/PASSWORD` | `localhost`, `27017`, `delivery_db`, sin usuario | `localhost`, `27018`, `delivery_db`, `delivery_admin` | MongoDB de delivery |
| `DELIVERY_DB_AUTH_SOURCE` | `admin` | `admin` | Base donde se autentica el usuario de MongoDB |
| `DWH_DB_HOST/PORT/NAME/USER/PASSWORD` | `localhost`, `5432`, `datawarehouse`, `postgres` | `localhost`, `5434`, `datawarehouse`, `dwh_admin` | Data Warehouse |
| `ETL_UTC_OFFSET_HORAS` | `-4` | `-4` | Desfase de la hora local (Venezuela) |
| `ETL_LOG_LEVEL` | `INFO` | `INFO` | Detalle del log |

## 10. Cómo iniciar las bases de datos

**Forma rápida: un solo comando** (sirve para las dos opciones):

```bash
python scripts/preparar_proyecto.py
```

El comando hace todo en orden:
1. Comprueba la conexión con PostgreSQL y MongoDB.
2. Crea bases, tablas, colecciones, validadores e índices.
3. Genera los datos de prueba si las bases están vacías.
4. Ejecuta el ETL.

Tarda menos de 10 segundos y puede repetirse sin duplicar nada. Después sólo falta abrir el panel con
`python dashboard/server.py` (ver la sección 14).

**Paso a paso** (lo mismo que hace el comando anterior):

```bash
# Crear tablas, colecciones, validadores, índices, dimensiones y hechos
python scripts/init_databases.py
```

Salida esperada:

```
[viajes] OK
[delivery] MongoDB - aplicando databases/mongodb_delivery/schema.json
  colección 'clientes' lista (2 índices)
  ...
[dwh] OK

Bases de datos inicializadas correctamente.
```

El script es idempotente, así que puede ejecutarse varias veces. Otras opciones:

```bash
python scripts/init_databases.py --reset           # BORRA y recrea todo
python scripts/init_databases.py --reset --solo dwh  # reinicia solo el Data Warehouse
```

## 11. Cómo generar los datos de prueba

```bash
python scripts/seed_data.py
```

Genera en menos de 5 segundos (con semilla fija, siempre los mismos datos):

| Viajes (PostgreSQL) | | Delivery (MongoDB) | |
|---|---:|---|---:|
| ubicaciones | 23 | comercios | 30 |
| clientes | 160 | productos | 206 |
| conductores / vehículos | 40 / 40 | repartidores | 32 |
| tarifas | 8 | clientes | 148 |
| viajes | 5.472 | pedidos | 4.797 |
| pagos | 4.777 | pagos / entregas | 4.716 / 4.493 |

- Período de 23 meses (ene-2025 a nov-2026) con crecimiento, estacionalidad, horas pico y fines de semana.
- **65 clientes compartidos** entre ambas apps (3 con cuenta duplicada y 2 sin cédula en delivery).
- Datos "sucios" en delivery y 3 anomalías controladas para probar la validación del ETL.
- `python scripts/seed_data.py --reset` vacía las bases operativas y regenera los datos.

## 12. Cómo ejecutar el proceso ETL

```bash
python -m etl.main
```

La primera vez hace una carga **completa** (unos 3 segundos). Las siguientes son **incrementales**: solo procesan
lo nuevo o modificado.

```
=== ETL MoviGo - ejecución #1 (modo COMPLETO) ===
[1/3] EXTRACCIÓN
  [SQL viajes] viajes         5472 filas extraídas
  [Mongo delivery] pedidos        4797 documentos extraídos
[2/3] TRANSFORMACIÓN Y HOMOLOGACIÓN
  RECHAZO MONGO_DELIVERY/pedidos 67b130659d91833313bcf1c5: Importe negativo (total=-3.57)
[3/3] CARGA EN EL DATA WAREHOUSE
  dim_cliente            insertadas:    240  actualizadas:      0
  fact_viaje             insertadas:   5472  actualizadas:      0
  fact_pedido            insertadas:   4796  actualizadas:      0
  fact_detalle_pedido    insertadas:   9762  actualizadas:      0
=== ETL #1 finalizado con ÉXITO: 1 rechazos, 2 advertencias, 2.8 s ===
```

Para demostrar la **carga incremental** y que **no hay duplicados**:

```bash
python -m etl.main                         # sin cambios en el origen: 0 insertadas, 0 actualizadas
python scripts/generate_new_activity.py    # nuevos viajes y pedidos, actualizaciones, cliente nuevo
python -m etl.main                         # carga solo lo nuevo o modificado
python -m etl.main --completo              # reprocesa todo: igualmente 0 duplicados
```

El log de cada ejecución se guarda en `logs/etl_AAAAMMDD.log` y en la tabla `etl_control.etl_ejecucion`.

## 13. Cómo realizar las consultas analíticas

Las consultas están en [`sql/analytical_queries/`](sql/analytical_queries). Se pueden ejecutar con el script:

```bash
python scripts/run_queries.py --listar        # ver las consultas disponibles
python scripts/run_queries.py                 # ejecutarlas todas
python scripts/run_queries.py 01 07 08        # ejecutar algunas
python scripts/run_queries.py --markdown      # salida en tablas Markdown
```

También se pueden ejecutar desde cualquier cliente SQL (pgAdmin, que se instala junto con PostgreSQL, DBeaver o
VS Code) conectado a la base `datawarehouse`: puerto `5432` en la instalación local o `5434` con Docker. Con Docker
también sirve `psql` dentro del contenedor (use el usuario definido en `DWH_DB_USER`):

```bash
docker exec -i movigo_dwh_db psql -U dwh_admin -d datawarehouse < sql/analytical_queries/01_resumen_general.sql
```

| # | Pregunta de negocio |
|---|---|
| 01 | ¿Cuántos viajes y pedidos se realizaron y cuánto ingreso generó cada servicio? |
| 02 | Ingresos por servicio, año y trimestre |
| 03 | Distribución de ingresos entre viajes y delivery |
| 04 | ¿Qué días de la semana tienen mayor actividad? |
| 05 | ¿Qué meses tienen mayor actividad? |
| 06 | Demanda por hora y franja horaria |
| 07 | Zonas con más viajes y entregas |
| 08 | Clientes que más usan los servicios (sumando ambas apps) |
| 09 | Clientes de ambos servicios frente a los de un solo servicio |
| 10 | Tendencia mensual: crecimiento, promedio móvil y acumulado |
| 11 | Métodos de pago por servicio |
| 12 | Productos más vendidos |
| 13 | Desempeño de los comercios |
| 14 | Desempeño de los conductores |
| 15 | Categorías de viaje (Moto, Económico, Confort, XL) |
| 16 | Trazabilidad de las ejecuciones del ETL |
| 17 | Incidencias de calidad de datos |

Algunos resultados reales (estado actual del DWH, después de las pruebas de carga incremental):

| Servicio | Solicitudes | Completados | % cancelación | Ingresos cobrados (USD) | Ingreso plataforma (USD) |
|---|---:|---:|---:|---:|---:|
| Delivery | 4.840 | 4.284 | 11,45 | 99.563,73 | 27.392,39 |
| Viajes | 5.527 | 4.760 | 13,84 | 35.499,97 | 7.006,85 |
| **Total empresa** | **10.367** | **9.044** | **12,72** | **135.063,70** | **34.399,24** |

| Tipo de cliente | Clientes | Gasto promedio por cliente (USD) | % de los ingresos |
|---|---:|---:|---:|
| Ambos servicios | 70 | 796,11 | 41,28 |
| Solo delivery | 85 | 693,24 | 43,64 |
| Solo viajes | 90 | 226,25 | 15,08 |

Los clientes que usan **ambos servicios** son el 29 % de los clientes y generan el 41 % de los ingresos. Esa
conclusión solo es posible gracias a la integración de clientes en el DWH. Todos los resultados están en
[documentation/06_resultados_consultas.md](documentation/06_resultados_consultas.md).

## 14. Panel web de análisis

Interfaz web moderna sobre el Data Warehouse. Todas las cifras se leen del DWH en el momento; no hay datos fijos
en la página. No requiere instalar nada adicional (usa la biblioteca estándar de Python y las mismas conexiones
del ETL).

```bash
python dashboard/server.py
```

Luego abra **http://127.0.0.1:8000** en el navegador. Puerto o interfaz distintos:
`python dashboard/server.py --port 8080` (o las variables `DASHBOARD_HOST` / `DASHBOARD_PORT` en `.env`).

![Panel web de MoviGo](documentation/img/panel_resumen.png)

| Sección | Contenido |
|---|---|
| **Resumen** | Monto cobrado y su reparto entre servicios, KPI, tendencia mensual, día de la semana, hora del día, zonas y métodos de pago (vista `dwh.vw_actividad_servicios`) |
| **Clientes** | Resultado de la integración (cuentas → clientes únicos), segmentos «ambos servicios / solo viajes / solo delivery» y clientes con mayor gasto |
| **Delivery** | KPI de pedidos, categorías de comercio, comercios y productos más vendidos (`fact_pedido`, `fact_detalle_pedido`) |
| **Viajes** | KPI de viajes, categorías de tarifa, rutas más frecuentes y conductores (`fact_viaje`) |
| **ETL y calidad** | Bitácora de ejecuciones, marcas de agua, filas por tabla e incidencias; botones para **simular actividad** y **ejecutar el ETL** desde la interfaz |

Características: filtros por año, servicio y ciudad (se conservan en la URL), tema claro/oscuro, tooltips,
vista de tabla en cada gráfico, navegación con teclado y diseño adaptable a móviles. Detalles en
[documentation/07_panel_web.md](documentation/07_panel_web.md).

> El servidor escucha sólo en `127.0.0.1` por defecto: los botones de la sección ETL escriben en las bases
> operativas y en el DWH, por lo que el panel está pensado para uso local.

## 15. Pruebas y verificación

```bash
# Pruebas unitarias de las reglas de transformación (no requieren bases de datos)
python -m unittest discover -s tests -v

# Pruebas de punta a punta contra las bases reales
python scripts/validate_etl.py                  # reconciliación, duplicados, idempotencia, atomicidad
python scripts/validate_etl.py --con-actividad  # además: actividad nueva + carga incremental
```

`validate_etl.py` verifica, entre otras cosas, que:
- los conteos y las sumas de dinero del origen coincidan con los del DWH;
- las cuentas de ambas apps se integren en clientes únicos (con los datos iniciales, 308 cuentas → 240 clientes,
  65 de ambos servicios; en el estado actual, 318 cuentas → 245 clientes, 70 de ambos servicios);
- la hora de cada pedido se haya convertido de UTC a hora local;
- no existan duplicados;
- repetir el ETL no cambie nada;
- una falla a mitad de la carga no deje datos parciales.

Resultado: **34 de 34 pruebas superadas** (ver [documentation/05_pruebas_y_resultados.md](documentation/05_pruebas_y_resultados.md)).

## 16. Guion de demostración

Secuencia completa desde cero, de unos 2 minutos:

```bash
python scripts/init_databases.py         #    (con Docker, antes: docker compose up -d --wait)
python scripts/seed_data.py
python -m etl.main                       # 1) carga completa
python scripts/run_queries.py 01 08 09   # 2) resultados analíticos
python -m etl.main                       # 3) sin duplicados: 0 insertadas / 0 actualizadas
python scripts/generate_new_activity.py  # 4) actividad nueva en ambas apps
python -m etl.main                       # 5) carga incremental
python scripts/run_queries.py 16 17      # 6) trazabilidad y calidad de datos
python scripts/validate_etl.py           # 7) pruebas automáticas
python dashboard/server.py               # 8) panel web en http://127.0.0.1:8000
```

Para empezar de nuevo desde cero:

```bash
python scripts/init_databases.py --reset
python scripts/seed_data.py
python -m etl.main
```

Con Docker, para apagar los contenedores (`-v` borra también los datos):

```bash
docker compose down        # conserva los datos
docker compose down -v     # elimina también los volúmenes
```

## 17. Solución de problemas

| Problema | Solución |
|---|---|
| `Falta la variable de entorno ...` | No existe `.env`: ejecute `cp .env.example .env`. |
| `connection refused` / `ServerSelectionTimeoutError` | El servidor no está activo. Instalación local: abra *Servicios* de Windows (`services.msc`) e inicie `postgresql-x64-16` o `MongoDB`. Docker: `docker compose up -d --wait`. |
| `docker : El término 'docker' no se reconoce...` o el instalador de Docker pide *Virtual Machine Platform* | Use la **opción A** (PostgreSQL y MongoDB instalados en el equipo); no requiere Docker. |
| `python : El término 'python' no se reconoce...` | Reinstale Python marcando *Add python.exe to PATH*, o use `py` en lugar de `python`. |
| `port is already allocated` | Otro programa usa el puerto: cambie `VIAJES_DB_PORT`, `DWH_DB_PORT` o `DELIVERY_DB_PORT` en `.env`. |
| `password authentication failed` | Instalación local: la contraseña de `.env` no es la del usuario `postgres`. Docker: cambió las contraseñas de `.env` después de crear los contenedores (`docker compose down -v` y vuelva a empezar). |
| `Las bases operativas ya tienen datos` | Use `python scripts/seed_data.py --reset`. |
| Datos del DWH que ya no existen en el origen (tras `seed_data.py --reset`) | `python scripts/init_databases.py --reset --solo dwh` y vuelva a ejecutar el ETL. |
| El panel muestra «Failed to fetch» o «No hay conexión con el servidor del panel» | Se abrió `index.html` directamente o con la vista previa del editor. Ejecute `python dashboard/server.py` desde la raíz del proyecto y abra http://127.0.0.1:8000. |
| El panel muestra «No se pudo conectar al Data Warehouse» | Inicie PostgreSQL (servicio de Windows o `docker compose up -d --wait`) y recargue la página. |
| `Address already in use` al iniciar el panel | Use otro puerto: `python dashboard/server.py --port 8080`. |

---

Proyecto académico. La empresa MoviGo, sus clientes, conductores y comercios son **ficticios**; todos los datos son
generados.
