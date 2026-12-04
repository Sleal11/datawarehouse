# 07 · Panel web de análisis

El panel web es la cara visible del Data Warehouse. Es una interfaz moderna, profesional y liviana: la usa el
equipo de negocio para explorar los indicadores y el equipo de datos para vigilar el ETL. Responde sólo con
consultas al DWH. Nunca lee las bases operativas para mostrar cifras.

```bash
python dashboard/server.py          # http://127.0.0.1:8000
```

![Resumen (tema claro)](img/panel_resumen.png)

## 1. Arquitectura

```mermaid
flowchart LR
    N[Navegador<br/>index.html · app.js · charts.js] -- "GET /api/* (JSON)" --> S[dashboard/server.py<br/>http.server]
    S -- "consultas.py<br/>SQL parametrizado, sesión de sólo lectura" --> D[(Data Warehouse<br/>PostgreSQL)]
    N -- "POST /api/acciones/*" --> S
    S -- "generate_new_activity.py" --> O[(BD operativas<br/>PostgreSQL + MongoDB)]
    S -- "etl.main.ejecutar()" --> D
```

| Pieza | Archivo | Detalle |
|---|---|---|
| Servidor | `dashboard/server.py` | `ThreadingHTTPServer` de la biblioteca estándar: sirve los estáticos y la API JSON. No agrega dependencias |
| Consultas | `dashboard/consultas.py` | Una función por sección. Los filtros siempre se pasan como parámetros de psycopg2 |
| Interfaz | `dashboard/static/index.html`, `styles.css` | HTML semántico y CSS con variables (tokens) para los temas claro y oscuro |
| Lógica | `dashboard/static/app.js` | Pestañas, filtros, carga de datos, tablas y acciones |
| Gráficos | `dashboard/static/charts.js` | Línea, columnas, barras horizontales (simples o apiladas) y barra segmentada, todos en SVG propio |

Se reutilizan las conexiones del ETL (`etl/db.py`) y la configuración del archivo `.env`. No hay credenciales
nuevas.

## 2. API

| Método | Ruta | Parámetros | Fuente en el DWH |
|---|---|---|---|
| GET | `/api/filtros` | — | Años con actividad, ciudades de `dim_ubicacion`, rango de fechas |
| GET | `/api/resumen` | `anio`, `servicio`, `ciudad` | `vw_actividad_servicios` + `dim_fecha`, `dim_ubicacion`, `dim_metodo_pago` |
| GET | `/api/clientes` | `anio`, `servicio`, `ciudad` | `dim_cliente`, `map_cliente_origen` y la vista de actividad |
| GET | `/api/delivery` | `anio`, `ciudad` | `fact_pedido`, `fact_detalle_pedido`, `dim_comercio`, `dim_producto` |
| GET | `/api/viajes` | `anio`, `ciudad` | `fact_viaje`, `dim_tarifa`, `dim_conductor`, `dim_ubicacion` (origen y destino) |
| GET | `/api/etl` | — | `etl_control.etl_ejecucion`, `etl_marca_agua`, `etl_rechazo` y conteos de `dwh.*` |
| POST | `/api/acciones/simular` | — | Ejecuta `scripts/generate_new_activity.py` contra las bases operativas |
| POST | `/api/acciones/etl` | `{"completo": true\|false}` | Ejecuta `etl.main.ejecutar()` (incremental o completo) |

Ejemplo:

```bash
curl "http://127.0.0.1:8000/api/resumen?anio=2025&servicio=Viajes"
```

El filtro **ciudad** usa la ubicación que corresponde a cada hecho: la zona de **origen** en los viajes y la
zona de **entrega** en los pedidos (los mismos roles que expone la vista de drill-across).

## 3. Secciones

| Sección | Qué responde |
|---|---|
| **Resumen** | ¿Cuánto se cobró y cómo se reparte entre viajes y delivery? ¿Cómo evoluciona mes a mes? ¿Qué días y horas concentran la demanda? ¿Qué zonas y métodos de pago pesan más? |
| **Clientes** | ¿Cuántas cuentas de origen se integraron en cuántos clientes únicos? ¿Cuánto gastan los clientes de ambos servicios frente a los de un solo servicio? ¿Quiénes gastan más? |
| **Delivery** | Ticket promedio, tiempo de entrega, calificación de repartidores, categorías y comercios más rentables, productos más vendidos |
| **Viajes** | Distancia, duración y espera promedio, categorías de tarifa, rutas más frecuentes y conductores destacados |
| **ETL y calidad** | Historial de ejecuciones (incluida la ejecución fallida con rollback), marcas de agua, filas por tabla, rechazos y advertencias |

![Clientes (tema oscuro)](img/panel_clientes_oscuro.png)

### Demostración de la carga incremental desde la interfaz

En **ETL y calidad**:

1. **Simular actividad nueva**: inserta viajes y pedidos nuevos, completa los que estaban en curso, crea
   clientes y cambia un precio.
2. **Ejecutar ETL incremental**: el resultado muestra cuántos registros se extrajeron (sólo los posteriores a
   la marca de agua) y cuántas filas se insertaron o actualizaron en cada tabla.
3. Si se ejecuta de nuevo sin actividad nueva, el ETL inserta 0 y actualiza 0 filas: es **idempotente**.

Resultado real obtenido al probar el panel (ejecución #9 después de simular actividad):
124 registros extraídos, 57 filas insertadas y 11 actualizadas (`fact_viaje` +15, `fact_pedido` +12,
`fact_detalle_pedido` +29, `dim_cliente` +1), 0 rechazos. La ejecución siguiente (#10) extrajo sólo los
catálogos pequeños y no insertó ni actualizó ninguna fila.

![ETL y calidad (tema oscuro)](img/panel_etl_oscuro.png)

## 4. Decisiones de diseño

- **Color con significado fijo.** Viajes siempre es azul y Delivery siempre naranja, en todos los gráficos y
  en ambos temas. El segmento «Ambos servicios» usa aqua. La paleta se validó con un verificador de contraste y
  de daltonismo (protanopia, deuteranopia y tritanopia). Pasa todas las pruebas en ambos temas. En el tema
  claro el naranja y el aqua quedan por debajo de 3:1 de contraste con el fondo, y por eso cada gráfico tiene
  leyenda, etiquetas de valor y vista de tabla.
- **Un solo eje por gráfico.** Monto y cantidad nunca comparten un gráfico con dos escalas.
- **Marcas sobrias.** Barras de 24 px como máximo con extremo redondeado. Separación de 2 px entre segmentos
  apilados. Líneas de 2 px. Cuadrícula de 1 px, sólida y tenue.
- **Etiquetas directas selectivas.** Se rotula el final de cada línea y el total de cada barra, no cada punto.
  El detalle completo está en el tooltip (con cruz vertical en las líneas) y en la vista **Tabla** de cada
  tarjeta.
- **Mes en curso.** Si el último mes tiene datos parciales, se omite del gráfico de tendencia para no aparentar
  una caída. Queda en la tabla, marcado como «(parcial)», con una nota al pie.
- **Filtros en una sola fila** sobre el contenido que afectan. Se guardan en la URL (por ejemplo
  `#resumen?anio=2025&servicio=Viajes`), así una vista se puede compartir o recargar. Al cambiar un filtro se
  conserva el contenido anterior atenuado mientras llegan los datos, sin saltos de diseño.
- **Tema claro y oscuro.** Sigue el tema del sistema y se puede fijar con el botón de la barra superior.
- **Accesibilidad.** Pestañas con roles ARIA y navegación con flechas. Tooltips disponibles también con el
  teclado. Estados con ícono y texto (no sólo color). Diseño adaptable hasta 390 px de ancho sin
  desplazamiento horizontal.

## 5. Seguridad

- El servidor escucha en `127.0.0.1` por defecto. Las acciones escriben en las bases de datos, así que el panel
  está pensado para uso local.
- Lectura: sesión PostgreSQL `readonly`. Parámetros validados (año numérico, servicio dentro de una lista
  cerrada, ciudad de longitud acotada) y enviados como parámetros SQL.
- Acciones: se rechazan peticiones de otro origen (`Origin` distinto del `Host`). Un candado impide ejecutar
  dos acciones a la vez (responde `409`).
- Estáticos: sólo se sirven archivos dentro de `dashboard/static/` (se bloquea `../`). Las cabeceras
  `Content-Security-Policy` (sólo recursos propios) y `X-Content-Type-Options` están activas.
- Todo texto que viene de datos se inserta con `textContent`. Nunca se usa `innerHTML`.

## 6. Verificación realizada

- Cada endpoint se probó contra el DWH real. Por ejemplo, el resumen de 2025 filtrado por Viajes devuelve
  2,440 viajes y $14,776.35, que coinciden con la consulta SQL directa.
- Las cinco secciones se capturaron con Chromium (Playwright) en ambos temas, sin errores de consola.
- Se probaron el tooltip, los filtros, la vista de tabla, el cambio de tema y el flujo completo simular → ETL.
  El flujo dejó la ejecución #9 (incremental, 57 insertadas) y la #10 (0 insertadas y 0 actualizadas).
- Vista móvil (390 px): sin desplazamiento horizontal.
- Rutas inválidas: `anio=abc` responde `400`, y `/../.env` responde `404`.
