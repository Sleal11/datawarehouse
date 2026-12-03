-- Pregunta: ¿Cuál es la distribución de ingresos entre viajes y delivery (total y por año)?
SELECT COALESCE(f.anio::TEXT, 'Todos')                                   AS anio,
       a.servicio,
       SUM(a.monto_pagado)                                               AS ingresos_cobrados_usd,
       ROUND(100.0 * SUM(a.monto_pagado)
             / SUM(SUM(a.monto_pagado)) OVER (PARTITION BY f.anio), 2)   AS pct_ingresos,
       SUM(a.ingreso_plataforma)                                         AS ingreso_plataforma_usd,
       ROUND(100.0 * SUM(a.ingreso_plataforma)
             / SUM(SUM(a.ingreso_plataforma)) OVER (PARTITION BY f.anio), 2) AS pct_ingreso_plataforma
FROM dwh.vw_actividad_servicios a
JOIN dwh.dim_fecha f ON f.fecha_key = a.fecha_key
GROUP BY GROUPING SETS ((f.anio, a.servicio), (a.servicio))
ORDER BY f.anio NULLS LAST, a.servicio;
