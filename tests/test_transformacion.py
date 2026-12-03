"""Pruebas unitarias de las reglas de limpieza, homologación e integración.
No requieren bases de datos:   python -m unittest discover -s tests -v
"""
import sys
import unittest
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etl.transformation import clientes as tr_clientes  # noqa: E402
from etl.transformation.homologacion import (ESTADO_PEDIDO, ESTADO_VIAJE, METODO_PAGO,  # noqa: E402
                                             CatalogoUbicaciones, homologar_ciudad)
from etl.transformation.limpieza import (a_decimal, fecha_key, hora_key, nombre_propio,  # noqa: E402
                                         normalizar_cedula, normalizar_email, normalizar_telefono,
                                         utc_a_local)


class TestLimpieza(unittest.TestCase):
    def test_cedula_en_todos_los_formatos(self):
        for variante in ("V-12345678", "V12345678", "12.345.678", "v-12.345.678", "12345678", " V 12345678 "):
            self.assertEqual(normalizar_cedula(variante), "V-12345678", variante)
        self.assertEqual(normalizar_cedula("E-81234567"), "E-81234567")
        self.assertIsNone(normalizar_cedula("abc"))
        self.assertIsNone(normalizar_cedula(None))

    def test_telefono_a_e164(self):
        for variante in ("0414-1234567", "04141234567", "+58 414 1234567", "+58-414-123-4567",
                         "(0414) 123 45 67", "584141234567"):
            self.assertEqual(normalizar_telefono(variante), "+584141234567", variante)
        self.assertIsNone(normalizar_telefono("123"))

    def test_email(self):
        self.assertEqual(normalizar_email("  Maria.Perez@GMAIL.com "), "maria.perez@gmail.com")
        self.assertIsNone(normalizar_email("no-es-un-correo"))

    def test_nombre_propio(self):
        self.assertEqual(nombre_propio("maria  perez "), "Maria Perez")
        self.assertEqual(nombre_propio("MARÍA PÉREZ DE LA ROSA"), "María Pérez de la Rosa")
        self.assertEqual(nombre_propio("José McDonald"), "José McDonald")  # respeta mayúsculas mixtas

    def test_utc_a_hora_local_venezuela(self):
        self.assertEqual(utc_a_local(datetime(2025, 3, 1, 2, 30)), datetime(2025, 2, 28, 22, 30))
        momento = utc_a_local(datetime(2025, 3, 1, 2, 30))
        self.assertEqual((fecha_key(momento), hora_key(momento)), (20250228, 22))

    def test_decimal(self):
        self.assertEqual(a_decimal(19.999), Decimal("20.00"))
        self.assertEqual(a_decimal("3.141"), Decimal("3.14"))
        self.assertEqual(a_decimal(None, Decimal("0")), Decimal("0"))


class TestHomologacion(unittest.TestCase):
    def test_ciudades(self):
        for alias in ("Mcbo", "maracaibo ", "MARACAIBO"):
            self.assertEqual(homologar_ciudad(alias), "Maracaibo")
        self.assertEqual(homologar_ciudad("Ccs"), "Caracas")

    def test_zonas_contra_catalogo_maestro(self):
        catalogo = CatalogoUbicaciones()
        catalogo.registrar("Maracaibo", "Circunvalación 2", "Zulia")
        self.assertEqual(catalogo.resolver("mcbo", "  CIRCUNVALACION   2", "MONGO"), ("Maracaibo", "Circunvalación 2"))
        # Una zona desconocida se acepta con formato de nombre propio
        self.assertEqual(catalogo.resolver("Caracas", "altamira", "MONGO"), ("Caracas", "Altamira"))
        self.assertEqual(len(catalogo.todas()), 2)

    def test_codigos_de_pago_y_estados(self):
        self.assertEqual(METODO_PAGO["mobile_payment"], METODO_PAGO["PAGO_MOVIL"])
        self.assertEqual(METODO_PAGO["cash"], "EFECTIVO")
        self.assertEqual(ESTADO_VIAJE["cancelado_conductor"], ESTADO_PEDIDO["rechazado_comercio"])
        self.assertEqual(ESTADO_VIAJE["completado"], ESTADO_PEDIDO["entregado"])


class TestIntegracionClientes(unittest.TestCase):
    def registro(self, fuente, **campos):
        base = {"sistema_origen": fuente, "id_origen": "1", "cedula": None, "nombre_completo": "X",
                "email": None, "telefono": None, "fecha_nacimiento": None, "ciudad_residencia": None,
                "zona_residencia": None, "fecha_registro": date(2025, 1, 1),
                "es_cliente_viajes": fuente == "VIAJES", "es_cliente_delivery": fuente == "DELIVERY",
                "fuente_principal": fuente}
        base.update(campos)
        return base

    def test_misma_cedula_es_el_mismo_cliente(self):
        v = self.registro("VIAJES", id_origen="10", cedula="V-1", nombre_completo="Ana Pérez",
                          email="ana@x.com", fecha_registro=date(2025, 5, 1))
        d = self.registro("DELIVERY", id_origen="abc", cedula="V-1", nombre_completo="Ana Perez",
                          telefono="+584140000000", fecha_registro=date(2024, 9, 1))
        tr_clientes.asignar_claves([v, d], {})
        cambios, mapa = tr_clientes.consolidar([d, v], {})
        self.assertEqual(len(cambios), 1)
        c = cambios[0]
        self.assertEqual(c["nombre_completo"], "Ana Pérez")         # prioridad a la app de viajes
        self.assertEqual(c["telefono"], "+584140000000")            # delivery completa lo que falta
        self.assertEqual(c["fecha_registro"], date(2024, 9, 1))     # la fecha más antigua
        self.assertTrue(c["es_cliente_viajes"] and c["es_cliente_delivery"])
        self.assertEqual(len(mapa), 2)                              # ambas cuentas trazadas

    def test_sin_cedula_se_integra_por_correo(self):
        v = self.registro("VIAJES", cedula="V-2", email="luis@x.com")
        d = self.registro("DELIVERY", id_origen="z", email="luis@x.com")
        tr_clientes.asignar_claves([v, d], {})
        self.assertEqual(d["clave_integracion"], "CED:V-2")

    def test_sin_cambios_no_reescribe(self):
        v = self.registro("VIAJES", cedula="V-3", email="a@b.com")
        tr_clientes.asignar_claves([v], {})
        cambios, _ = tr_clientes.consolidar([v], {})
        existentes = {"CED:V-3": {k: cambios[0][k] for k in tr_clientes.ATRIBUTOS}}
        cambios2, _ = tr_clientes.consolidar([v], existentes)
        self.assertEqual(cambios2, [])  # idempotencia a nivel de dimensión


if __name__ == "__main__":
    unittest.main()
