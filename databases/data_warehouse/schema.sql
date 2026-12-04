-- =====================================================================
--  MoviGo - DATA WAREHOUSE (PostgreSQL)
--  Modelo dimensional (esquema estrella / constelación de hechos).
--
--  Esquemas:
--    dwh         -> dimensiones, hechos y vistas analíticas
--    etl_control -> bitácora de ejecuciones, marcas de agua y rechazos
--
--  Convenciones:
--    *_key        clave sustituta (surrogate key) generada por el DWH
--    *_id_origen  clave natural del sistema operativo (trazabilidad)
--    key = -1     miembro "Desconocido / No aplica" de cada dimensión
--
--  Script idempotente: puede ejecutarse varias veces sin error.
-- =====================================================================

CREATE SCHEMA IF NOT EXISTS dwh;
CREATE SCHEMA IF NOT EXISTS etl_control;

-- =====================================================================
--  CONTROL DEL ETL
-- =====================================================================
CREATE TABLE IF NOT EXISTS etl_control.etl_ejecucion (
    ejecucion_id     BIGSERIAL PRIMARY KEY,
    inicio           TIMESTAMPTZ NOT NULL DEFAULT now(),
    fin              TIMESTAMPTZ,
    modo             VARCHAR(15) NOT NULL CHECK (modo IN ('COMPLETO', 'INCREMENTAL')),
    estado           VARCHAR(15) NOT NULL DEFAULT 'EN_CURSO'
                     CHECK (estado IN ('EN_CURSO', 'EXITOSO', 'FALLIDO')),
    filas_extraidas  JSONB,
    filas_cargadas   JSONB,
    mensaje          TEXT
);

-- Marca de agua por entidad de origen: última fecha "actualizado_en" procesada.
CREATE TABLE IF NOT EXISTS etl_control.etl_marca_agua (
    entidad          VARCHAR(60) PRIMARY KEY,      -- p. ej. 'viajes.viajes', 'delivery.pedidos'
    ultima_marca     TIMESTAMP   NOT NULL,
    ejecucion_id     BIGINT REFERENCES etl_control.etl_ejecucion(ejecucion_id),
    actualizado_en   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Registros rechazados o cargados con advertencias durante la transformación.
CREATE TABLE IF NOT EXISTS etl_control.etl_rechazo (
    rechazo_id       BIGSERIAL PRIMARY KEY,
    ejecucion_id     BIGINT REFERENCES etl_control.etl_ejecucion(ejecucion_id),
    tipo             VARCHAR(12) NOT NULL CHECK (tipo IN ('RECHAZO', 'ADVERTENCIA')),
    sistema_origen   VARCHAR(20) NOT NULL,
    entidad          VARCHAR(40) NOT NULL,
    id_origen        VARCHAR(40),
    motivo           TEXT        NOT NULL,
    registro         JSONB,
    fecha            TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- =====================================================================
--  DIMENSIONES COMPARTIDAS (conformadas)
-- =====================================================================

-- ---------------------------------------------------------------------
-- DIM_FECHA: un registro por día calendario. Clave inteligente AAAAMMDD.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dwh.dim_fecha (
    fecha_key        INT PRIMARY KEY,               -- 20250131
    fecha            DATE        NOT NULL UNIQUE,
    dia              SMALLINT    NOT NULL,
    dia_semana       SMALLINT    NOT NULL,          -- 1 = lunes ... 7 = domingo (ISO)
    nombre_dia       VARCHAR(10) NOT NULL,
    es_fin_semana    BOOLEAN     NOT NULL,
    semana_anio      SMALLINT    NOT NULL,
    mes              SMALLINT    NOT NULL,
    nombre_mes       VARCHAR(12) NOT NULL,
    anio_mes         CHAR(7)     NOT NULL,          -- '2025-01'
    trimestre        SMALLINT    NOT NULL,
    semestre         SMALLINT    NOT NULL,
    anio             SMALLINT    NOT NULL
);

-- Puebla dim_fecha para un rango de fechas (idempotente).
CREATE OR REPLACE FUNCTION dwh.poblar_dim_fecha(p_desde DATE, p_hasta DATE)
RETURNS INT AS $$
DECLARE
    v_filas INT;
BEGIN
    INSERT INTO dwh.dim_fecha (fecha_key, fecha, dia, dia_semana, nombre_dia, es_fin_semana,
                               semana_anio, mes, nombre_mes, anio_mes, trimestre, semestre, anio)
    SELECT  TO_CHAR(d, 'YYYYMMDD')::INT,
            d,
            EXTRACT(DAY FROM d),
            EXTRACT(ISODOW FROM d),
            (ARRAY['Lunes','Martes','Miércoles','Jueves','Viernes','Sábado','Domingo'])[EXTRACT(ISODOW FROM d)],
            EXTRACT(ISODOW FROM d) IN (6, 7),
            EXTRACT(WEEK FROM d),
            EXTRACT(MONTH FROM d),
            (ARRAY['Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto',
                   'Septiembre','Octubre','Noviembre','Diciembre'])[EXTRACT(MONTH FROM d)],
            TO_CHAR(d, 'YYYY-MM'),
            EXTRACT(QUARTER FROM d),
            CASE WHEN EXTRACT(MONTH FROM d) <= 6 THEN 1 ELSE 2 END,
            EXTRACT(YEAR FROM d)
    FROM generate_series(p_desde, p_hasta, INTERVAL '1 day') AS g(d)
    ON CONFLICT (fecha_key) DO NOTHING;
    GET DIAGNOSTICS v_filas = ROW_COUNT;
    RETURN v_filas;
END;
$$ LANGUAGE plpgsql;

-- Rango inicial; el ETL lo amplía automáticamente si llegan fechas fuera de él.
SELECT dwh.poblar_dim_fecha(DATE '2024-01-01', DATE '2027-12-31');

-- Miembro desconocido
INSERT INTO dwh.dim_fecha VALUES (-1, DATE '1900-01-01', 0, 0, 'N/D', FALSE, 0, 0, 'N/D', 'N/D', 0, 0, 0)
ON CONFLICT (fecha_key) DO NOTHING;

-- ---------------------------------------------------------------------
-- DIM_HORA: 24 horas del día con franja horaria.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dwh.dim_hora (
    hora_key         SMALLINT PRIMARY KEY,          -- 0..23
    hora_texto       CHAR(5)     NOT NULL,          -- '13:00'
    franja_horaria   VARCHAR(15) NOT NULL,          -- Madrugada, Mañana, Mediodía, Tarde, Noche
    es_hora_pico     BOOLEAN     NOT NULL
);

INSERT INTO dwh.dim_hora (hora_key, hora_texto, franja_horaria, es_hora_pico)
SELECT h,
       LPAD(h::TEXT, 2, '0') || ':00',
       CASE WHEN h BETWEEN 0 AND 5   THEN 'Madrugada'
            WHEN h BETWEEN 6 AND 11  THEN 'Mañana'
            WHEN h BETWEEN 12 AND 14 THEN 'Mediodía'
            WHEN h BETWEEN 15 AND 18 THEN 'Tarde'
            ELSE 'Noche' END,
       h IN (7, 8, 12, 13, 17, 18, 19, 20)
FROM generate_series(0, 23) AS h
ON CONFLICT (hora_key) DO NOTHING;

INSERT INTO dwh.dim_hora VALUES (-1, 'N/D', 'N/D', FALSE) ON CONFLICT (hora_key) DO NOTHING;

-- ---------------------------------------------------------------------
-- DIM_UBICACION: ciudad / zona homologadas de ambos servicios.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dwh.dim_ubicacion (
    ubicacion_key    SERIAL PRIMARY KEY,
    ciudad           VARCHAR(60) NOT NULL,
    zona             VARCHAR(80) NOT NULL,
    estado           VARCHAR(60) NOT NULL,
    pais             VARCHAR(40) NOT NULL DEFAULT 'Venezuela',
    latitud          NUMERIC(9,6),
    longitud         NUMERIC(9,6),
    fuente           VARCHAR(30) NOT NULL,          -- sistema que la reportó primero
    fecha_carga      TIMESTAMPTZ NOT NULL DEFAULT now(),
    fecha_actualizacion TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_dim_ubicacion UNIQUE (ciudad, zona)
);
INSERT INTO dwh.dim_ubicacion (ubicacion_key, ciudad, zona, estado, pais, fuente)
VALUES (-1, 'Desconocida', 'Desconocida', 'Desconocido', 'N/D', 'SISTEMA')
ON CONFLICT (ubicacion_key) DO NOTHING;

-- ---------------------------------------------------------------------
-- DIM_CLIENTE: cliente INTEGRADO de ambas aplicaciones.
-- La clave de integración es la cédula normalizada (o el correo si no hay cédula).
-- SCD tipo 1 (se sobrescriben los atributos con el valor más reciente,
-- dando prioridad a la app de viajes, cuyos datos son más confiables).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dwh.dim_cliente (
    cliente_key          SERIAL PRIMARY KEY,
    clave_integracion    VARCHAR(140) NOT NULL UNIQUE,
    cedula               VARCHAR(15),
    nombre_completo      VARCHAR(140) NOT NULL,
    email                VARCHAR(140),
    telefono             VARCHAR(20),
    fecha_nacimiento     DATE,
    ciudad_residencia    VARCHAR(60),
    zona_residencia      VARCHAR(80),
    fecha_registro       DATE,                     -- primera alta en cualquiera de las apps
    es_cliente_viajes    BOOLEAN NOT NULL DEFAULT FALSE,
    es_cliente_delivery  BOOLEAN NOT NULL DEFAULT FALSE,
    tipo_cliente         VARCHAR(20) GENERATED ALWAYS AS (
                            CASE WHEN es_cliente_viajes AND es_cliente_delivery THEN 'Ambos servicios'
                                 WHEN es_cliente_viajes   THEN 'Solo viajes'
                                 WHEN es_cliente_delivery THEN 'Solo delivery'
                                 ELSE 'N/D' END) STORED,
    fuente_principal     VARCHAR(20) NOT NULL,     -- VIAJES o DELIVERY
    fecha_carga          TIMESTAMPTZ NOT NULL DEFAULT now(),
    fecha_actualizacion  TIMESTAMPTZ NOT NULL DEFAULT now()
);
INSERT INTO dwh.dim_cliente (cliente_key, clave_integracion, nombre_completo, fuente_principal)
VALUES (-1, 'DESCONOCIDO', 'Cliente desconocido', 'SISTEMA')
ON CONFLICT (cliente_key) DO NOTHING;

-- Mapa de trazabilidad: qué ID de cada sistema origen corresponde a cada cliente integrado.
-- Un cliente puede tener varias cuentas en un mismo sistema (cuentas duplicadas).
CREATE TABLE IF NOT EXISTS dwh.map_cliente_origen (
    sistema_origen   VARCHAR(20) NOT NULL,          -- SQL_VIAJES / MONGO_DELIVERY
    id_origen        VARCHAR(40) NOT NULL,
    cliente_key      INT NOT NULL REFERENCES dwh.dim_cliente(cliente_key),
    fecha_carga      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (sistema_origen, id_origen)
);

-- ---------------------------------------------------------------------
-- DIM_METODO_PAGO: catálogo homologado de métodos de pago.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dwh.dim_metodo_pago (
    metodo_pago_key  SMALLINT PRIMARY KEY,
    codigo           VARCHAR(20) NOT NULL UNIQUE,
    descripcion      VARCHAR(40) NOT NULL,
    tipo             VARCHAR(15) NOT NULL           -- Efectivo / Electrónico
);
INSERT INTO dwh.dim_metodo_pago VALUES
    (-1, 'SIN_PAGO',        'Sin pago registrado', 'N/D'),
    ( 1, 'EFECTIVO',        'Efectivo',            'Efectivo'),
    ( 2, 'TARJETA_CREDITO', 'Tarjeta de crédito',  'Electrónico'),
    ( 3, 'TARJETA_DEBITO',  'Tarjeta de débito',   'Electrónico'),
    ( 4, 'PAGO_MOVIL',      'Pago móvil',          'Electrónico'),
    ( 5, 'BILLETERA',       'Billetera digital',   'Electrónico')
ON CONFLICT (metodo_pago_key) DO NOTHING;

-- =====================================================================
--  DIMENSIONES DEL PROCESO VIAJES
-- =====================================================================
CREATE TABLE IF NOT EXISTS dwh.dim_conductor (
    conductor_key          SERIAL PRIMARY KEY,
    conductor_id_origen    VARCHAR(40) NOT NULL UNIQUE,
    cedula                 VARCHAR(15),
    nombre_completo        VARCHAR(140) NOT NULL,
    licencia               VARCHAR(20),
    fecha_ingreso          DATE,
    calificacion_promedio  NUMERIC(3,2),
    estado                 VARCHAR(15),
    fecha_carga            TIMESTAMPTZ NOT NULL DEFAULT now(),
    fecha_actualizacion    TIMESTAMPTZ NOT NULL DEFAULT now()
);
INSERT INTO dwh.dim_conductor (conductor_key, conductor_id_origen, nombre_completo)
VALUES (-1, 'N/A', 'Sin conductor asignado') ON CONFLICT (conductor_key) DO NOTHING;

CREATE TABLE IF NOT EXISTS dwh.dim_vehiculo (
    vehiculo_key         SERIAL PRIMARY KEY,
    vehiculo_id_origen   VARCHAR(40) NOT NULL UNIQUE,
    placa                VARCHAR(10),
    marca                VARCHAR(30),
    modelo               VARCHAR(30),
    anio                 SMALLINT,
    color                VARCHAR(20),
    tipo_vehiculo        VARCHAR(10),
    fecha_carga          TIMESTAMPTZ NOT NULL DEFAULT now(),
    fecha_actualizacion  TIMESTAMPTZ NOT NULL DEFAULT now()
);
INSERT INTO dwh.dim_vehiculo (vehiculo_key, vehiculo_id_origen, placa, marca, modelo, tipo_vehiculo)
VALUES (-1, 'N/A', 'N/A', 'N/A', 'N/A', 'N/A') ON CONFLICT (vehiculo_key) DO NOTHING;

CREATE TABLE IF NOT EXISTS dwh.dim_tarifa (
    tarifa_key           SERIAL PRIMARY KEY,
    tarifa_id_origen     VARCHAR(40) NOT NULL UNIQUE,
    categoria            VARCHAR(20) NOT NULL,
    tarifa_base          NUMERIC(8,2),
    precio_km            NUMERIC(8,2),
    precio_minuto        NUMERIC(8,2),
    tarifa_minima        NUMERIC(8,2),
    comision_pct         NUMERIC(5,2),
    vigente_desde        DATE,
    vigente_hasta        DATE,
    fecha_carga          TIMESTAMPTZ NOT NULL DEFAULT now(),
    fecha_actualizacion  TIMESTAMPTZ NOT NULL DEFAULT now()
);
INSERT INTO dwh.dim_tarifa (tarifa_key, tarifa_id_origen, categoria)
VALUES (-1, 'N/A', 'Desconocida') ON CONFLICT (tarifa_key) DO NOTHING;

-- =====================================================================
--  DIMENSIONES DEL PROCESO DELIVERY
-- =====================================================================
CREATE TABLE IF NOT EXISTS dwh.dim_comercio (
    comercio_key         SERIAL PRIMARY KEY,
    comercio_id_origen   VARCHAR(40) NOT NULL UNIQUE,
    codigo               VARCHAR(20),
    nombre               VARCHAR(100) NOT NULL,
    categoria            VARCHAR(30),
    tipo_cocina          VARCHAR(40),
    ciudad               VARCHAR(60),
    zona                 VARCHAR(80),
    calificacion         NUMERIC(3,2),
    comision_pct         NUMERIC(5,2),
    fecha_carga          TIMESTAMPTZ NOT NULL DEFAULT now(),
    fecha_actualizacion  TIMESTAMPTZ NOT NULL DEFAULT now()
);
INSERT INTO dwh.dim_comercio (comercio_key, comercio_id_origen, nombre)
VALUES (-1, 'N/A', 'Comercio desconocido') ON CONFLICT (comercio_key) DO NOTHING;

CREATE TABLE IF NOT EXISTS dwh.dim_producto (
    producto_key         SERIAL PRIMARY KEY,
    producto_id_origen   VARCHAR(40) NOT NULL UNIQUE,
    codigo               VARCHAR(20),
    nombre               VARCHAR(120) NOT NULL,
    categoria            VARCHAR(40),
    comercio_nombre      VARCHAR(100),
    comercio_categoria   VARCHAR(30),
    precio_actual        NUMERIC(10,2),
    fecha_carga          TIMESTAMPTZ NOT NULL DEFAULT now(),
    fecha_actualizacion  TIMESTAMPTZ NOT NULL DEFAULT now()
);
INSERT INTO dwh.dim_producto (producto_key, producto_id_origen, nombre)
VALUES (-1, 'N/A', 'Producto desconocido') ON CONFLICT (producto_key) DO NOTHING;

CREATE TABLE IF NOT EXISTS dwh.dim_repartidor (
    repartidor_key        SERIAL PRIMARY KEY,
    repartidor_id_origen  VARCHAR(40) NOT NULL UNIQUE,
    codigo                VARCHAR(20),
    nombre_completo       VARCHAR(140) NOT NULL,
    tipo_vehiculo         VARCHAR(15),
    ciudad                VARCHAR(60),
    calificacion          NUMERIC(3,2),
    estado                VARCHAR(15),
    fecha_ingreso         DATE,
    fecha_carga           TIMESTAMPTZ NOT NULL DEFAULT now(),
    fecha_actualizacion   TIMESTAMPTZ NOT NULL DEFAULT now()
);
INSERT INTO dwh.dim_repartidor (repartidor_key, repartidor_id_origen, nombre_completo)
VALUES (-1, 'N/A', 'Sin repartidor asignado') ON CONFLICT (repartidor_key) DO NOTHING;

-- =====================================================================
--  TABLAS DE HECHOS
-- =====================================================================

-- ---------------------------------------------------------------------
-- FACT_VIAJE
-- Granularidad: UNA fila por cada viaje solicitado en la app de viajes
-- (completado, cancelado o en curso).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dwh.fact_viaje (
    viaje_key               BIGSERIAL PRIMARY KEY,
    sistema_origen          VARCHAR(20)  NOT NULL DEFAULT 'SQL_VIAJES',
    viaje_id_origen         VARCHAR(40)  NOT NULL,          -- dimensión degenerada
    fecha_key               INT      NOT NULL REFERENCES dwh.dim_fecha(fecha_key),
    hora_key                SMALLINT NOT NULL REFERENCES dwh.dim_hora(hora_key),
    cliente_key             INT      NOT NULL REFERENCES dwh.dim_cliente(cliente_key),
    conductor_key           INT      NOT NULL REFERENCES dwh.dim_conductor(conductor_key),
    vehiculo_key            INT      NOT NULL REFERENCES dwh.dim_vehiculo(vehiculo_key),
    tarifa_key              INT      NOT NULL REFERENCES dwh.dim_tarifa(tarifa_key),
    ubicacion_origen_key    INT      NOT NULL REFERENCES dwh.dim_ubicacion(ubicacion_key),  -- rol: origen
    ubicacion_destino_key   INT      NOT NULL REFERENCES dwh.dim_ubicacion(ubicacion_key),  -- rol: destino
    metodo_pago_key         SMALLINT NOT NULL REFERENCES dwh.dim_metodo_pago(metodo_pago_key),
    estado                  VARCHAR(15)  NOT NULL,          -- homologado: COMPLETADO / CANCELADO / EN_PROCESO
    estado_origen           VARCHAR(30)  NOT NULL,
    -- Medidas
    cantidad_viajes         SMALLINT      NOT NULL DEFAULT 1,
    es_completado           SMALLINT      NOT NULL,         -- 1/0 (sumable)
    es_cancelado            SMALLINT      NOT NULL,         -- 1/0 (sumable)
    distancia_km            NUMERIC(8,2),
    duracion_min            NUMERIC(8,2),
    tiempo_espera_min       NUMERIC(8,2),                   -- de la solicitud al inicio
    monto_tarifa            NUMERIC(12,2) NOT NULL DEFAULT 0,
    propina                 NUMERIC(12,2) NOT NULL DEFAULT 0,
    monto_total             NUMERIC(12,2) NOT NULL DEFAULT 0,
    monto_pagado            NUMERIC(12,2) NOT NULL DEFAULT 0,  -- pagos aprobados
    ingreso_plataforma      NUMERIC(12,2) NOT NULL DEFAULT 0,  -- comisión de MoviGo
    calificacion            SMALLINT,
    -- Trazabilidad
    etl_ejecucion_id        BIGINT REFERENCES etl_control.etl_ejecucion(ejecucion_id),
    fecha_carga             TIMESTAMPTZ NOT NULL DEFAULT now(),
    fecha_actualizacion     TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_fact_viaje_origen UNIQUE (sistema_origen, viaje_id_origen)
);

-- ---------------------------------------------------------------------
-- FACT_PEDIDO
-- Granularidad: UNA fila por cada pedido realizado en la app de delivery.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dwh.fact_pedido (
    pedido_key              BIGSERIAL PRIMARY KEY,
    sistema_origen          VARCHAR(20)  NOT NULL DEFAULT 'MONGO_DELIVERY',
    pedido_id_origen        VARCHAR(40)  NOT NULL,          -- ObjectId del pedido
    codigo_pedido           VARCHAR(20),                    -- dimensión degenerada
    fecha_key               INT      NOT NULL REFERENCES dwh.dim_fecha(fecha_key),
    hora_key                SMALLINT NOT NULL REFERENCES dwh.dim_hora(hora_key),
    cliente_key             INT      NOT NULL REFERENCES dwh.dim_cliente(cliente_key),
    comercio_key            INT      NOT NULL REFERENCES dwh.dim_comercio(comercio_key),
    repartidor_key          INT      NOT NULL REFERENCES dwh.dim_repartidor(repartidor_key),
    ubicacion_entrega_key   INT      NOT NULL REFERENCES dwh.dim_ubicacion(ubicacion_key),  -- rol: destino de entrega
    ubicacion_comercio_key  INT      NOT NULL REFERENCES dwh.dim_ubicacion(ubicacion_key),  -- rol: origen (comercio)
    metodo_pago_key         SMALLINT NOT NULL REFERENCES dwh.dim_metodo_pago(metodo_pago_key),
    estado                  VARCHAR(15)  NOT NULL,          -- homologado
    estado_origen           VARCHAR(30)  NOT NULL,
    estado_entrega_origen   VARCHAR(30),
    -- Medidas
    cantidad_pedidos        SMALLINT      NOT NULL DEFAULT 1,
    es_completado           SMALLINT      NOT NULL,
    es_cancelado            SMALLINT      NOT NULL,
    cantidad_items          INT           NOT NULL DEFAULT 0,  -- unidades
    cantidad_lineas         INT           NOT NULL DEFAULT 0,  -- productos distintos
    subtotal                NUMERIC(12,2) NOT NULL DEFAULT 0,
    costo_envio             NUMERIC(12,2) NOT NULL DEFAULT 0,
    descuento               NUMERIC(12,2) NOT NULL DEFAULT 0,
    propina                 NUMERIC(12,2) NOT NULL DEFAULT 0,
    monto_total             NUMERIC(12,2) NOT NULL DEFAULT 0,
    monto_pagado            NUMERIC(12,2) NOT NULL DEFAULT 0,
    ingreso_plataforma      NUMERIC(12,2) NOT NULL DEFAULT 0,  -- comisión + envío
    distancia_km            NUMERIC(8,2),
    tiempo_entrega_min      NUMERIC(8,2),                   -- del pedido a la entrega
    calificacion_repartidor SMALLINT,
    -- Trazabilidad
    etl_ejecucion_id        BIGINT REFERENCES etl_control.etl_ejecucion(ejecucion_id),
    fecha_carga             TIMESTAMPTZ NOT NULL DEFAULT now(),
    fecha_actualizacion     TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_fact_pedido_origen UNIQUE (sistema_origen, pedido_id_origen)
);

-- ---------------------------------------------------------------------
-- FACT_DETALLE_PEDIDO
-- Granularidad: UNA fila por cada producto (línea) dentro de un pedido.
-- Se separa de fact_pedido porque tiene una granularidad más fina.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dwh.fact_detalle_pedido (
    detalle_key             BIGSERIAL PRIMARY KEY,
    sistema_origen          VARCHAR(20)  NOT NULL DEFAULT 'MONGO_DELIVERY',
    pedido_id_origen        VARCHAR(40)  NOT NULL,
    linea                   SMALLINT     NOT NULL,          -- posición en el arreglo "detalles"
    fecha_key               INT      NOT NULL REFERENCES dwh.dim_fecha(fecha_key),
    cliente_key             INT      NOT NULL REFERENCES dwh.dim_cliente(cliente_key),
    comercio_key            INT      NOT NULL REFERENCES dwh.dim_comercio(comercio_key),
    producto_key            INT      NOT NULL REFERENCES dwh.dim_producto(producto_key),
    ubicacion_entrega_key   INT      NOT NULL REFERENCES dwh.dim_ubicacion(ubicacion_key),
    estado_pedido           VARCHAR(15)  NOT NULL,
    cantidad                INT           NOT NULL,
    precio_unitario         NUMERIC(10,2) NOT NULL,
    monto_linea             NUMERIC(12,2) NOT NULL,
    etl_ejecucion_id        BIGINT REFERENCES etl_control.etl_ejecucion(ejecucion_id),
    fecha_carga             TIMESTAMPTZ NOT NULL DEFAULT now(),
    fecha_actualizacion     TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_fact_detalle_origen UNIQUE (sistema_origen, pedido_id_origen, linea)
);

-- Índices sobre claves foráneas de los hechos (consultas analíticas)
CREATE INDEX IF NOT EXISTS ix_fv_fecha    ON dwh.fact_viaje (fecha_key);
CREATE INDEX IF NOT EXISTS ix_fv_cliente  ON dwh.fact_viaje (cliente_key);
CREATE INDEX IF NOT EXISTS ix_fv_origen   ON dwh.fact_viaje (ubicacion_origen_key);
CREATE INDEX IF NOT EXISTS ix_fp_fecha    ON dwh.fact_pedido (fecha_key);
CREATE INDEX IF NOT EXISTS ix_fp_cliente  ON dwh.fact_pedido (cliente_key);
CREATE INDEX IF NOT EXISTS ix_fp_entrega  ON dwh.fact_pedido (ubicacion_entrega_key);
CREATE INDEX IF NOT EXISTS ix_fd_producto ON dwh.fact_detalle_pedido (producto_key);
CREATE INDEX IF NOT EXISTS ix_fd_pedido   ON dwh.fact_detalle_pedido (pedido_id_origen);

-- =====================================================================
--  VISTA CONSOLIDADA (drill-across)
--  Une los dos procesos SOLO a través de las dimensiones conformadas,
--  al nivel común "una transacción de servicio" (un viaje o un pedido).
--  No es una tabla de hechos nueva: no mezcla granularidades.
-- =====================================================================
CREATE OR REPLACE VIEW dwh.vw_actividad_servicios AS
SELECT  'Viajes'::VARCHAR(10)   AS servicio,
        sistema_origen,
        viaje_id_origen         AS id_origen,
        fecha_key,
        hora_key,
        cliente_key,
        ubicacion_origen_key    AS ubicacion_key,   -- zona donde se origina el servicio
        metodo_pago_key,
        estado,
        1                       AS cantidad,
        es_completado,
        es_cancelado,
        monto_total,
        monto_pagado,
        ingreso_plataforma
FROM dwh.fact_viaje
UNION ALL
SELECT  'Delivery'::VARCHAR(10),
        sistema_origen,
        pedido_id_origen,
        fecha_key,
        hora_key,
        cliente_key,
        ubicacion_entrega_key,                      -- zona donde se entrega el pedido
        metodo_pago_key,
        estado,
        1,
        es_completado,
        es_cancelado,
        monto_total,
        monto_pagado,
        ingreso_plataforma
FROM dwh.fact_pedido;
