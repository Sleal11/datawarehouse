-- Pregunta: ¿Cuáles son los ingresos generados por cada servicio, por año y trimestre?
SELECT f.anio,
       f.trimestre,
       SUM(a.monto_pagado) FILTER (WHERE a.servicio = 'Viajes')    AS ingresos_viajes_usd,
       SUM(a.monto_pagado) FILTER (WHERE a.servicio = 'Delivery')  AS ingresos_delivery_usd,
       SUM(a.monto_pagado)                                         AS ingresos_totales_usd,
       SUM(a.ingreso_plataforma)                                   AS ingreso_plataforma_usd
FROM dwh.vw_actividad_servicios a
JOIN dwh.dim_fecha f ON f.fecha_key = a.fecha_key
GROUP BY f.anio, f.trimestre
ORDER BY f.anio, f.trimestre;
