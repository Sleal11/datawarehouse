-- Pregunta: ¿Qué comercios generan más pedidos e ingresos y cuál es su tiempo de entrega?
SELECT co.nombre                                   AS comercio,
       co.categoria,
       co.ciudad,
       COUNT(*)                                    AS pedidos,
       SUM(f.es_completado)                        AS entregados,
       ROUND(100.0 * SUM(f.es_cancelado) / COUNT(*), 2) AS pct_cancelacion,
       SUM(f.subtotal) FILTER (WHERE f.es_completado = 1) AS ventas_productos_usd,
       SUM(f.ingreso_plataforma)                   AS ingreso_plataforma_usd,
       ROUND(AVG(f.tiempo_entrega_min), 1)         AS tiempo_entrega_prom_min
FROM dwh.fact_pedido f
JOIN dwh.dim_comercio co ON co.comercio_key = f.comercio_key
GROUP BY co.comercio_key, co.nombre, co.categoria, co.ciudad
ORDER BY ventas_productos_usd DESC NULLS LAST
LIMIT 15;
