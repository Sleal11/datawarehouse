-- Pregunta: ¿Qué problemas de calidad de datos detectó el ETL en la última carga completa?
SELECT r.tipo,
       r.sistema_origen,
       r.entidad,
       r.id_origen,
       r.motivo
FROM etl_control.etl_rechazo r
WHERE r.ejecucion_id = (SELECT MAX(ejecucion_id) FROM etl_control.etl_ejecucion
                        WHERE modo = 'COMPLETO' AND estado = 'EXITOSO')
ORDER BY r.tipo DESC, r.entidad;
