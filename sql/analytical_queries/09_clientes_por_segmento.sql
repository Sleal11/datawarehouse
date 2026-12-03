-- Pregunta: ¿Cómo se comportan los clientes que usan ambos servicios frente a los que usan solo uno?
-- Análisis posible únicamente gracias a la integración de clientes entre las dos aplicaciones.
WITH por_cliente AS (
    SELECT c.cliente_key, c.tipo_cliente,
           COUNT(a.id_origen)               AS servicios,
           COALESCE(SUM(a.monto_pagado), 0) AS gasto
    FROM dwh.dim_cliente c
    LEFT JOIN dwh.vw_actividad_servicios a ON a.cliente_key = c.cliente_key
    WHERE c.cliente_key <> -1
    GROUP BY c.cliente_key, c.tipo_cliente
)
SELECT tipo_cliente,
       COUNT(*)                                             AS clientes,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)   AS pct_clientes,
       SUM(servicios)                                       AS servicios,
       ROUND(AVG(servicios), 1)                             AS servicios_por_cliente,
       SUM(gasto)                                           AS gasto_total_usd,
       ROUND(AVG(gasto), 2)                                 AS gasto_promedio_cliente_usd,
       ROUND(100.0 * SUM(gasto) / SUM(SUM(gasto)) OVER (), 2) AS pct_ingresos
FROM por_cliente
GROUP BY tipo_cliente
ORDER BY gasto_promedio_cliente_usd DESC;
