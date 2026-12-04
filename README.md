# MoviGo · Data Warehouse

Proyecto final de **Base de Datos II**.

MoviGo es una empresa con dos aplicaciones:

- **Viajes**: base operativa en **PostgreSQL**.
- **Delivery**: base operativa en **MongoDB**.

Un proceso **ETL en Python** extrae los datos de las dos aplicaciones, los limpia, homologa e integra, y los carga
en un **Data Warehouse en PostgreSQL** con modelo dimensional. El proyecto incluye además consultas analíticas y
un panel web para explorar los resultados.

## Tecnologías

| Componente | Tecnología |
|---|---|
| Base operativa de viajes | PostgreSQL |
| Base operativa de delivery | MongoDB |
| Data Warehouse | PostgreSQL |
| ETL, scripts y servidor del panel | Python 3.10+ (`psycopg2`, `pymongo`, `python-dotenv`) |
| Panel web | HTML, CSS y JavaScript |

## Estructura

```
├── databases/
│   ├── sql_travel/schema.sql
│   ├── mongodb_delivery/schema.json
│   └── data_warehouse/schema.sql
├── etl/
│   ├── main.py
│   ├── config.py
│   ├── db.py
│   ├── extraction/
│   ├── transformation/
│   └── loading/
├── scripts/
│   ├── preparar_proyecto.py
│   ├── init_databases.py
│   ├── seed_data.py
│   ├── generate_new_activity.py
│   ├── run_queries.py
│   └── validate_etl.py
├── dashboard/
│   ├── server.py
│   ├── consultas.py
│   └── static/
├── sql/analytical_queries/
├── tests/
├── requirements.txt
└── .env.example
```

## Requisitos

- [Python 3.10 o superior](https://www.python.org/downloads/). En Windows, marque *Add python.exe to PATH* al
  instalarlo.
- [PostgreSQL 16 o superior](https://www.postgresql.org/download/). Debe conocer la contraseña del usuario
  `postgres`.
- [MongoDB Community Server 7 o superior](https://www.mongodb.com/try/download/community), instalado como
  servicio.
- Git.

Antes de continuar, los servicios de PostgreSQL y MongoDB deben estar en ejecución.

## Instalación

**1. Clonar el repositorio**

```bash
git clone https://github.com/Sleal11/proyecto-bd2.git
cd proyecto-bd2
```

**2. Instalar las dependencias**

```bash
pip install -r requirements.txt
```

**3. Crear el archivo de configuración**

En Windows (PowerShell):

```powershell
copy .env.example .env
```

En Linux o macOS:

```bash
cp .env.example .env
```

Abra `.env` y escriba la contraseña del usuario `postgres` en `VIAJES_DB_PASSWORD` y `DWH_DB_PASSWORD`.

## Ejecución

**1. Preparar las bases de datos y cargar el Data Warehouse**

```bash
python scripts/preparar_proyecto.py
```

Este comando hace cuatro cosas:

1. Comprueba la conexión con PostgreSQL y MongoDB.
2. Crea las bases `viajes_db`, `delivery_db` y `datawarehouse` con sus tablas, colecciones e índices.
3. Genera los datos de prueba.
4. Ejecuta el ETL.

Puede ejecutarse más de una vez sin duplicar información.

**2. Abrir el panel web**

```bash
python dashboard/server.py
```

Luego abra <http://127.0.0.1:8000> en el navegador. Para detener el servidor, presione `Ctrl + C`.

## Comandos

| Acción | Comando |
|---|---|
| Crear solo las estructuras de las bases | `python scripts/init_databases.py` |
| Generar los datos de prueba | `python scripts/seed_data.py` |
| Regenerar los datos de prueba desde cero | `python scripts/seed_data.py --reset` |
| Ejecutar el ETL incremental | `python -m etl.main` |
| Ejecutar el ETL completo | `python -m etl.main --completo` |
| Simular actividad nueva en las aplicaciones | `python scripts/generate_new_activity.py` |
| Listar las consultas analíticas | `python scripts/run_queries.py --listar` |
| Ejecutar todas las consultas analíticas | `python scripts/run_queries.py` |
| Ejecutar consultas específicas | `python scripts/run_queries.py 01 08 10` |
| Validar el ETL | `python scripts/validate_etl.py --con-actividad` |
| Ejecutar las pruebas unitarias | `python -m unittest discover -s tests -v` |

Las consultas analíticas también pueden abrirse directamente en pgAdmin, conectado a la base `datawarehouse`.
Se encuentran en `sql/analytical_queries/`.

## Carga incremental

1. `python scripts/generate_new_activity.py` inserta viajes, pedidos y clientes nuevos.
2. `python -m etl.main` carga solo los registros posteriores a la última ejecución.
3. Si se ejecuta el ETL otra vez sin actividad nueva, no inserta ni actualiza filas.

Los mismos pasos están disponibles en el panel web, en la sección **ETL y calidad**.

## Solución de problemas

| Problema | Solución |
|---|---|
| `Falta la variable de entorno ...` | No existe el archivo `.env`. Créelo a partir de `.env.example`. |
| `No se pudo conectar a PostgreSQL` o `password authentication failed` | La contraseña del archivo `.env` no coincide con la del usuario `postgres`, o el servicio está detenido. |
| `No se pudo conectar a MongoDB` | Inicie el servicio `MongoDB` desde *Servicios* de Windows (`services.msc`). |
| `python` no se reconoce como comando | Reinstale Python marcando *Add python.exe to PATH*, o use `py` en lugar de `python`. |
| El panel muestra «No hay conexión con el servidor del panel» | Ejecute `python dashboard/server.py` desde la raíz del proyecto y abra <http://127.0.0.1:8000>. |
| `Address already in use` al iniciar el panel | Use otro puerto: `python dashboard/server.py --port 8080`. |
