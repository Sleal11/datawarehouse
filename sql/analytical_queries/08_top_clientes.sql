-- Pregunta: ¿Cuáles son los clientes que más utilizan los servicios? (Top 15)
-- Gracias a dim_cliente integrada, un mismo cliente suma su actividad en ambas apps.
SELECT c.nombre_completo,
       c.cedula,
       c.tipo_cliente,
       c.ciudad_residencia,
       COUNT(*) FILTER (WHERE a.servicio = 'Viajes')                   AS viajes,
       COUNT(*) FILTER (WHERE a.servicio = 'Delivery')                 AS pedidos,
       COUNT(*)                                                        AS total_servicios,
       COALESCE(SUM(a.monto_pagado) FILTER (WHERE a.servicio = 'Viajes'), 0)   AS gasto_viajes_usd,
       COALESCE(SUM(a.monto_pagado) FILTER (WHERE a.servicio = 'Delivery'), 0) AS gasto_delivery_usd,
       SUM(a.monto_pagado)                                             AS gasto_total_usd
FROM dwh.vw_actividad_servicios a
JOIN dwh.dim_cliente c ON c.cliente_key = a.cliente_key
WHERE c.cliente_key <> -1
GROUP BY c.cliente_key, c.nombre_completo, c.cedula, c.tipo_cliente, c.ciudad_residencia
ORDER BY total_servicios DESC, gasto_total_usd DESC
LIMIT 15;
