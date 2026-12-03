-- Pregunta: ¿Cómo se comportan las categorías de servicio de viajes (Moto, Económico, Confort, XL)?
SELECT t.categoria,
       COUNT(*)                                       AS viajes,
       SUM(f.es_completado)                           AS completados,
       ROUND(AVG(f.distancia_km), 2)                  AS distancia_prom_km,
       ROUND(AVG(f.duracion_min), 1)                  AS duracion_prom_min,
       ROUND(AVG(f.tiempo_espera_min), 1)             AS espera_prom_min,
       ROUND(AVG(f.monto_total) FILTER (WHERE f.es_completado = 1), 2) AS ticket_promedio_usd,
       SUM(f.monto_pagado)                            AS ingresos_usd,
       SUM(f.ingreso_plataforma)                      AS ingreso_plataforma_usd
FROM dwh.fact_viaje f
JOIN dwh.dim_tarifa t ON t.tarifa_key = f.tarifa_key
GROUP BY t.categoria
ORDER BY ingresos_usd DESC;
