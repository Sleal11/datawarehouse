-- Pregunta: ¿Qué meses tienen mayor actividad? (Top 10 meses por número de servicios)
SELECT f.anio_mes,
       f.nombre_mes,
       COUNT(*) FILTER (WHERE a.servicio = 'Viajes')   AS viajes,
       COUNT(*) FILTER (WHERE a.servicio = 'Delivery') AS pedidos,
       COUNT(*)                                        AS total_servicios,
       SUM(a.monto_pagado)                             AS ingresos_usd,
       RANK() OVER (ORDER BY COUNT(*) DESC)            AS ranking
FROM dwh.vw_actividad_servicios a
JOIN dwh.dim_fecha f ON f.fecha_key = a.fecha_key
GROUP BY f.anio_mes, f.nombre_mes
ORDER BY ranking
LIMIT 10;
