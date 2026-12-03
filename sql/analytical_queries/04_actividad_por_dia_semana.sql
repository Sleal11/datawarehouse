-- Pregunta: ¿Qué días de la semana tienen mayor actividad?
-- Se calcula el promedio diario para no favorecer a los días que aparecen más veces en el período.
WITH por_dia AS (
    SELECT f.fecha, f.dia_semana, f.nombre_dia,
           COUNT(*) FILTER (WHERE a.servicio = 'Viajes')   AS viajes,
           COUNT(*) FILTER (WHERE a.servicio = 'Delivery') AS pedidos,
           SUM(a.monto_pagado)                             AS ingresos
    FROM dwh.vw_actividad_servicios a
    JOIN dwh.dim_fecha f ON f.fecha_key = a.fecha_key
    GROUP BY f.fecha, f.dia_semana, f.nombre_dia
)
SELECT nombre_dia,
       SUM(viajes)                          AS total_viajes,
       SUM(pedidos)                         AS total_pedidos,
       ROUND(AVG(viajes), 1)                AS viajes_promedio_dia,
       ROUND(AVG(pedidos), 1)               AS pedidos_promedio_dia,
       ROUND(AVG(ingresos), 2)              AS ingreso_promedio_dia_usd,
       RANK() OVER (ORDER BY SUM(viajes) + SUM(pedidos) DESC) AS ranking_actividad
FROM por_dia
GROUP BY dia_semana, nombre_dia
ORDER BY dia_semana;
