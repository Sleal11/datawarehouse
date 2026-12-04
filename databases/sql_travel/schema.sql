-- =====================================================================
--  MoviGo Viajes - Base de datos operativa (OLTP) - PostgreSQL
--  Modelo relacional normalizado (3FN) de la aplicación de viajes.
--  Script idempotente: puede ejecutarse varias veces sin error.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Función de auditoría: mantiene "actualizado_en" en cada UPDATE.
-- El ETL usa esta columna para la extracción incremental.
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_set_actualizado_en()
RETURNS TRIGGER AS $$
BEGIN
    NEW.actualizado_en := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ---------------------------------------------------------------------
-- UBICACIONES: zonas/sectores donde opera el servicio.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ubicaciones (
    ubicacion_id    SERIAL PRIMARY KEY,
    ciudad          VARCHAR(60)  NOT NULL,
    zona            VARCHAR(80)  NOT NULL,
    estado          VARCHAR(60)  NOT NULL,          -- estado del país (Zulia, Distrito Capital)
    latitud         NUMERIC(9,6),
    longitud        NUMERIC(9,6),
    actualizado_en  TIMESTAMP    NOT NULL DEFAULT now(),
    CONSTRAINT uq_ubicaciones_ciudad_zona UNIQUE (ciudad, zona)
);

-- ---------------------------------------------------------------------
-- CLIENTES (pasajeros)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS clientes (
    cliente_id        SERIAL PRIMARY KEY,
    cedula            VARCHAR(15)  NOT NULL,
    nombre            VARCHAR(60)  NOT NULL,
    apellido          VARCHAR(60)  NOT NULL,
    email             VARCHAR(120) NOT NULL,
    telefono          VARCHAR(20),
    fecha_nacimiento  DATE,
    ubicacion_id      INT REFERENCES ubicaciones(ubicacion_id),   -- zona de residencia
    fecha_registro    TIMESTAMP    NOT NULL DEFAULT now(),
    activo            BOOLEAN      NOT NULL DEFAULT TRUE,
    actualizado_en    TIMESTAMP    NOT NULL DEFAULT now(),
    CONSTRAINT uq_clientes_cedula UNIQUE (cedula),
    CONSTRAINT uq_clientes_email  UNIQUE (email)
);

-- ---------------------------------------------------------------------
-- CONDUCTORES
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS conductores (
    conductor_id           SERIAL PRIMARY KEY,
    cedula                 VARCHAR(15)  NOT NULL,
    nombre                 VARCHAR(60)  NOT NULL,
    apellido               VARCHAR(60)  NOT NULL,
    telefono               VARCHAR(20),
    licencia               VARCHAR(20)  NOT NULL,
    fecha_ingreso          DATE         NOT NULL,
    calificacion_promedio  NUMERIC(3,2) CHECK (calificacion_promedio BETWEEN 1 AND 5),
    estado                 VARCHAR(15)  NOT NULL DEFAULT 'activo'
                           CHECK (estado IN ('activo', 'inactivo', 'suspendido')),
    actualizado_en         TIMESTAMP    NOT NULL DEFAULT now(),
    CONSTRAINT uq_conductores_cedula   UNIQUE (cedula),
    CONSTRAINT uq_conductores_licencia UNIQUE (licencia)
);

-- ---------------------------------------------------------------------
-- TARIFAS: versiones de tarifa por categoría de servicio.
-- Una categoría puede tener varias versiones (cambio de precios).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tarifas (
    tarifa_id       SERIAL PRIMARY KEY,
    categoria       VARCHAR(20)   NOT NULL
                    CHECK (categoria IN ('Moto', 'Economico', 'Confort', 'XL')),
    tarifa_base     NUMERIC(8,2)  NOT NULL CHECK (tarifa_base >= 0),
    precio_km       NUMERIC(8,2)  NOT NULL CHECK (precio_km >= 0),
    precio_minuto   NUMERIC(8,2)  NOT NULL CHECK (precio_minuto >= 0),
    tarifa_minima   NUMERIC(8,2)  NOT NULL CHECK (tarifa_minima >= 0),
    comision_pct    NUMERIC(5,2)  NOT NULL CHECK (comision_pct BETWEEN 0 AND 100),
    vigente_desde   DATE          NOT NULL,
    vigente_hasta   DATE,
    actualizado_en  TIMESTAMP     NOT NULL DEFAULT now(),
    CONSTRAINT uq_tarifas_categoria_vigencia UNIQUE (categoria, vigente_desde)
);

-- ---------------------------------------------------------------------
-- VEHICULOS: cada vehículo pertenece a un conductor.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS vehiculos (
    vehiculo_id     SERIAL PRIMARY KEY,
    conductor_id    INT          NOT NULL REFERENCES conductores(conductor_id),
    placa           VARCHAR(10)  NOT NULL,
    marca           VARCHAR(30)  NOT NULL,
    modelo          VARCHAR(30)  NOT NULL,
    anio            SMALLINT     NOT NULL CHECK (anio BETWEEN 1990 AND 2030),
    color           VARCHAR(20),
    tipo_vehiculo   VARCHAR(10)  NOT NULL CHECK (tipo_vehiculo IN ('moto', 'sedan', 'suv', 'van')),
    activo          BOOLEAN      NOT NULL DEFAULT TRUE,
    actualizado_en  TIMESTAMP    NOT NULL DEFAULT now(),
    CONSTRAINT uq_vehiculos_placa UNIQUE (placa)
);

-- ---------------------------------------------------------------------
-- VIAJES: transacción principal del negocio.
-- Las fechas se guardan en hora local (America/Caracas).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS viajes (
    viaje_id              SERIAL PRIMARY KEY,
    cliente_id            INT           NOT NULL REFERENCES clientes(cliente_id),
    conductor_id          INT           REFERENCES conductores(conductor_id),  -- NULL si se canceló antes de asignar
    vehiculo_id           INT           REFERENCES vehiculos(vehiculo_id),
    tarifa_id             INT           NOT NULL REFERENCES tarifas(tarifa_id),
    origen_ubicacion_id   INT           NOT NULL REFERENCES ubicaciones(ubicacion_id),
    destino_ubicacion_id  INT           NOT NULL REFERENCES ubicaciones(ubicacion_id),
    fecha_solicitud       TIMESTAMP     NOT NULL,
    fecha_inicio          TIMESTAMP,
    fecha_fin             TIMESTAMP,
    distancia_km          NUMERIC(7,2)  CHECK (distancia_km >= 0),
    duracion_min          NUMERIC(7,2)  CHECK (duracion_min >= 0),
    monto_tarifa          NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (monto_tarifa >= 0),
    propina               NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (propina >= 0),
    monto_total           NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (monto_total >= 0),
    estado                VARCHAR(25)   NOT NULL
                          CHECK (estado IN ('solicitado', 'en_curso', 'completado',
                                            'cancelado_cliente', 'cancelado_conductor')),
    calificacion_cliente  SMALLINT      CHECK (calificacion_cliente BETWEEN 1 AND 5),
    actualizado_en        TIMESTAMP     NOT NULL DEFAULT now(),
    CONSTRAINT ck_viajes_fechas CHECK (fecha_fin IS NULL OR fecha_inicio IS NULL OR fecha_fin >= fecha_inicio)
);

-- ---------------------------------------------------------------------
-- PAGOS: un viaje puede tener varios intentos de pago
-- (p. ej. una tarjeta rechazada y luego un pago aprobado).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pagos (
    pago_id         SERIAL PRIMARY KEY,
    viaje_id        INT           NOT NULL REFERENCES viajes(viaje_id),
    metodo_pago     VARCHAR(20)   NOT NULL
                    CHECK (metodo_pago IN ('EFECTIVO', 'TARJETA_CREDITO', 'TARJETA_DEBITO',
                                           'PAGO_MOVIL', 'BILLETERA')),
    monto           NUMERIC(10,2) NOT NULL CHECK (monto >= 0),
    estado          VARCHAR(15)   NOT NULL
                    CHECK (estado IN ('pendiente', 'aprobado', 'rechazado', 'reembolsado')),
    referencia      VARCHAR(30),
    fecha_pago      TIMESTAMP     NOT NULL,
    actualizado_en  TIMESTAMP     NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- Índices de apoyo (claves foráneas y extracción incremental)
-- ---------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS ix_clientes_actualizado   ON clientes (actualizado_en);
CREATE INDEX IF NOT EXISTS ix_conductores_actualizado ON conductores (actualizado_en);
CREATE INDEX IF NOT EXISTS ix_vehiculos_conductor    ON vehiculos (conductor_id);
CREATE INDEX IF NOT EXISTS ix_viajes_cliente         ON viajes (cliente_id);
CREATE INDEX IF NOT EXISTS ix_viajes_conductor       ON viajes (conductor_id);
CREATE INDEX IF NOT EXISTS ix_viajes_fecha           ON viajes (fecha_solicitud);
CREATE INDEX IF NOT EXISTS ix_viajes_actualizado     ON viajes (actualizado_en);
CREATE INDEX IF NOT EXISTS ix_pagos_viaje            ON pagos (viaje_id);
CREATE INDEX IF NOT EXISTS ix_pagos_actualizado      ON pagos (actualizado_en);

-- ---------------------------------------------------------------------
-- Triggers de auditoría
-- ---------------------------------------------------------------------
DO $$
DECLARE
    t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['ubicaciones', 'clientes', 'conductores', 'tarifas',
                             'vehiculos', 'viajes', 'pagos']
    LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS trg_%s_actualizado ON %I', t, t);
        EXECUTE format('CREATE TRIGGER trg_%s_actualizado BEFORE UPDATE ON %I
                        FOR EACH ROW EXECUTE FUNCTION fn_set_actualizado_en()', t, t);
    END LOOP;
END;
$$;
