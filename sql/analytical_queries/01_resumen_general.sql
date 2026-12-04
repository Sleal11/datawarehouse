-- Pregunta: ¿Cuántos viajes y pedidos se realizaron y cuánto ingreso generó cada servicio?
-- Fuente: vista consolidada dwh.vw_actividad_servicios (drill-across de fact_viaje y fact_pedido).
-- ingresos_cobrados = pagos aprobados; ingreso_plataforma = comisión que gana MoviGo.
SELECT COALESCE(servicio, 'TOTAL EMPRESA')                          AS servicio,
       SUM(cantidad)                                                AS total_solicitudes,
       SUM(es_completado)                                           AS completados,
       SUM(es_cancelado)                                            AS cancelados,
       ROUND(100.0 * SUM(es_cancelado) / SUM(cantidad), 2)          AS pct_cancelacion,
       SUM(monto_pagado)                                            AS ingresos_cobrados_usd,
       SUM(ingreso_plataforma)                                      AS ingreso_plataforma_usd,
       ROUND(SUM(monto_pagado) / NULLIF(SUM(es_completado), 0), 2)  AS ticket_promedio_usd
FROM dwh.vw_actividad_servicios
GROUP BY ROLLUP (servicio)
ORDER BY GROUPING(servicio), servicio;
