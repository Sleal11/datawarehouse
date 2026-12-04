-- Pregunta: ¿Cuáles son las zonas con mayor cantidad de viajes y entregas?
-- Viajes: zona de ORIGEN del viaje. Entregas: zona de DESTINO de pedidos entregados.
-- Ambas medidas usan la misma dimensión conformada dim_ubicacion.
WITH viajes AS (
    SELECT ubicacion_origen_key AS ubicacion_key, COUNT(*) AS viajes, SUM(monto_pagado) AS ingresos_viajes
    FROM dwh.fact_viaje WHERE es_completado = 1
    GROUP BY ubicacion_origen_key
), entregas AS (
    SELECT ubicacion_entrega_key AS ubicacion_key, COUNT(*) AS entregas, SUM(monto_pagado) AS ingresos_delivery
    FROM dwh.fact_pedido WHERE es_completado = 1
    GROUP BY ubicacion_entrega_key
)
SELECT u.ciudad,
       u.zona,
       COALESCE(v.viajes, 0)                              AS viajes_completados,
       COALESCE(e.entregas, 0)                            AS entregas_realizadas,
       COALESCE(v.viajes, 0) + COALESCE(e.entregas, 0)    AS total_servicios,
       COALESCE(v.ingresos_viajes, 0) + COALESCE(e.ingresos_delivery, 0) AS ingresos_usd,
       RANK() OVER (ORDER BY COALESCE(v.viajes, 0) + COALESCE(e.entregas, 0) DESC) AS ranking
FROM dwh.dim_ubicacion u
LEFT JOIN viajes v   ON v.ubicacion_key = u.ubicacion_key
LEFT JOIN entregas e ON e.ubicacion_key = u.ubicacion_key
WHERE u.ubicacion_key <> -1
ORDER BY ranking, u.ciudad, u.zona;
