"""Errores propios de los casos de uso."""


class Cancelled(Exception):
    """La tarea se canceló a petición del usuario."""


class StemsUnavailable(Exception):
    """No están instaladas las dependencias de la separación en stems (la interfaz ofrece instalarlas)."""


class ProjectError(Exception):
    """No se pudo crear, importar o exportar un proyecto o un paquete (el texto se puede enseñar tal cual)."""


class AudioError(Exception):
    """No se pudo abrir o usar la tarjeta de audio (el texto se puede enseñar tal cual)."""


class TakeSaveError(Exception):
    """No se pudo guardar una toma del modo «Pulso» (disco lleno, carpeta que no se puede escribir…); el texto se puede enseñar tal cual.
    La toma no se pierde: su audio sigue donde estaba y se puede intentar de nuevo en otra carpeta."""
