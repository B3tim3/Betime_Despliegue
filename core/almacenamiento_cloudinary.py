"""
Almacenamiento de las imágenes subidas (publicaciones, actividades, equipo) en Cloudinary.

Por qué existe: en Render el disco del servidor se borra en cada redespliegue y Django no
sirve /media/ cuando DEBUG es False. Guardar las fotos en Cloudinary resuelve las dos cosas:
cada foto tiene una URL pública propia y no depende del servidor.

Cómo funciona: implementa la API de almacenamiento de Django (save, open, exists, delete,
url, size, listdir). Así el código de core/services/imagenes.py y de los comandos de
optimización y limpieza no cambia.

Decisiones:
  - El nombre del archivo se hace único con un sufijo aleatorio (get_available_name). Así
    no hay que consultar Cloudinary antes de cada subida, y la API de administración
    (límite de peticiones por hora en el plan gratuito) queda para lo que realmente lo necesita.
  - Las credenciales salen de la variable de entorno CLOUDINARY_URL (la lee el SDK). Nunca
    van en el repositorio.
"""

import os
import urllib.request
import uuid

import cloudinary
import cloudinary.api
import cloudinary.uploader
import cloudinary.utils
from cloudinary.exceptions import NotFound
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible

TIPO_RECURSO = "image"


@deconstructible
class MediaCloudinaryStorage(Storage):

    @staticmethod
    def _public_id(name):
        """'publicaciones/foto.webp' -> 'publicaciones/foto' (Cloudinary no guarda la extensión en el id)."""
        return os.path.splitext(name)[0].replace("\\", "/")

    @staticmethod
    def _formato(name):
        return os.path.splitext(name)[1].lstrip(".").lower()

    def get_available_name(self, name, max_length=None):
        stem, ext = os.path.splitext(name)
        return f"{stem}_{uuid.uuid4().hex[:8]}{ext}"

    def _save(self, name, content):
        content.seek(0)
        cloudinary.uploader.upload(
            content,
            public_id=self._public_id(name),
            resource_type=TIPO_RECURSO,
            overwrite=False,
            unique_filename=False,
            use_filename=False,
        )
        return name

    def _open(self, name, mode="rb"):
        with urllib.request.urlopen(self.url(name), timeout=15) as respuesta:
            return ContentFile(respuesta.read(), name=name)

    def delete(self, name):
        cloudinary.uploader.destroy(self._public_id(name), resource_type=TIPO_RECURSO, invalidate=True)

    def exists(self, name):
        try:
            cloudinary.api.resource(self._public_id(name), resource_type=TIPO_RECURSO)
            return True
        except NotFound:
            return False

    def size(self, name):
        return cloudinary.api.resource(self._public_id(name), resource_type=TIPO_RECURSO)["bytes"]

    def url(self, name):
        url, _ = cloudinary.utils.cloudinary_url(
            self._public_id(name),
            resource_type=TIPO_RECURSO,
            secure=True,
            format=self._formato(name) or None,
        )
        return url

    def listdir(self, path):
        """Solo devuelve archivos (Cloudinary no tiene carpetas reales en este uso)."""
        prefijo = (path.rstrip("/") + "/") if path else ""
        resultado = cloudinary.api.resources(type="upload", resource_type=TIPO_RECURSO, prefix=prefijo, max_results=500)
        nombres = []
        for recurso in resultado.get("resources", []):
            base = recurso["public_id"][len(prefijo):]
            nombres.append(f"{base}.{recurso['format']}")
        return [], nombres
