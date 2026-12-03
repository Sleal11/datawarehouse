"""Catálogos usados para generar datos de prueba realistas de la empresa ficticia
MoviGo (servicios de viajes y delivery en Venezuela). Todos los nombres de
personas y comercios son inventados."""

# ---------------------------------------------------------------------------
# Geografía: ciudades y zonas donde opera MoviGo
# (latitud/longitud aproximadas del centro de cada zona)
# ---------------------------------------------------------------------------
CIUDADES = {
    "Maracaibo": {
        "estado": "Zulia",
        "peso": 0.58,
        "zonas": [
            ("Bella Vista", 10.6680, -71.6125),
            ("Tierra Negra", 10.6731, -71.6250),
            ("La Lago", 10.6905, -71.6170),
            ("Las Delicias", 10.6600, -71.6380),
            ("Cecilio Acosta", 10.6540, -71.6200),
            ("Santa Rita", 10.6850, -71.6290),
            ("El Milagro", 10.7040, -71.6080),
            ("Indio Mara", 10.6720, -71.6400),
            ("La Limpia", 10.6640, -71.6560),
            ("Circunvalación 2", 10.6400, -71.6500),
            ("Los Haticos", 10.6250, -71.6150),
            ("Raúl Leoni", 10.6890, -71.6630),
        ],
    },
    "San Francisco": {
        "estado": "Zulia",
        "peso": 0.14,
        "zonas": [
            ("Sierra Maestra", 10.5780, -71.6380),
            ("El Bajo", 10.5640, -71.6250),
            ("San Felipe", 10.5900, -71.6450),
            ("La Coromoto", 10.5550, -71.6520),
        ],
    },
    "Caracas": {
        "estado": "Distrito Capital",
        "peso": 0.28,
        "zonas": [
            ("Sabana Grande", 10.4930, -66.8740),
            ("La Candelaria", 10.5050, -66.9020),
            ("El Paraíso", 10.4870, -66.9300),
            ("San Bernardino", 10.5110, -66.8930),
            ("Los Chaguaramos", 10.4870, -66.8890),
            ("Catia", 10.5160, -66.9440),
            ("El Recreo", 10.4980, -66.8810),
        ],
    },
}

# Formas "sucias" en que la app de delivery recibe el nombre de una ciudad
# (el usuario escribe libremente). El ETL las homologa.
VARIANTES_CIUDAD = {
    "Maracaibo": ["Maracaibo", "maracaibo", "MARACAIBO", "Mcbo", "maracaibo "],
    "San Francisco": ["San Francisco", "san francisco", "SAN FRANCISCO", "Sn Francisco"],
    "Caracas": ["Caracas", "caracas", "CARACAS", "Ccs"],
}

# ---------------------------------------------------------------------------
# Personas
# ---------------------------------------------------------------------------
NOMBRES_F = [
    "María", "Ana", "Carmen", "Luisa", "Gabriela", "Andrea", "Daniela", "Valentina",
    "Mariana", "Patricia", "Rosa", "Isabel", "Fernanda", "Camila", "Sofía", "Lucía",
    "Paola", "Verónica", "Alejandra", "Yolanda", "Beatriz", "Elena", "Karla", "Natalia",
]
NOMBRES_M = [
    "José", "Luis", "Carlos", "Juan", "Pedro", "Miguel", "Jesús", "Rafael", "Andrés",
    "Alejandro", "Daniel", "Ricardo", "Fernando", "Eduardo", "Gustavo", "Jorge",
    "Manuel", "Antonio", "Diego", "Samuel", "Héctor", "Óscar", "Víctor", "Ramón",
]
APELLIDOS = [
    "González", "Rodríguez", "Pérez", "Hernández", "García", "Martínez", "López",
    "Sánchez", "Ramírez", "Torres", "Fernández", "Morales", "Rojas", "Díaz",
    "Gutiérrez", "Romero", "Suárez", "Castillo", "Medina", "Urdaneta", "Montiel",
    "Fuenmayor", "Villalobos", "Chacín", "Atencio", "Paz", "Ferrer", "Bracho",
    "Añez", "Finol", "Molero", "Parra", "Vargas", "Briceño", "Rivas", "Salazar",
]
DOMINIOS_CORREO = ["gmail.com", "hotmail.com", "yahoo.com", "outlook.com"]
PREFIJOS_TELEFONO = ["0412", "0414", "0416", "0424", "0426"]

# ---------------------------------------------------------------------------
# Vehículos (app de viajes)
# ---------------------------------------------------------------------------
VEHICULOS = {
    "moto": [("Bera", "SBR"), ("Empire", "Owen"), ("Suzuki", "GN125"), ("Yamaha", "YBR")],
    "sedan": [("Toyota", "Corolla"), ("Chevrolet", "Aveo"), ("Hyundai", "Accent"),
              ("Ford", "Fiesta"), ("Kia", "Rio"), ("Chevrolet", "Optra")],
    "suv": [("Toyota", "Fortuner"), ("Chevrolet", "Captiva"), ("Ford", "Explorer"),
            ("Hyundai", "Tucson")],
    "van": [("Toyota", "Hiace"), ("Chevrolet", "Express")],
}
COLORES = ["Blanco", "Negro", "Gris", "Plata", "Rojo", "Azul", "Beige"]

# Tarifas por categoría: (base, precio_km, precio_minuto, mínima, comisión %)
TARIFAS_2025 = {
    "Moto": (1.00, 0.30, 0.05, 1.50, 15.0),
    "Economico": (1.50, 0.45, 0.08, 2.50, 20.0),
    "Confort": (2.00, 0.60, 0.10, 3.50, 22.0),
    "XL": (3.00, 0.80, 0.12, 5.00, 25.0),
}
AJUSTE_TARIFAS_2026 = 1.10  # aumento de 10 % a partir de 2026

# ---------------------------------------------------------------------------
# Comercios y productos (app de delivery)
# (nombre, categoría, tipo de cocina, ciudad, plantilla de productos)
# ---------------------------------------------------------------------------
COMERCIOS = [
    ("Arepera El Budare", "restaurante", "venezolana", "Maracaibo", "venezolana"),
    ("Patacón Express", "comida_rapida", "zuliana", "Maracaibo", "patacon"),
    ("Pizzería Don Lucca", "comida_rapida", "italiana", "Maracaibo", "pizza"),
    ("Sushi del Lago", "restaurante", "japonesa", "Maracaibo", "sushi"),
    ("Parrilla El Fogón", "restaurante", "parrilla", "Maracaibo", "parrilla"),
    ("Burger Mara", "comida_rapida", "hamburguesas", "Maracaibo", "hamburguesa"),
    ("Pollos El Rey", "comida_rapida", "pollo", "Maracaibo", "pollo"),
    ("Café La Vereda", "cafeteria", None, "Maracaibo", "cafeteria"),
    ("Dragón Dorado", "restaurante", "china", "Maracaibo", "china"),
    ("Mar y Tierra", "restaurante", "mariscos", "Maracaibo", "mariscos"),
    ("Tequeños & Más", "cafeteria", None, "Maracaibo", "cafeteria"),
    ("Farmacia Salud Total", "farmacia", None, "Maracaibo", "farmacia"),
    ("Supermercado El Ahorro", "supermercado", None, "Maracaibo", "supermercado"),
    ("Licorería La Esquina", "licoreria", None, "Maracaibo", "licoreria"),
    ("Perros El Gordo", "comida_rapida", "perros calientes", "Maracaibo", "perros"),
    ("Pastelitos Doña Chela", "cafeteria", None, "Maracaibo", "cafeteria"),
    ("Arepas La Sierra", "restaurante", "venezolana", "San Francisco", "venezolana"),
    ("Patacones El Bajo", "comida_rapida", "zuliana", "San Francisco", "patacon"),
    ("Farmacia San Felipe", "farmacia", None, "San Francisco", "farmacia"),
    ("Abasto La Coromoto", "supermercado", None, "San Francisco", "supermercado"),
    ("La Casa de la Arepa", "restaurante", "venezolana", "Caracas", "venezolana"),
    ("Trattoria Sabana", "restaurante", "italiana", "Caracas", "pizza"),
    ("Sushi Ávila", "restaurante", "japonesa", "Caracas", "sushi"),
    ("Burger Capital", "comida_rapida", "hamburguesas", "Caracas", "hamburguesa"),
    ("Café Candelaria", "cafeteria", None, "Caracas", "cafeteria"),
    ("Pollos La Brasa", "comida_rapida", "pollo", "Caracas", "pollo"),
    ("Farmacia Bienestar", "farmacia", None, "Caracas", "farmacia"),
    ("Mercadito Express", "supermercado", None, "Caracas", "supermercado"),
    ("Licores El Recreo", "licoreria", None, "Caracas", "licoreria"),
    ("Wok Oriental", "restaurante", "china", "Caracas", "china"),
]

# Plantillas de productos: (nombre, categoría, precio en USD)
PRODUCTOS = {
    "venezolana": [("Arepa reina pepiada", "Arepas", 4.5), ("Arepa de pabellón", "Arepas", 5.0),
                   ("Arepa de queso", "Arepas", 3.0), ("Cachapa con queso de mano", "Cachapas", 6.5),
                   ("Pabellón criollo", "Platos fuertes", 9.0), ("Empanada de carne", "Empanadas", 1.5),
                   ("Jugo de parchita", "Bebidas", 2.0), ("Papelón con limón", "Bebidas", 1.8)],
    "patacon": [("Patacón mixto", "Patacones", 8.5), ("Patacón de pollo", "Patacones", 7.0),
                ("Patacón de carne mechada", "Patacones", 7.5), ("Tumbarrancho", "Especialidades", 3.5),
                ("Mandoca (3 und)", "Especialidades", 2.5), ("Refresco 1.5 L", "Bebidas", 2.5)],
    "pizza": [("Pizza margarita mediana", "Pizzas", 9.0), ("Pizza pepperoni familiar", "Pizzas", 14.0),
              ("Pizza cuatro quesos", "Pizzas", 13.0), ("Lasaña boloñesa", "Pastas", 10.5),
              ("Pan de ajo", "Entradas", 3.5), ("Refresco 1.5 L", "Bebidas", 2.5)],
    "sushi": [("Tabla 20 piezas", "Sushi", 18.0), ("Roll de salmón", "Sushi", 9.5),
              ("Roll tempura", "Sushi", 8.5), ("Gyozas (6 und)", "Entradas", 6.0),
              ("Yakimeshi", "Platos fuertes", 8.0), ("Té verde", "Bebidas", 2.0)],
    "parrilla": [("Parrilla para dos", "Parrillas", 28.0), ("Punta trasera 300 g", "Carnes", 15.0),
                 ("Pollo a la parrilla", "Carnes", 10.0), ("Chorizo parrillero", "Entradas", 4.0),
                 ("Yuca frita", "Contornos", 3.0), ("Ensalada mixta", "Contornos", 3.5)],
    "hamburguesa": [("Hamburguesa clásica", "Hamburguesas", 6.5), ("Hamburguesa doble", "Hamburguesas", 9.0),
                    ("Hamburguesa de pollo", "Hamburguesas", 7.0), ("Papas fritas", "Contornos", 2.5),
                    ("Aros de cebolla", "Contornos", 3.0), ("Malteada", "Bebidas", 4.0),
                    ("Combo familiar", "Combos", 22.0)],
    "pollo": [("Pollo entero en brasa", "Pollos", 14.0), ("Medio pollo", "Pollos", 8.0),
              ("Alitas BBQ (10 und)", "Pollos", 9.0), ("Papas fritas", "Contornos", 2.5),
              ("Ensalada rallada", "Contornos", 2.0), ("Refresco 1.5 L", "Bebidas", 2.5)],
    "cafeteria": [("Café con leche", "Café", 1.8), ("Capuchino", "Café", 2.5),
                  ("Tequeños (12 und)", "Pasapalos", 6.0), ("Pastelito de queso", "Pasapalos", 1.2),
                  ("Torta tres leches", "Postres", 3.5), ("Cachito de jamón", "Panadería", 1.8),
                  ("Golfeado", "Panadería", 2.0)],
    "china": [("Arroz chino especial", "Arroces", 9.0), ("Lumpias (4 und)", "Entradas", 4.0),
              ("Chop suey de pollo", "Platos fuertes", 8.5), ("Cerdo agridulce", "Platos fuertes", 9.5),
              ("Lomo saltado", "Platos fuertes", 10.0), ("Té frío", "Bebidas", 1.5)],
    "mariscos": [("Ceviche de pescado", "Entradas", 9.0), ("Sopa de mariscos", "Sopas", 12.0),
                 ("Pescado frito con tostones", "Platos fuertes", 14.0), ("Paella marinera", "Platos fuertes", 18.0),
                 ("Camarones al ajillo", "Platos fuertes", 15.0), ("Limonada", "Bebidas", 2.0)],
    "perros": [("Perro caliente sencillo", "Perros", 2.0), ("Perro especial", "Perros", 3.5),
               ("Choripán", "Perros", 4.0), ("Salchipapa", "Contornos", 3.5), ("Refresco lata", "Bebidas", 1.2)],
    "farmacia": [("Acetaminofén 500 mg", "Medicamentos", 2.5), ("Ibuprofeno 400 mg", "Medicamentos", 3.5),
                 ("Antialérgico", "Medicamentos", 4.0), ("Alcohol 500 ml", "Cuidado personal", 2.0),
                 ("Protector solar", "Cuidado personal", 12.0), ("Vitamina C", "Vitaminas", 6.0),
                 ("Pañales (paquete)", "Bebés", 14.0), ("Suero oral", "Medicamentos", 1.5)],
    "supermercado": [("Harina de maíz 1 kg", "Víveres", 1.3), ("Arroz 1 kg", "Víveres", 1.4),
                     ("Aceite 1 L", "Víveres", 3.2), ("Huevos (cartón 30)", "Proteínas", 6.5),
                     ("Queso blanco 1 kg", "Lácteos", 7.0), ("Pollo entero kg", "Proteínas", 4.5),
                     ("Café molido 500 g", "Víveres", 5.5), ("Detergente 1 kg", "Limpieza", 4.0),
                     ("Leche en polvo 400 g", "Lácteos", 6.0)],
    "licoreria": [("Cerveza (caja 12)", "Cervezas", 14.0), ("Ron añejo 0.75 L", "Licores", 16.0),
                  ("Whisky 0.75 L", "Licores", 28.0), ("Hielo 5 kg", "Complementos", 2.5),
                  ("Refresco 2 L", "Complementos", 2.8), ("Vino tinto", "Vinos", 12.0)],
}

CUPONES = {"BIENVENIDA10": 0.10, "MOVIGO15": 0.15, "FINDE20": 0.20}

# ---------------------------------------------------------------------------
# Pesos horarios (0..23) de la demanda
# ---------------------------------------------------------------------------
PESO_HORA_VIAJES = [2, 1, 1, 1, 1, 3, 8, 14, 13, 8, 7, 8,
                    9, 9, 7, 7, 9, 13, 14, 12, 10, 8, 6, 4]
PESO_HORA_DELIVERY = [1, 0.5, 0.3, 0.2, 0.2, 0.3, 1, 3, 4, 3, 4, 9,
                      14, 13, 7, 4, 4, 6, 10, 14, 13, 9, 5, 2]
# Factor por día de la semana (lunes=0 ... domingo=6)
FACTOR_DIA_VIAJES = [0.90, 0.90, 0.95, 1.00, 1.30, 1.35, 0.85]
FACTOR_DIA_DELIVERY = [0.85, 0.85, 0.90, 0.95, 1.30, 1.40, 1.30]
# Factor por mes (estacionalidad): diciembre alto, enero bajo, vacaciones de julio-agosto
FACTOR_MES = {1: 0.85, 2: 0.95, 3: 1.0, 4: 1.0, 5: 1.0, 6: 1.0,
              7: 1.10, 8: 1.10, 9: 0.95, 10: 1.0, 11: 1.05, 12: 1.35}
