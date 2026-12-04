-- Pregunta: ¿Qué métodos de pago prefieren los clientes en cada servicio?
SELECT a.servicio,
       m.descripcion                                                         AS metodo_pago,
       m.tipo,
       COUNT(*)                                                              AS transacciones,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY a.servicio), 2) AS pct_servicio,
       SUM(a.monto_pagado)                                                   AS monto_cobrado_usd
FROM dwh.vw_actividad_servicios a
JOIN dwh.dim_metodo_pago m ON m.metodo_pago_key = a.metodo_pago_key
WHERE a.es_completado = 1
GROUP BY a.servicio, m.descripcion, m.tipo
ORDER BY a.servicio, transacciones DESC;
