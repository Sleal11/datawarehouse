-- Pregunta: ¿Cómo se comporta la actividad de la empresa a lo largo del tiempo?
-- Serie mensual con crecimiento respecto al mes anterior y promedio móvil de 3 meses.
WITH mensual AS (
    SELECT f.anio_mes,
           COUNT(*) FILTER (WHERE a.servicio = 'Viajes')   AS viajes,
           COUNT(*) FILTER (WHERE a.servicio = 'Delivery') AS pedidos,
           SUM(a.monto_pagado)                             AS ingresos
    FROM dwh.vw_actividad_servicios a
    JOIN dwh.dim_fecha f ON f.fecha_key = a.fecha_key
    GROUP BY f.anio_mes
)
SELECT anio_mes,
       viajes,
       pedidos,
       ingresos                                                           AS ingresos_usd,
       ROUND(100.0 * (ingresos - LAG(ingresos) OVER w) / LAG(ingresos) OVER w, 2) AS crecimiento_pct,
       ROUND(AVG(ingresos) OVER (w ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS promedio_movil_3m_usd,
       SUM(ingresos) OVER (w ROWS UNBOUNDED PRECEDING)                    AS ingresos_acumulados_usd
FROM mensual
WINDOW w AS (ORDER BY anio_mes)
ORDER BY anio_mes;
