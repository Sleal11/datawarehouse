-- Pregunta: ¿En qué horas del día se concentra la demanda de cada servicio?
-- (Las fechas de MongoDB llegan en UTC; el ETL las convierte a hora local de Venezuela.)
SELECT h.hora_texto,
       h.franja_horaria,
       COUNT(*) FILTER (WHERE a.servicio = 'Viajes')   AS viajes,
       COUNT(*) FILTER (WHERE a.servicio = 'Delivery') AS pedidos,
       ROUND(100.0 * COUNT(*) FILTER (WHERE a.servicio = 'Viajes')
             / SUM(COUNT(*) FILTER (WHERE a.servicio = 'Viajes')) OVER (), 2)   AS pct_viajes,
       ROUND(100.0 * COUNT(*) FILTER (WHERE a.servicio = 'Delivery')
             / SUM(COUNT(*) FILTER (WHERE a.servicio = 'Delivery')) OVER (), 2) AS pct_pedidos
FROM dwh.vw_actividad_servicios a
JOIN dwh.dim_hora h ON h.hora_key = a.hora_key
GROUP BY h.hora_key, h.hora_texto, h.franja_horaria
ORDER BY h.hora_key;
