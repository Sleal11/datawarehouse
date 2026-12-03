# 6. Resultados de las consultas analíticas

Este documento se generó **automáticamente** a partir del Data Warehouse con:

```bash
python scripts/run_queries.py --markdown
```

Corresponde al estado inicial del proyecto: `seed_data.py` (semilla fija 2025) seguido de una carga completa con
`python -m etl.main`. Como los datos de prueba son deterministas, al repetir esos pasos se obtienen los mismos
números (salvo las fechas y horas de ejecución de la consulta 16). Ningún valor se escribió a mano: todos provienen
de las bases operativas a través del ETL.

El SQL de cada consulta está en [`sql/analytical_queries/`](../sql/analytical_queries).

> Nota: el último trimestre de 2026 incluye solo octubre y noviembre, porque los datos de prueba llegan hasta el
> 30-11-2026.

### 01_resumen_general

**¿Cuántos viajes y pedidos se realizaron y cuánto ingreso generó cada servicio?**

| servicio | total_solicitudes | completados | cancelados | pct_cancelacion | ingresos_cobrados_usd | ingreso_plataforma_usd | ticket_promedio_usd |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Delivery | 4,796 | 4,242 | 554 | 11.55 | 98,562.52 | 27,151.58 | 23.23 |
| Viajes | 5,472 | 4,712 | 760 | 13.89 | 35,137.35 | 6,930.96 | 7.46 |
| TOTAL EMPRESA | 10,268 | 8,954 | 1,314 | 12.80 | 133,699.87 | 34,082.54 | 14.93 |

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
| 2026 | 4 | 4,360.36 | 13,227.19 | 17,587.55 | 4,483.58 |

### 03_distribucion_ingresos

**¿Cuál es la distribución de ingresos entre viajes y delivery (total y por año)?**

| anio | servicio | ingresos_cobrados_usd | pct_ingresos | ingreso_plataforma_usd | pct_ingreso_plataforma |
| --- | --- | ---: | ---: | ---: | ---: |
| 2025 | Delivery | 40,486.38 | 73.26 | 11,308.73 | 79.57 |
| 2025 | Viajes | 14,776.35 | 26.74 | 2,904.43 | 20.43 |
| 2026 | Delivery | 58,076.14 | 74.04 | 15,842.85 | 79.73 |
| 2026 | Viajes | 20,361.00 | 25.96 | 4,026.53 | 20.27 |
| Todos | Delivery | 98,562.52 | 73.72 | 27,151.58 | 79.66 |
| Todos | Viajes | 35,137.35 | 26.28 | 6,930.96 | 20.34 |

### 04_actividad_por_dia_semana

**¿Qué días de la semana tienen mayor actividad?**

| nombre_dia | total_viajes | total_pedidos | viajes_promedio_dia | pedidos_promedio_dia | ingreso_promedio_dia_usd | ranking_actividad |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lunes | 668 | 521 | 6.7 | 5.2 | 154.11 | 7 |
| Martes | 655 | 536 | 6.6 | 5.4 | 155.10 | 6 |
| Miércoles | 731 | 539 | 7.3 | 5.4 | 158.75 | 5 |
| Jueves | 745 | 587 | 7.5 | 5.9 | 166.95 | 4 |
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
| 00:00 | Madrugada | 69 | 40 | 1.26 | 0.83 |
| 01:00 | Madrugada | 24 | 14 | 0.44 | 0.29 |
| 02:00 | Madrugada | 26 | 9 | 0.48 | 0.19 |
| 03:00 | Madrugada | 52 | 4 | 0.95 | 0.08 |
| 04:00 | Madrugada | 34 | 13 | 0.62 | 0.27 |
| 05:00 | Madrugada | 89 | 11 | 1.63 | 0.23 |
| 06:00 | Mañana | 238 | 37 | 4.35 | 0.77 |
| 07:00 | Mañana | 420 | 131 | 7.68 | 2.73 |
| 08:00 | Mañana | 398 | 145 | 7.27 | 3.02 |
| 09:00 | Mañana | 237 | 93 | 4.33 | 1.94 |
| 10:00 | Mañana | 214 | 132 | 3.91 | 2.75 |
| 11:00 | Mañana | 264 | 325 | 4.82 | 6.78 |
| 12:00 | Mediodía | 285 | 523 | 5.21 | 10.90 |
| 13:00 | Mediodía | 297 | 470 | 5.43 | 9.80 |
| 14:00 | Mediodía | 201 | 304 | 3.67 | 6.34 |
| 15:00 | Tarde | 238 | 160 | 4.35 | 3.34 |
| 16:00 | Tarde | 287 | 149 | 5.24 | 3.11 |
| 17:00 | Tarde | 378 | 231 | 6.91 | 4.82 |
| 18:00 | Tarde | 449 | 388 | 8.21 | 8.09 |
| 19:00 | Noche | 389 | 526 | 7.11 | 10.97 |
| 20:00 | Noche | 305 | 484 | 5.57 | 10.09 |
| 21:00 | Noche | 248 | 341 | 4.53 | 7.11 |
| 22:00 | Noche | 210 | 185 | 3.84 | 3.86 |
| 23:00 | Noche | 120 | 81 | 2.19 | 1.69 |

### 07_zonas_mayor_actividad

**¿Cuáles son las zonas con mayor cantidad de viajes y entregas?**

| ciudad | zona | viajes_completados | entregas_realizadas | total_servicios | ingresos_usd | ranking |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Maracaibo | Tierra Negra | 357 | 514 | 871 | 15,237.69 | 1 |
| Maracaibo | La Lago | 280 | 309 | 589 | 9,016.15 | 2 |
| Caracas | La Candelaria | 367 | 218 | 585 | 8,098.17 | 3 |
| Maracaibo | Los Haticos | 255 | 211 | 466 | 7,340.45 | 4 |
| Maracaibo | Bella Vista | 275 | 162 | 437 | 5,849.58 | 5 |
| Maracaibo | El Milagro | 201 | 230 | 431 | 6,849.67 | 6 |
| San Francisco | Sierra Maestra | 101 | 304 | 405 | 5,886.14 | 7 |
| Caracas | El Paraíso | 204 | 191 | 395 | 6,539.01 | 8 |
| Maracaibo | Santa Rita | 242 | 148 | 390 | 5,328.75 | 9 |
| Maracaibo | Raúl Leoni | 152 | 222 | 374 | 6,189.68 | 10 |
| Maracaibo | Indio Mara | 259 | 114 | 373 | 4,936.35 | 11 |
| San Francisco | La Coromoto | 230 | 130 | 360 | 3,822.91 | 12 |
| Caracas | San Bernardino | 170 | 179 | 349 | 5,856.05 | 13 |
| Caracas | Los Chaguaramos | 173 | 168 | 341 | 5,540.23 | 14 |
| Maracaibo | Las Delicias | 205 | 135 | 340 | 4,774.35 | 15 |
| Maracaibo | Cecilio Acosta | 196 | 143 | 339 | 5,012.64 | 16 |
| Caracas | Sabana Grande | 149 | 183 | 332 | 6,111.81 | 17 |
| Caracas | Catia | 167 | 164 | 331 | 5,233.03 | 18 |
| Maracaibo | Circunvalación 2 | 210 | 68 | 278 | 3,166.28 | 19 |
| San Francisco | San Felipe | 120 | 157 | 277 | 3,547.93 | 20 |
| Maracaibo | La Limpia | 173 | 94 | 267 | 3,656.47 | 21 |
| San Francisco | El Bajo | 81 | 134 | 215 | 3,192.92 | 22 |
| Caracas | El Recreo | 145 | 64 | 209 | 2,513.61 | 23 |

### 08_top_clientes

**¿Cuáles son los clientes que más utilizan los servicios? (Top 15)**

| nombre_completo | cedula | tipo_cliente | ciudad_residencia | viajes | pedidos | total_servicios | gasto_viajes_usd | gasto_delivery_usd | gasto_total_usd |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Daniela Sánchez | V-16168892 | Ambos servicios | Maracaibo | 135 | 79 | 214 | 862.32 | 1,610.61 | 2,472.93 |
| Gustavo Gutiérrez | V-10761607 | Solo viajes | Caracas | 179 | 0 | 179 | 1,215.11 | 0 | 1,215.11 |
| Diego Bracho | V-18905141 | Ambos servicios | Maracaibo | 75 | 102 | 177 | 464.76 | 2,176.61 | 2,641.37 |
| Daniela Díaz | V-17344335 | Ambos servicios | Maracaibo | 97 | 71 | 168 | 653.65 | 1,487.54 | 2,141.19 |
| Diego Rodríguez | V-25400406 | Ambos servicios | Maracaibo | 83 | 69 | 152 | 558.90 | 1,460.20 | 2,019.10 |
| Elena Parra | V-20855956 | Solo delivery | Maracaibo | 0 | 150 | 150 | 0 | 2,586.44 | 2,586.44 |
| José Sánchez | V-8107033 | Ambos servicios | Maracaibo | 135 | 12 | 147 | 774.51 | 356.44 | 1,130.95 |
| Pedro Rodríguez | V-14853203 | Solo viajes | Caracas | 146 | 0 | 146 | 888.16 | 0 | 888.16 |
| Jorge Bracho | V-21254496 | Solo delivery | San Francisco | 0 | 143 | 143 | 0 | 2,126.48 | 2,126.48 |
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
| Ambos servicios | 65 | 27.08 | 4,145 | 63.8 | 54,617.74 | 840.27 | 40.87 |
| Solo delivery | 80 | 33.33 | 2,892 | 36.2 | 58,289.31 | 728.62 | 43.61 |
| Solo viajes | 95 | 39.58 | 3,230 | 34.0 | 20,744.32 | 218.36 | 15.52 |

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

### 11_metodos_pago

**¿Qué métodos de pago prefieren los clientes en cada servicio?**

| servicio | metodo_pago | tipo | transacciones | pct_servicio | monto_cobrado_usd |
| --- | --- | --- | ---: | ---: | ---: |
| Delivery | Pago móvil | Electrónico | 1,507 | 35.53 | 34,110.57 |
| Delivery | Efectivo | Efectivo | 842 | 19.85 | 19,464.38 |
| Delivery | Tarjeta de débito | Electrónico | 812 | 19.14 | 19,010.36 |
| Delivery | Tarjeta de crédito | Electrónico | 622 | 14.66 | 15,021.21 |
| Delivery | Billetera digital | Electrónico | 459 | 10.82 | 10,956.00 |
| Viajes | Pago móvil | Electrónico | 1,584 | 33.62 | 12,016.77 |
| Viajes | Efectivo | Efectivo | 1,304 | 27.67 | 9,285.90 |
| Viajes | Tarjeta de débito | Electrónico | 890 | 18.89 | 6,797.78 |
| Viajes | Tarjeta de crédito | Electrónico | 629 | 13.35 | 4,710.95 |
| Viajes | Billetera digital | Electrónico | 305 | 6.47 | 2,325.95 |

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
| Sopa de mariscos | Sopas | Mar y Tierra | 123 | 77 | 1,390.59 | 11.32 |
| Parrilla para dos | Parrillas | Parrilla El Fogón | 50 | 33 | 1,390.10 | 27.81 |
| Cerveza (caja 12) | Cervezas | Licorería La Esquina | 108 | 65 | 1,384.31 | 12.79 |
| Pizza pepperoni familiar | Pizzas | Trattoria Sabana | 93 | 56 | 1,327.66 | 14.31 |
| Combo familiar | Combos | Burger Mara | 61 | 35 | 1,327.35 | 21.63 |
| Pollo entero en brasa | Pollos | Pollos El Rey | 91 | 50 | 1,324.73 | 14.60 |
| Pescado frito con tostones | Platos fuertes | Mar y Tierra | 103 | 70 | 1,319.87 | 12.83 |
| Pañales (paquete) | Bebés | Farmacia Bienestar | 84 | 51 | 1,295.98 | 15.39 |

### 13_desempeno_comercios

**¿Qué comercios generan más pedidos e ingresos y cuál es su tiempo de entrega?**

| comercio | categoria | ciudad | pedidos | entregados | pct_cancelacion | ventas_productos_usd | ingreso_plataforma_usd | tiempo_entrega_prom_min |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Licorería La Esquina | licoreria | Maracaibo | 205 | 186 | 9.27 | 7,957.28 | 2,433.28 | 40.0 |
| Mar y Tierra | restaurante | Maracaibo | 236 | 209 | 11.44 | 7,644.83 | 1,880.35 | 41.7 |
| Pizzería Don Lucca | comida_rapida | Maracaibo | 228 | 200 | 12.28 | 5,551.21 | 1,309.95 | 40.4 |
| Trattoria Sabana | restaurante | Caracas | 188 | 172 | 8.51 | 5,173.88 | 1,345.69 | 40.9 |
| Burger Capital | comida_rapida | Caracas | 192 | 174 | 9.38 | 4,375.86 | 1,365.32 | 39.5 |
| Farmacia Bienestar | farmacia | Caracas | 217 | 192 | 11.52 | 3,885.08 | 1,155.82 | 40.4 |
| Parrilla El Fogón | restaurante | Maracaibo | 139 | 124 | 10.79 | 3,781.45 | 746.62 | 40.5 |
| Arepas La Sierra | restaurante | San Francisco | 332 | 290 | 12.65 | 3,716.71 | 1,619.96 | 40.6 |
| Farmacia Salud Total | farmacia | Maracaibo | 203 | 175 | 13.79 | 3,498.71 | 1,294.88 | 41.0 |
| Pollos El Rey | comida_rapida | Maracaibo | 185 | 160 | 13.51 | 3,304.39 | 883.36 | 40.7 |
| Sushi del Lago | restaurante | Maracaibo | 124 | 111 | 10.48 | 2,968.34 | 847.89 | 40.4 |
| Farmacia San Felipe | farmacia | San Francisco | 201 | 176 | 12.44 | 2,907.69 | 1,059.78 | 40.4 |
| Supermercado El Ahorro | supermercado | Maracaibo | 218 | 185 | 15.14 | 2,738.69 | 866.41 | 41.5 |
| Burger Mara | comida_rapida | Maracaibo | 107 | 95 | 11.21 | 2,622.38 | 811.16 | 41.2 |
| Pollos La Brasa | comida_rapida | Caracas | 132 | 119 | 9.85 | 2,608.97 | 797.33 | 38.8 |

### 14_desempeno_conductores

**¿Qué conductores realizan más viajes, cuánto facturan y cómo los califican? (Top 15)**

| conductor | tipo_vehiculo | vehiculo | viajes_completados | viajes_cancelados | km_recorridos | facturado_usd | calificacion_promedio |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Jorge Suárez | sedan | Kia Rio | 167 | 18 | 1,163.65 | 1,287.90 | 4.11 |
| Yolanda Rojas | sedan | Ford Fiesta | 164 | 18 | 1,182.53 | 1,299.51 | 4.33 |
| Jorge Martínez | sedan | Chevrolet Optra | 161 | 17 | 1,117.41 | 1,227.01 | 4.37 |
| Antonio Villalobos | moto | Bera SBR | 159 | 15 | 1,080.40 | 752.52 | 4.36 |
| Alejandra Suárez | sedan | Hyundai Accent | 152 | 20 | 1,057.80 | 1,157.09 | 4.22 |
| Karla Martínez | sedan | Ford Fiesta | 151 | 19 | 1,094.41 | 1,178.83 | 4.19 |
| Manuel Villalobos | sedan | Toyota Corolla | 150 | 18 | 1,065.27 | 1,185.03 | 4.32 |
| Víctor Fuenmayor | sedan | Chevrolet Optra | 150 | 23 | 1,085.40 | 1,174.71 | 4.15 |
| Gustavo Vargas | moto | Yamaha YBR | 149 | 10 | 1,085.46 | 739.82 | 4.33 |
| Karla Rivas | moto | Bera SBR | 149 | 20 | 1,027.82 | 703.67 | 4.01 |
| Alejandra Villalobos | sedan | Chevrolet Aveo | 148 | 18 | 1,028.34 | 1,150.70 | 4.35 |
| Daniela Vargas | sedan | Hyundai Accent | 141 | 15 | 973.97 | 1,113.62 | 4.36 |
| Jorge Parra | sedan | Hyundai Accent | 141 | 21 | 922.14 | 1,059.97 | 4.46 |
| Paola Paz | sedan | Ford Fiesta | 137 | 19 | 1,006.15 | 1,114.81 | 4.19 |
| Karla Bracho | sedan | Hyundai Accent | 135 | 10 | 969.93 | 1,019.41 | 4.20 |

### 15_categorias_de_viaje

**¿Cómo se comportan las categorías de servicio de viajes (Moto, Económico, Confort, XL)?**

| categoria | viajes | completados | distancia_prom_km | duracion_prom_min | espera_prom_min | ticket_promedio_usd | ingresos_usd | ingreso_plataforma_usd |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Economico | 2,439 | 2,081 | 7.08 | 22.7 | 6.9 | 7.24 | 14,893.50 | 2,878.99 |
| Confort | 1,111 | 970 | 7.00 | 22.6 | 7.0 | 9.28 | 8,934.11 | 1,901.83 |
| Moto | 1,410 | 1,220 | 7.13 | 23.1 | 6.9 | 4.92 | 5,969.37 | 840.70 |
| XL | 512 | 441 | 6.91 | 22.3 | 7.0 | 12.28 | 5,340.37 | 1,309.44 |

### 16_trazabilidad_etl

**¿De dónde proviene cada dato del DWH y qué hizo cada ejecución del ETL?**

| ejecucion_id | modo | estado | inicio | segundos | viajes_vigentes_de_esta_carga | pedidos_vigentes_de_esta_carga | rechazos | advertencias |
| ---: | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | COMPLETO | EXITOSO | 2026-12-03 00:47:20 | 2.68 | 5,472 | 4,796 | 1 | 2 |

### 17_incidencias_calidad_datos

**¿Qué problemas de calidad de datos detectó el ETL en la última carga completa?**

| tipo | sistema_origen | entidad | id_origen | motivo |
| --- | --- | --- | --- | --- |
| RECHAZO | MONGO_DELIVERY | pedidos | 67b130659d91833313bcf1c5 | Importe negativo (total=-3.57) |
| ADVERTENCIA | MONGO_DELIVERY | pedidos | 6874138db2f0d3303fa287d5 | Cliente '683bd0403bfcdd619e47f6b0' no existe en el origen; se asigna 'Desconocido' (-1) |
| ADVERTENCIA | MONGO_DELIVERY | pedidos.detalles | 692f86f4f987de27c1a69ed2#1 | Producto '683bd040de96fd1bf336b8aa' no existe en el origen; se asigna 'Desconocido' (-1) |

