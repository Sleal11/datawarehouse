-- Pregunta: ¿Qué conductores realizan más viajes, cuánto facturan y cómo los califican? (Top 15)
SELECT c.nombre_completo                          AS conductor,
       v.tipo_vehiculo,
       v.marca || ' ' || v.modelo                 AS vehiculo,
       COUNT(*) FILTER (WHERE f.es_completado = 1) AS viajes_completados,
       SUM(f.es_cancelado)                        AS viajes_cancelados,
       SUM(f.distancia_km)                        AS km_recorridos,
       SUM(f.monto_pagado)                        AS facturado_usd,
       ROUND(AVG(f.calificacion), 2)              AS calificacion_promedio
FROM dwh.fact_viaje f
JOIN dwh.dim_conductor c ON c.conductor_key = f.conductor_key
JOIN dwh.dim_vehiculo v  ON v.vehiculo_key  = f.vehiculo_key
WHERE f.conductor_key <> -1
GROUP BY c.conductor_key, c.nombre_completo, v.tipo_vehiculo, v.marca, v.modelo
ORDER BY viajes_completados DESC
LIMIT 15;
