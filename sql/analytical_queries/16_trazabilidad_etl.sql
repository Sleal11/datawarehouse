-- Pregunta: ¿De dónde proviene cada dato del DWH y qué hizo cada ejecución del ETL?
-- Trazabilidad: cada hecho guarda su sistema de origen, su ID de origen y la ejecución que lo cargó.
SELECT e.ejecucion_id,
       e.modo,
       e.estado,
       TO_CHAR(e.inicio, 'YYYY-MM-DD HH24:MI:SS')        AS inicio,
       ROUND(EXTRACT(EPOCH FROM e.fin - e.inicio)::NUMERIC, 2) AS segundos,
       (SELECT COUNT(*) FROM dwh.fact_viaje  v WHERE v.etl_ejecucion_id = e.ejecucion_id) AS viajes_vigentes_de_esta_carga,
       (SELECT COUNT(*) FROM dwh.fact_pedido p WHERE p.etl_ejecucion_id = e.ejecucion_id) AS pedidos_vigentes_de_esta_carga,
       (SELECT COUNT(*) FROM etl_control.etl_rechazo r
         WHERE r.ejecucion_id = e.ejecucion_id AND r.tipo = 'RECHAZO')                    AS rechazos,
       (SELECT COUNT(*) FROM etl_control.etl_rechazo r
         WHERE r.ejecucion_id = e.ejecucion_id AND r.tipo = 'ADVERTENCIA')                AS advertencias
FROM etl_control.etl_ejecucion e
ORDER BY e.ejecucion_id;
