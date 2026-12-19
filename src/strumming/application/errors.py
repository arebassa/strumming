"""Errores propios de los casos de uso."""


class Cancelled(Exception):
    """La tarea se canceló a petición del usuario."""


class StemsUnavailable(Exception):
    """No están instaladas las dependencias de la separación en stems (la interfaz ofrece instalarlas)."""


class ProjectError(Exception):
    """No se pudo crear, importar o exportar un proyecto o un paquete (el texto se puede enseñar tal cual)."""


class AudioError(Exception):
    """No se pudo abrir o usar la tarjeta de audio (el texto se puede enseñar tal cual)."""
