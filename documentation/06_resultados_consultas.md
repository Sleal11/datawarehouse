# 6. Resultados de las consultas analíticas

Este documento se generó **automáticamente** a partir del Data Warehouse con:

```bash
python scripts/run_queries.py --markdown
```

Refleja el **estado actual** del Data Warehouse (3 de diciembre de 2026, después de 16 ejecuciones del ETL):

- los datos iniciales de `seed_data.py` (semilla fija 2025);
- más la actividad nueva generada para probar la carga incremental: dos rondas de
  `generate_new_activity.py`, dos validaciones con `validate_etl.py --con-actividad` y una simulación desde el
  panel web.

La bitácora completa está en [05_pruebas_y_resultados.md](05_pruebas_y_resultados.md#56-bitácora-del-etl).
Ningún valor se escribió a mano: todos provienen de las bases operativas a través del ETL. Como la actividad
simulada es aleatoria, al reconstruir el proyecto desde cero los totales pueden variar ligeramente.

El SQL de cada consulta está en [`sql/analytical_queries/`](../sql/analytical_queries).

> Nota: los datos llegan hasta el 03-12-2026. El cuarto trimestre de 2026 y el mes de diciembre de 2026 están
> incompletos.

### 01_resumen_general

**¿Cuántos viajes y pedidos se realizaron y cuánto ingreso generó cada servicio?**

| servicio | total_solicitudes | completados | cancelados | pct_cancelacion | ingresos_cobrados_usd | ingreso_plataforma_usd | ticket_promedio_usd |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Delivery | 4,840 | 4,284 | 554 | 11.45 | 99,563.73 | 27,392.39 | 23.24 |
| Viajes | 5,527 | 4,760 | 765 | 13.84 | 35,499.97 | 7,006.85 | 7.46 |
| TOTAL EMPRESA | 10,367 | 9,044 | 1,319 | 12.72 | 135,063.70 | 34,399.24 | 14.93 |

### 02_ingresos_por_servicio_y_anio

**¿Cuáles son los ingresos generados por cada servicio, por año y trimestre?**

| anio | trimestre | ingresos_viajes_usd | ingresos_delivery_usd | ingresos_totales_usd | ingreso_plataforma_usd |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2025 | 1 | 2,821.34 | 7,240.45 | 10,061.79 | 2,565.13 |
| 2025 | 2 | 3,255.36 | 9,084.72 | 12,340.08 | 3,186.30 |
| 2025 | 3 | 3,995.92 | 9,879.28 | 13,875.20 | 3,589.08 |
| 2025 | 4 | 4,703.73 | 14,281.93 | 18,985.66 | 4,872.65 |
| 2026 | 1 | 4,135.42 | 12,944.91 | 17,080.33 | 4,421.23 |
| 2026 | 2 | 5,390.34 | 13,955.11 | 19,345.45 | 4,922.08 |
| 2026 | 3 | 6,474.88 | 17,948.93 | 24,423.81 | 6,042.49 |
| 2026 | 4 | 4,722.98 | 14,228.40 | 18,951.38 | 4,800.28 |

### 03_distribucion_ingresos

**¿Cuál es la distribución de ingresos entre viajes y delivery (total y por año)?**

| anio | servicio | ingresos_cobrados_usd | pct_ingresos | ingreso_plataforma_usd | pct_ingreso_plataforma |
| --- | --- | ---: | ---: | ---: | ---: |
| 2025 | Delivery | 40,486.38 | 73.26 | 11,308.73 | 79.57 |
| 2025 | Viajes | 14,776.35 | 26.74 | 2,904.43 | 20.43 |
| 2026 | Delivery | 59,077.35 | 74.03 | 16,083.66 | 79.68 |
| 2026 | Viajes | 20,723.62 | 25.97 | 4,102.42 | 20.32 |
| Todos | Delivery | 99,563.73 | 73.72 | 27,392.39 | 79.63 |
| Todos | Viajes | 35,499.97 | 26.28 | 7,006.85 | 20.37 |

### 04_actividad_por_dia_semana

**¿Qué días de la semana tienen mayor actividad?**

| nombre_dia | total_viajes | total_pedidos | viajes_promedio_dia | pedidos_promedio_dia | ingreso_promedio_dia_usd | ranking_actividad |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lunes | 668 | 521 | 6.7 | 5.2 | 154.11 | 7 |
| Martes | 655 | 536 | 6.6 | 5.4 | 155.10 | 6 |
| Miércoles | 761 | 563 | 7.5 | 5.6 | 164.13 | 5 |
| Jueves | 770 | 607 | 7.6 | 6.0 | 171.84 | 4 |
| Viernes | 1,004 | 871 | 10.0 | 8.7 | 243.52 | 2 |
| Sábado | 1,039 | 837 | 10.4 | 8.4 | 232.32 | 1 |
| Domingo | 630 | 905 | 6.3 | 9.1 | 227.81 | 3 |

### 05_meses_mayor_actividad

**¿Qué meses tienen mayor actividad? (Top 10 meses por número de servicios)**

| anio_mes | nombre_mes | viajes | pedidos | total_servicios | ingresos_usd | ranking |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 2026-11 | Noviembre | 350 | 283 | 633 | 8,521.41 | 1 |
| 2026-10 | Octubre | 307 | 310 | 617 | 9,066.14 | 2 |
| 2025-12 | Diciembre | 325 | 290 | 615 | 7,788.86 | 3 |
| 2026-07 | Julio | 338 | 272 | 610 | 7,891.16 | 4 |
| 2026-08 | Agosto | 331 | 274 | 605 | 8,426.04 | 5 |
| 2026-05 | Mayo | 283 | 244 | 527 | 6,763.32 | 6 |
| 2026-06 | Junio | 276 | 243 | 519 | 6,857.93 | 7 |
| 2026-09 | Septiembre | 250 | 264 | 514 | 8,106.61 | 8 |
| 2026-04 | Abril | 268 | 197 | 465 | 5,724.20 | 9 |
| 2025-11 | Noviembre | 256 | 200 | 456 | 5,727.77 | 10 |

### 06_actividad_por_franja_horaria

**¿En qué horas del día se concentra la demanda de cada servicio?**

| hora_texto | franja_horaria | viajes | pedidos | pct_viajes | pct_pedidos |
| --- | --- | ---: | ---: | ---: | ---: |
| 00:00 | Madrugada | 69 | 40 | 1.25 | 0.83 |
| 01:00 | Madrugada | 24 | 14 | 0.43 | 0.29 |
| 02:00 | Madrugada | 26 | 9 | 0.47 | 0.19 |
| 03:00 | Madrugada | 52 | 4 | 0.94 | 0.08 |
| 04:00 | Madrugada | 34 | 18 | 0.62 | 0.37 |
| 05:00 | Madrugada | 97 | 15 | 1.76 | 0.31 |
| 06:00 | Mañana | 244 | 42 | 4.41 | 0.87 |
| 07:00 | Mañana | 430 | 134 | 7.78 | 2.77 |
| 08:00 | Mañana | 399 | 148 | 7.22 | 3.06 |
| 09:00 | Mañana | 237 | 93 | 4.29 | 1.92 |
| 10:00 | Mañana | 214 | 132 | 3.87 | 2.73 |
| 11:00 | Mañana | 264 | 325 | 4.78 | 6.71 |
| 12:00 | Mediodía | 285 | 523 | 5.16 | 10.81 |
| 13:00 | Mediodía | 297 | 470 | 5.37 | 9.71 |
| 14:00 | Mediodía | 201 | 304 | 3.64 | 6.28 |
| 15:00 | Tarde | 238 | 160 | 4.31 | 3.31 |
| 16:00 | Tarde | 287 | 149 | 5.19 | 3.08 |
| 17:00 | Tarde | 378 | 231 | 6.84 | 4.77 |
| 18:00 | Tarde | 449 | 388 | 8.12 | 8.02 |
| 19:00 | Noche | 389 | 527 | 7.04 | 10.89 |
| 20:00 | Noche | 305 | 487 | 5.52 | 10.06 |
| 21:00 | Noche | 261 | 347 | 4.72 | 7.17 |
| 22:00 | Noche | 223 | 190 | 4.03 | 3.93 |
| 23:00 | Noche | 124 | 90 | 2.24 | 1.86 |

### 07_zonas_mayor_actividad

**¿Cuáles son las zonas con mayor cantidad de viajes y entregas?**

| ciudad | zona | viajes_completados | entregas_realizadas | total_servicios | ingresos_usd | ranking |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Maracaibo | Tierra Negra | 361 | 517 | 878 | 15,346.59 | 1 |
| Maracaibo | La Lago | 281 | 314 | 595 | 9,088.96 | 2 |
| Caracas | La Candelaria | 368 | 222 | 590 | 8,219.60 | 3 |
| Maracaibo | Los Haticos | 257 | 212 | 469 | 7,370.13 | 4 |
| Maracaibo | Bella Vista | 276 | 162 | 438 | 5,858.39 | 5 |
| Maracaibo | El Milagro | 203 | 234 | 437 | 6,981.11 | 6 |
| San Francisco | Sierra Maestra | 104 | 308 | 412 | 5,944.84 | 7 |
| Caracas | El Paraíso | 205 | 193 | 398 | 6,620.02 | 8 |
| Maracaibo | Santa Rita | 244 | 149 | 393 | 5,342.84 | 9 |
| Maracaibo | Indio Mara | 262 | 116 | 378 | 5,021.81 | 10 |
| Maracaibo | Raúl Leoni | 154 | 222 | 376 | 6,208.13 | 11 |
| San Francisco | La Coromoto | 233 | 134 | 367 | 3,945.18 | 12 |
| Caracas | San Bernardino | 171 | 182 | 353 | 5,955.59 | 13 |
| Caracas | Los Chaguaramos | 176 | 169 | 345 | 5,572.63 | 14 |
| Maracaibo | Las Delicias | 208 | 137 | 345 | 4,865.28 | 14 |
| Maracaibo | Cecilio Acosta | 199 | 143 | 342 | 5,040.29 | 16 |
| Caracas | Catia | 169 | 164 | 333 | 5,251.47 | 17 |
| Caracas | Sabana Grande | 149 | 183 | 332 | 6,111.81 | 18 |
| San Francisco | San Felipe | 124 | 158 | 282 | 3,592.05 | 19 |
| Maracaibo | Circunvalación 2 | 211 | 68 | 279 | 3,171.88 | 20 |
| Maracaibo | La Limpia | 176 | 95 | 271 | 3,682.98 | 21 |
| San Francisco | El Bajo | 84 | 138 | 222 | 3,301.61 | 22 |
| Caracas | El Recreo | 145 | 64 | 209 | 2,513.61 | 23 |

### 08_top_clientes

**¿Cuáles son los clientes que más utilizan los servicios? (Top 15)**

| nombre_completo | cedula | tipo_cliente | ciudad_residencia | viajes | pedidos | total_servicios | gasto_viajes_usd | gasto_delivery_usd | gasto_total_usd |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Daniela Sánchez | V-16168892 | Ambos servicios | Maracaibo | 135 | 79 | 214 | 862.32 | 1,610.61 | 2,472.93 |
| Diego Bracho | V-18905141 | Ambos servicios | Maracaibo | 79 | 102 | 181 | 478.18 | 2,176.61 | 2,654.79 |
| Gustavo Gutiérrez | V-10761607 | Solo viajes | Caracas | 180 | 0 | 180 | 1,218.67 | 0 | 1,218.67 |
| Daniela Díaz | V-17344335 | Ambos servicios | Maracaibo | 97 | 71 | 168 | 653.65 | 1,487.54 | 2,141.19 |
| Diego Rodríguez | V-25400406 | Ambos servicios | Maracaibo | 84 | 69 | 153 | 562.11 | 1,460.20 | 2,022.31 |
| Elena Parra | V-20855956 | Solo delivery | Maracaibo | 0 | 150 | 150 | 0 | 2,586.44 | 2,586.44 |
| José Sánchez | V-8107033 | Ambos servicios | Maracaibo | 136 | 12 | 148 | 778.01 | 356.44 | 1,134.45 |
| Pedro Rodríguez | V-14853203 | Solo viajes | Caracas | 146 | 0 | 146 | 888.16 | 0 | 888.16 |
| Jorge Bracho | V-21254496 | Solo delivery | San Francisco | 0 | 144 | 144 | 0 | 2,139.35 | 2,139.35 |
| Juan Rodríguez | V-29611398 | Solo viajes | Maracaibo | 134 | 0 | 134 | 860.49 | 0 | 860.49 |
| Gustavo García | V-27077007 | Ambos servicios | Maracaibo | 48 | 84 | 132 | 309.56 | 1,928.09 | 2,237.65 |
| Alejandra Bracho | V-14556541 | Ambos servicios | Caracas | 70 | 60 | 130 | 462.68 | 1,418.24 | 1,880.92 |
| Ramón Montiel | V-20633927 | Ambos servicios | Caracas | 67 | 60 | 127 | 433.54 | 1,292.49 | 1,726.03 |
| Gustavo Rojas | V-16795782 | Solo viajes | Maracaibo | 120 | 0 | 120 | 725.05 | 0 | 725.05 |
| Eduardo Parra | V-23893197 | Solo delivery | Caracas | 0 | 119 | 119 | 0 | 2,839.55 | 2,839.55 |

### 09_clientes_por_segmento

**¿Cómo se comportan los clientes que usan ambos servicios frente a los que usan solo uno?**

| tipo_cliente | clientes | pct_clientes | servicios | servicios_por_cliente | gasto_total_usd | gasto_promedio_cliente_usd | pct_ingresos |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ambos servicios | 70 | 28.57 | 4,285 | 61.2 | 55,727.86 | 796.11 | 41.28 |
| Solo delivery | 85 | 34.69 | 2,919 | 34.3 | 58,925.28 | 693.24 | 43.64 |
| Solo viajes | 90 | 36.73 | 3,162 | 35.1 | 20,362.06 | 226.25 | 15.08 |

### 10_tendencia_mensual

**¿Cómo se comporta la actividad de la empresa a lo largo del tiempo?**

| anio_mes | viajes | pedidos | ingresos_usd | crecimiento_pct | promedio_movil_3m_usd | ingresos_acumulados_usd |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2025-01 | 144 | 87 | 3,065.58 |  | 3,065.58 | 3,065.58 |
| 2025-02 | 138 | 121 | 3,174.06 | 3.54 | 3,119.82 | 6,239.64 |
| 2025-03 | 180 | 155 | 3,822.15 | 20.42 | 3,353.93 | 10,061.79 |
| 2025-04 | 176 | 151 | 4,176.70 | 9.28 | 3,724.30 | 14,238.49 |
| 2025-05 | 158 | 140 | 3,488.17 | -16.49 | 3,829.01 | 17,726.66 |
| 2025-06 | 202 | 174 | 4,675.21 | 34.03 | 4,113.36 | 22,401.87 |
| 2025-07 | 201 | 171 | 4,541.01 | -2.87 | 4,234.80 | 26,942.88 |
| 2025-08 | 242 | 211 | 5,084.91 | 11.98 | 4,767.04 | 32,027.79 |
| 2025-09 | 193 | 160 | 4,249.28 | -16.43 | 4,625.07 | 36,277.07 |
| 2025-10 | 225 | 217 | 5,469.03 | 28.70 | 4,934.41 | 41,746.10 |
| 2025-11 | 256 | 200 | 5,727.77 | 4.73 | 5,148.69 | 47,473.87 |
| 2025-12 | 325 | 290 | 7,788.86 | 35.98 | 6,328.55 | 55,262.73 |
| 2026-01 | 218 | 204 | 5,484.96 | -29.58 | 6,333.86 | 60,747.69 |
| 2026-02 | 200 | 199 | 5,560.52 | 1.38 | 6,278.11 | 66,308.21 |
| 2026-03 | 211 | 229 | 6,034.85 | 8.53 | 5,693.44 | 72,343.06 |
| 2026-04 | 268 | 197 | 5,724.20 | -5.15 | 5,773.19 | 78,067.26 |
| 2026-05 | 283 | 244 | 6,763.32 | 18.15 | 6,174.12 | 84,830.58 |
| 2026-06 | 276 | 243 | 6,857.93 | 1.40 | 6,448.48 | 91,688.51 |
| 2026-07 | 338 | 272 | 7,891.16 | 15.07 | 7,170.80 | 99,579.67 |
| 2026-08 | 331 | 274 | 8,426.04 | 6.78 | 7,725.04 | 108,005.71 |
| 2026-09 | 250 | 264 | 8,106.61 | -3.79 | 8,141.27 | 116,112.32 |
| 2026-10 | 307 | 310 | 9,066.14 | 11.84 | 8,532.93 | 125,178.46 |
| 2026-11 | 350 | 283 | 8,521.41 | -6.01 | 8,564.72 | 133,699.87 |
| 2026-12 | 55 | 44 | 1,363.83 | -84.00 | 6,317.13 | 135,063.70 |

### 11_metodos_pago

**¿Qué métodos de pago prefieren los clientes en cada servicio?**

| servicio | metodo_pago | tipo | transacciones | pct_servicio | monto_cobrado_usd |
| --- | --- | --- | ---: | ---: | ---: |
| Delivery | Pago móvil | Electrónico | 1,521 | 35.50 | 34,482.22 |
| Delivery | Efectivo | Efectivo | 842 | 19.65 | 19,464.38 |
| Delivery | Tarjeta de débito | Electrónico | 822 | 19.19 | 19,206.08 |
| Delivery | Tarjeta de crédito | Electrónico | 628 | 14.66 | 15,126.00 |
| Delivery | Billetera digital | Electrónico | 471 | 10.99 | 11,228.15 |
| Viajes | Pago móvil | Electrónico | 1,600 | 33.61 | 12,129.07 |
| Viajes | Efectivo | Efectivo | 1,320 | 27.73 | 9,418.42 |
| Viajes | Tarjeta de débito | Electrónico | 894 | 18.78 | 6,826.17 |
| Viajes | Tarjeta de crédito | Electrónico | 641 | 13.47 | 4,800.36 |
| Viajes | Billetera digital | Electrónico | 305 | 6.41 | 2,325.95 |

### 12_top_productos

**¿Cuáles son los productos más vendidos en delivery? (Top 15 por ingresos)**

| producto | categoria | comercio | unidades_vendidas | pedidos | ventas_usd | precio_promedio_usd |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Whisky 0.75 L | Licores | Licorería La Esquina | 99 | 62 | 2,863.08 | 28.94 |
| Paella marinera | Platos fuertes | Mar y Tierra | 126 | 75 | 2,273.57 | 18.00 |
| Pizza pepperoni familiar | Pizzas | Pizzería Don Lucca | 120 | 74 | 1,685.64 | 14.08 |
| Vino tinto | Vinos | Licorería La Esquina | 125 | 71 | 1,600.02 | 12.80 |
| Camarones al ajillo | Platos fuertes | Mar y Tierra | 102 | 69 | 1,591.20 | 15.62 |
| Combo familiar | Combos | Burger Capital | 65 | 44 | 1,527.76 | 23.59 |
| Ron añejo 0.75 L | Licores | Licorería La Esquina | 98 | 62 | 1,493.66 | 15.25 |
| Parrilla para dos | Parrillas | Parrilla El Fogón | 52 | 34 | 1,447.40 | 27.84 |
| Sopa de mariscos | Sopas | Mar y Tierra | 123 | 77 | 1,390.59 | 11.32 |
| Cerveza (caja 12) | Cervezas | Licorería La Esquina | 108 | 65 | 1,384.31 | 12.79 |
| Combo familiar | Combos | Burger Mara | 62 | 36 | 1,349.54 | 21.64 |
| Pollo entero en brasa | Pollos | Pollos El Rey | 92 | 51 | 1,339.69 | 14.61 |
| Pizza pepperoni familiar | Pizzas | Trattoria Sabana | 93 | 56 | 1,327.66 | 14.31 |
| Pescado frito con tostones | Platos fuertes | Mar y Tierra | 103 | 70 | 1,319.87 | 12.83 |
| Pañales (paquete) | Bebés | Farmacia Bienestar | 84 | 51 | 1,295.98 | 15.39 |

### 13_desempeno_comercios

**¿Qué comercios generan más pedidos e ingresos y cuál es su tiempo de entrega?**

| comercio | categoria | ciudad | pedidos | entregados | pct_cancelacion | ventas_productos_usd | ingreso_plataforma_usd | tiempo_entrega_prom_min |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Licorería La Esquina | licoreria | Maracaibo | 205 | 186 | 9.27 | 7,957.28 | 2,433.28 | 40.0 |
| Mar y Tierra | restaurante | Maracaibo | 236 | 209 | 11.44 | 7,644.83 | 1,880.35 | 41.7 |
| Pizzería Don Lucca | comida_rapida | Maracaibo | 229 | 201 | 12.23 | 5,588.99 | 1,317.40 | 40.4 |
| Trattoria Sabana | restaurante | Caracas | 190 | 174 | 8.42 | 5,243.02 | 1,362.61 | 40.9 |
| Burger Capital | comida_rapida | Caracas | 192 | 174 | 9.38 | 4,375.86 | 1,365.32 | 39.5 |
| Farmacia Bienestar | farmacia | Caracas | 217 | 192 | 11.52 | 3,885.08 | 1,155.82 | 40.4 |
| Parrilla El Fogón | restaurante | Maracaibo | 141 | 126 | 10.64 | 3,866.01 | 761.36 | 40.5 |
| Arepas La Sierra | restaurante | San Francisco | 336 | 294 | 12.50 | 3,739.82 | 1,634.40 | 41.2 |
| Farmacia Salud Total | farmacia | Maracaibo | 204 | 176 | 13.73 | 3,516.47 | 1,302.17 | 41.0 |
| Pollos El Rey | comida_rapida | Maracaibo | 188 | 163 | 13.30 | 3,340.39 | 893.95 | 40.6 |
| Farmacia San Felipe | farmacia | San Francisco | 205 | 180 | 12.20 | 2,988.74 | 1,085.80 | 44.3 |
| Sushi del Lago | restaurante | Maracaibo | 125 | 111 | 10.40 | 2,968.34 | 847.89 | 40.4 |
| Supermercado El Ahorro | supermercado | Maracaibo | 220 | 187 | 15.00 | 2,770.44 | 874.54 | 41.4 |
| Burger Mara | comida_rapida | Maracaibo | 108 | 96 | 11.11 | 2,663.49 | 822.05 | 41.2 |
| Pollos La Brasa | comida_rapida | Caracas | 133 | 120 | 9.77 | 2,644.98 | 806.42 | 38.8 |

### 14_desempeno_conductores

**¿Qué conductores realizan más viajes, cuánto facturan y cómo los califican? (Top 15)**

| conductor | tipo_vehiculo | vehiculo | viajes_completados | viajes_cancelados | km_recorridos | facturado_usd | calificacion_promedio |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Jorge Suárez | sedan | Kia Rio | 169 | 18 | 1,190.06 | 1,310.36 | 4.12 |
| Yolanda Rojas | sedan | Ford Fiesta | 165 | 18 | 1,186.84 | 1,304.59 | 4.32 |
| Jorge Martínez | sedan | Chevrolet Optra | 162 | 17 | 1,125.12 | 1,234.71 | 4.37 |
| Antonio Villalobos | moto | Bera SBR | 160 | 15 | 1,085.54 | 755.97 | 4.37 |
| Karla Martínez | sedan | Ford Fiesta | 154 | 19 | 1,106.14 | 1,192.11 | 4.21 |
| Manuel Villalobos | sedan | Toyota Corolla | 153 | 19 | 1,086.84 | 1,205.78 | 4.32 |
| Alejandra Suárez | sedan | Hyundai Accent | 152 | 20 | 1,057.80 | 1,157.09 | 4.22 |
| Víctor Fuenmayor | sedan | Chevrolet Optra | 150 | 23 | 1,085.40 | 1,174.71 | 4.15 |
| Karla Rivas | moto | Bera SBR | 150 | 20 | 1,038.92 | 710.59 | 4.01 |
| Gustavo Vargas | moto | Yamaha YBR | 150 | 10 | 1,094.89 | 745.39 | 4.33 |
| Alejandra Villalobos | sedan | Chevrolet Aveo | 150 | 18 | 1,050.14 | 1,169.19 | 4.35 |
| Jorge Parra | sedan | Hyundai Accent | 142 | 21 | 935.15 | 1,070.55 | 4.46 |
| Daniela Vargas | sedan | Hyundai Accent | 141 | 15 | 973.97 | 1,113.62 | 4.36 |
| Paola Paz | sedan | Ford Fiesta | 140 | 19 | 1,021.40 | 1,130.58 | 4.21 |
| Karla Bracho | sedan | Hyundai Accent | 136 | 10 | 973.81 | 1,023.77 | 4.21 |

### 15_categorias_de_viaje

**¿Cómo se comportan las categorías de servicio de viajes (Moto, Económico, Confort, XL)?**

| categoria | viajes | completados | distancia_prom_km | duracion_prom_min | espera_prom_min | ticket_promedio_usd | ingresos_usd | ingreso_plataforma_usd |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Economico | 2,473 | 2,112 | 7.08 | 22.7 | 6.9 | 7.23 | 15,107.84 | 2,921.86 |
| Confort | 1,111 | 970 | 7.00 | 22.6 | 7.0 | 9.28 | 8,934.11 | 1,901.83 |
| Moto | 1,422 | 1,228 | 7.14 | 23.1 | 6.9 | 4.92 | 6,009.85 | 846.77 |
| XL | 521 | 450 | 6.92 | 22.2 | 7.0 | 12.27 | 5,448.17 | 1,336.39 |

### 16_trazabilidad_etl

**¿De dónde proviene cada dato del DWH y qué hizo cada ejecución del ETL?**

| ejecucion_id | modo | estado | inicio | segundos | viajes_vigentes_de_esta_carga | pedidos_vigentes_de_esta_carga | rechazos | advertencias |
| ---: | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | COMPLETO | EXITOSO | 2026-12-03 00:47:20 | 2.68 | 5,472 | 4,796 | 1 | 2 |
| 2 | INCREMENTAL | EXITOSO | 2026-12-03 00:51:05 | 0.08 | 0 | 0 | 0 | 0 |
| 3 | INCREMENTAL | EXITOSO | 2026-12-03 00:51:07 | 0.12 | 13 | 10 | 0 | 0 |
| 4 | INCREMENTAL | EXITOSO | 2026-12-03 00:51:08 | 0.09 | 5 | 4 | 0 | 0 |
| 5 | INCREMENTAL | EXITOSO | 2026-12-03 00:51:10 | 0.09 | 10 | 8 | 0 | 0 |
| 6 | COMPLETO | EXITOSO | 2026-12-03 00:51:10 | 1.65 | 0 | 0 | 1 | 2 |
| 7 | COMPLETO | FALLIDO | 2026-12-03 00:51:12 | 1.32 | 0 | 0 | 0 | 0 |
| 8 | INCREMENTAL | EXITOSO | 2026-12-03 00:52:14 | 0.07 | 0 | 0 | 0 | 0 |
| 9 | INCREMENTAL | EXITOSO | 2026-12-03 09:05:26 | 0.13 | 15 | 12 | 0 | 0 |
| 10 | INCREMENTAL | EXITOSO | 2026-12-03 09:05:44 | 0.09 | 0 | 0 | 0 | 0 |
| 11 | COMPLETO | EXITOSO | 2026-12-03 09:05:48 | 2.48 | 0 | 0 | 1 | 2 |
| 12 | COMPLETO | FALLIDO | 2026-12-03 09:05:51 | 1.46 | 0 | 0 | 0 | 0 |
| 13 | INCREMENTAL | EXITOSO | 2026-12-03 09:14:59 | 0.18 | 12 | 10 | 0 | 0 |
| 14 | COMPLETO | EXITOSO | 2026-12-03 09:14:59 | 2.33 | 0 | 0 | 1 | 2 |
| 15 | COMPLETO | FALLIDO | 2026-12-03 09:15:02 | 1.95 | 0 | 0 | 0 | 0 |
| 16 | INCREMENTAL | EXITOSO | 2026-12-03 09:16:33 | 0.09 | 0 | 0 | 0 | 0 |

### 17_incidencias_calidad_datos

**¿Qué problemas de calidad de datos detectó el ETL en la última carga completa?**

| tipo | sistema_origen | entidad | id_origen | motivo |
| --- | --- | --- | --- | --- |
| RECHAZO | MONGO_DELIVERY | pedidos | 67b130659d91833313bcf1c5 | Importe negativo (total=-3.57) |
| ADVERTENCIA | MONGO_DELIVERY | pedidos | 6874138db2f0d3303fa287d5 | Cliente '683bd0403bfcdd619e47f6b0' no existe en el origen; se asigna 'Desconocido' (-1) |
| ADVERTENCIA | MONGO_DELIVERY | pedidos.detalles | 692f86f4f987de27c1a69ed2#1 | Producto '683bd040de96fd1bf336b8aa' no existe en el origen; se asigna 'Desconocido' (-1) |
