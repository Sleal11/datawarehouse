# 1. Análisis y arquitectura

## 1.1 Análisis del repositorio inicial

Al comenzar, el repositorio solo tenía un commit inicial con un `README.md` de una línea
(`# datawarehouse`). No había código, esquemas ni tecnologías previas que conservar, así que
todo el proyecto se construyó desde cero y se reescribió el README.

## 1.2 Contexto de negocio

**MoviGo** es una empresa ficticia (similar a Yummy) que opera en Venezuela (Maracaibo, San Francisco y
Caracas) con dos aplicaciones móviles. Cada una tiene su propio equipo y su propia base de datos:

| Aplicación | Qué hace | Base operativa |
|---|---|---|
| **MoviGo Viajes** | Solicitar viajes en moto, económico, confort o XL | PostgreSQL (relacional, SQL) |
| **MoviGo Delivery** | Pedir comida, farmacia, supermercado y licores | MongoDB (documental, NoSQL) |

Las dos bases son **independientes**: tienen diseños, convenciones y calidad de datos distintos. Gerencia necesita
analizar la empresa completa (por ejemplo, cuánto gasta en total un mismo cliente en ambos servicios), y eso
solo es posible con un **Data Warehouse** que integre ambas fuentes.

## 1.3 Decisiones tecnológicas

| Componente | Tecnología | Justificación |
|---|---|---|
| BD de viajes | **PostgreSQL 16** | Motor relacional estándar, con restricciones (`CHECK`, `FOREIGN KEY`, `UNIQUE`) y triggers para auditoría. |
| BD de delivery | **MongoDB 7** | Base documental. Permite modelar el pedido con sus detalles embebidos y validar con `$jsonSchema`. |
| Data Warehouse | **PostgreSQL 16** (servidor aparte) | Funciones analíticas (`ROLLUP`, `GROUPING SETS`, funciones de ventana), `ON CONFLICT` para UPSERT y vistas. No requiere licencias. |
| ETL | **Python 3** + `psycopg2` + `pymongo` + `python-dotenv` | Script sencillo y legible, sin frameworks. Solo tres dependencias. |
| Infraestructura | **Instalación local** o **Docker Compose** | Los servidores pueden instalarse directamente (opción más simple en Windows) o levantarse con un comando en contenedores. El código es el mismo: sólo cambia el archivo `.env`. |
| Configuración | Archivo **`.env`** | Credenciales fuera del código (`.env.example` como plantilla; `.env` está en `.gitignore`). |

**Alternativas descartadas, por simplicidad:**
- Herramientas ETL visuales (Pentaho, SSIS, Airflow): agregan instalación y complejidad, y el ETL quedaría oculto en
  configuraciones en lugar de en código revisable.
- ORMs (SQLAlchemy) o frameworks web: no aportan valor al objetivo académico.
- Un único servidor PostgreSQL para viajes y DWH: se separaron para respetar que cada aplicación tenga su base independiente.

## 1.4 Arquitectura del sistema

```mermaid
flowchart LR
    subgraph OLTP["Bases operativas (independientes)"]
        A[("PostgreSQL<br/>viajes_db<br/>:5433")]
        B[("MongoDB<br/>delivery_db<br/>:27018")]
    end

    subgraph ETL["Proceso ETL (Python)  ·  python -m etl.main"]
        E1["1. Extracción<br/>SQL + MongoDB<br/>(marcas de agua)"]
        E2["2. Transformación<br/>limpieza · homologación<br/>integración de clientes"]
        E3["3. Carga<br/>UPSERT idempotente<br/>una sola transacción"]
        E1 --> E2 --> E3
    end

    subgraph DW["Data Warehouse (PostgreSQL :5434)"]
        D1["Esquema dwh<br/>dimensiones + hechos<br/>vista consolidada"]
        D2["Esquema etl_control<br/>ejecuciones · marcas de agua<br/>rechazos"]
    end

    A -- psycopg2 --> E1
    B -- pymongo --> E1
    E3 --> D1
    E3 --> D2
    D1 --> Q["Consultas analíticas<br/>sql/analytical_queries<br/>scripts/run_queries.py"]
```

### Flujo de trabajo de punta a punta

```mermaid
sequenceDiagram
    participant U as Usuario
    participant S as scripts/
    participant V as PostgreSQL viajes
    participant M as MongoDB delivery
    participant E as ETL (etl/main.py)
    participant W as Data Warehouse

    Note over U,S: PostgreSQL y MongoDB en ejecución (instalados o con Docker)
    U->>S: init_databases.py
    S->>V: crea tablas, restricciones y triggers
    S->>M: crea colecciones, validadores e índices
    S->>W: crea dimensiones, hechos, vista y control
    U->>S: seed_data.py
    S->>V: ~5.500 viajes + pagos
    S->>M: ~4.800 pedidos + pagos + entregas
    U->>E: python -m etl.main
    E->>W: registra ejecución (EN_CURSO)
    E->>V: SELECT ... WHERE actualizado_en > marca
    E->>M: find({actualizado_en: {$gt: marca}})
    E->>E: limpia, homologa, integra
    E->>W: UPSERT dimensiones → UPSERT hechos → COMMIT
    E->>W: ejecución EXITOSO + nuevas marcas de agua
    U->>S: run_queries.py / validate_etl.py
    S->>W: consultas analíticas y pruebas
```

## 1.5 Cómo se cumplen los requisitos

| Requisito del profesor | Cómo se cumple | Dónde |
|---|---|---|
| **R1** Data Warehouse con modelo dimensional | Modelo de varias estrellas (constelación) con 3 tablas de hechos de granularidad definida, 11 dimensiones (5 compartidas), miembros "desconocido", vista *drill-across* y columnas de trazabilidad | `databases/data_warehouse/schema.sql`, [03_modelo_dimensional.md](03_modelo_dimensional.md) |
| **R2** BD operativa SQL de viajes | 7 tablas normalizadas con PK, FK, `CHECK`, `UNIQUE`, índices y triggers de auditoría | `databases/sql_travel/schema.sql` |
| **R2** BD operativa MongoDB de delivery | 7 colecciones con validadores `$jsonSchema`, índices, documentos embebidos y referencias | `databases/mongodb_delivery/schema.json` |
| **R2** Datos de prueba realistas | Generador determinista: 23 meses, estacionalidad, 3 ciudades, 65 clientes compartidos y datos "sucios" intencionales | `scripts/seed_data.py` |
| **R3** ETL automático | Un solo comando, sin intervención manual; extracción incremental, limpieza, homologación, integración, UPSERT idempotente y transaccional | `etl/` |
| **R3** Sin duplicados al repetir | `ON CONFLICT ... DO UPDATE ... WHERE IS DISTINCT FROM` sobre claves naturales; validado con pruebas | `etl/loading/comun.py`, `scripts/validate_etl.py` |
