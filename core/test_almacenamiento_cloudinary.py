"""
Pruebas del almacenamiento en Cloudinary, con el SDK simulado (sin red ni credenciales).

Verifican que la clase cumple la API de almacenamiento de Django: el nombre único,
los identificadores sin extensión, la URL con formato, y que una foto inexistente no rompe.
"""

from unittest import mock

from cloudinary.exceptions import NotFound
from django.core.files.base import ContentFile
from django.test import SimpleTestCase

from core.almacenamiento_cloudinary import MediaCloudinaryStorage


class AlmacenamientoCloudinaryTests(SimpleTestCase):

    def setUp(self):
        self.storage = MediaCloudinaryStorage()

    def test_nombre_disponible_conserva_carpeta_y_extension_y_es_unico(self):
        a = self.storage.get_available_name("publicaciones/foto.webp")
        b = self.storage.get_available_name("publicaciones/foto.webp")
        self.assertTrue(a.startswith("publicaciones/foto_") and a.endswith(".webp"))
        self.assertNotEqual(a, b)

    def test_guardar_sube_a_cloudinary_sin_sobrescribir(self):
        with mock.patch("cloudinary.uploader.upload") as subir:
            nombre = self.storage.save("publicaciones/foto.webp", ContentFile(b"datos"))
        self.assertTrue(nombre.startswith("publicaciones/foto_"))
        args, kwargs = subir.call_args
        self.assertEqual(kwargs["resource_type"], "image")
        self.assertFalse(kwargs["overwrite"])
        self.assertTrue(kwargs["public_id"].startswith("publicaciones/foto_"))
        self.assertFalse(kwargs["public_id"].endswith(".webp"))

    def test_url_usa_el_identificador_sin_extension_y_conserva_el_formato(self):
        with mock.patch("cloudinary.utils.cloudinary_url", return_value=("https://res.example/x.webp", {})) as url:
            resultado = self.storage.url("publicaciones/foto_ab12cd34.webp")
        self.assertEqual(resultado, "https://res.example/x.webp")
        _, kwargs = url.call_args
        self.assertEqual(kwargs["format"], "webp")
        self.assertTrue(kwargs["secure"])

    def test_exists_es_falso_si_cloudinary_no_tiene_la_imagen(self):
        with mock.patch("cloudinary.api.resource", side_effect=NotFound("no")):
            self.assertFalse(self.storage.exists("publicaciones/no_existe.webp"))

    def test_exists_es_verdadero_si_la_imagen_existe(self):
        with mock.patch("cloudinary.api.resource", return_value={"public_id": "x"}):
            self.assertTrue(self.storage.exists("publicaciones/si.webp"))

    def test_borrar_usa_el_identificador_sin_extension(self):
        with mock.patch("cloudinary.uploader.destroy") as borrar:
            self.storage.delete("publicaciones/foto.webp")
        args, kwargs = borrar.call_args
        self.assertEqual(args[0], "publicaciones/foto")
        self.assertEqual(kwargs["resource_type"], "image")

    def test_tamano_viene_de_cloudinary(self):
        with mock.patch("cloudinary.api.resource", return_value={"bytes": 1234}):
            self.assertEqual(self.storage.size("publicaciones/foto.webp"), 1234)

    def test_listdir_devuelve_archivos_con_extension(self):
        respuesta = {"resources": [
            {"public_id": "publicaciones/foto_ab12cd34", "format": "webp"},
            {"public_id": "publicaciones/otra_ff00ee11", "format": "jpg"},
        ]}
        with mock.patch("cloudinary.api.resources", return_value=respuesta):
            carpetas, archivos = self.storage.listdir("publicaciones")
        self.assertEqual(carpetas, [])
        self.assertEqual(archivos, ["foto_ab12cd34.webp", "otra_ff00ee11.jpg"])
