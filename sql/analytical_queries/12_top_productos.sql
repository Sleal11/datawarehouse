-- Pregunta: ¿Cuáles son los productos más vendidos en delivery? (Top 15 por ingresos)
-- Usa fact_detalle_pedido (granularidad: una línea de producto por pedido).
SELECT p.nombre                     AS producto,
       p.categoria,
       p.comercio_nombre            AS comercio,
       SUM(d.cantidad)              AS unidades_vendidas,
       COUNT(DISTINCT d.pedido_id_origen) AS pedidos,
       SUM(d.monto_linea)           AS ventas_usd,
       ROUND(AVG(d.precio_unitario), 2) AS precio_promedio_usd
FROM dwh.fact_detalle_pedido d
JOIN dwh.dim_producto p ON p.producto_key = d.producto_key
WHERE d.estado_pedido = 'COMPLETADO'
GROUP BY p.producto_key, p.nombre, p.categoria, p.comercio_nombre
ORDER BY ventas_usd DESC
LIMIT 15;
