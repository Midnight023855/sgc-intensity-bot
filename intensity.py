"""Herramientas y controles para intensidad sísmica estimada.

No contiene una ecuación de atenuación inventada. El modelo regional NoSAm
Crustal GMM (Arteta et al., 2023) predice PGA/SA para sismos corticales,
pero requiere Mw, distancia de ruptura y parámetros de sitio. El feed SGC
proporciona MLr y coordenadas puntuales, por lo que no basta para aplicarlo
directamente ni para convertir el resultado a MMI.

Esta fase calcula distancias geométricas y comprueba elegibilidad. No genera
valores de intensidad hasta implementar el GMM y una GMICE documentada.
"""

from __future__ import annotations

from dataclasses import dataclass
import math

EARTH_RADIUS_KM = 6371.0

# Rango de aplicación publicado para NoSAm Crustal GMM.
NOSAM_MIN_MW = 4.5
NOSAM_MAX_MW = 8.0
NOSAM_MIN_RRUP_KM = 5.0
NOSAM_MAX_RRUP_KM = 350.0
NOSAM_MAX_DEPTH_KM = 60.0


@dataclass(frozen=True)
class ModelCheck:
    """Resultado de comprobar si los datos cumplen los requisitos del modelo."""

    eligible: bool
    model: str
    reasons: tuple[str, ...]


def _finite_number(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def epicentral_distance_km(
    event_latitude: float,
    event_longitude: float,
    site_latitude: float,
    site_longitude: float,
) -> float:
    """Distancia horizontal epicentral mediante Haversine, en kilómetros."""
    values = (event_latitude, event_longitude, site_latitude, site_longitude)
    if not all(_finite_number(value) for value in values):
        raise ValueError("Todas las coordenadas deben ser números finitos.")
    if not (-90 <= event_latitude <= 90 and -90 <= site_latitude <= 90):
        raise ValueError("Latitud fuera de rango.")
    if not (-180 <= event_longitude <= 180 and -180 <= site_longitude <= 180):
        raise ValueError("Longitud fuera de rango.")

    lat1 = math.radians(event_latitude)
    lat2 = math.radians(site_latitude)
    delta_lat = lat2 - lat1
    delta_lon = math.radians(site_longitude - event_longitude)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2) ** 2
    )
    a = min(1.0, max(0.0, a))
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def hypocentral_distance_km(epicentral_km: float, depth_km: float) -> float:
    """Distancia hipocentral aproximada para diagnóstico; no equivale a Rrup."""
    if not _finite_number(epicentral_km) or epicentral_km < 0:
        raise ValueError("La distancia epicentral debe ser finita y no negativa.")
    if not _finite_number(depth_km) or depth_km < 0:
        raise ValueError("La profundidad debe ser finita y no negativa.")
    return math.hypot(epicentral_km, depth_km)


def check_nosam_crustal_eligibility(
    *,
    magnitude: float,
    magnitude_type: str,
    depth_km: float,
    rupture_distance_km: float | None,
    site_category: str | None,
    volcanic_path_km: float | None,
) -> ModelCheck:
    """Comprueba requisitos básicos del NoSAm Crustal GMM.

    No convierte ML/MLr a Mw ni sustituye Rrup por distancia hipocentral.
    La categoría de sitio y la trayectoria volcánica deben proceder de datos
    documentados, no de valores arbitrarios.
    """
    reasons: list[str] = []

    if not _finite_number(magnitude):
        reasons.append("La magnitud no es un número finito.")
    elif magnitude_type.strip().upper() not in {"MW", "MWW", "MWC", "MWB", "MWS"}:
        reasons.append(
            f"El modelo requiere Mw; el feed informa {magnitude_type or 'tipo desconocido'}. "
            "No se realizará una conversión MLr→Mw inventada."
        )
    elif not NOSAM_MIN_MW <= magnitude <= NOSAM_MAX_MW:
        reasons.append(
            f"Magnitud fuera del rango publicado Mw {NOSAM_MIN_MW:.1f}–{NOSAM_MAX_MW:.1f}."
        )

    if not _finite_number(depth_km) or depth_km < 0:
        reasons.append("Profundidad inválida.")
    elif depth_km > NOSAM_MAX_DEPTH_KM:
        reasons.append(
            f"Profundidad superior al máximo de referencia de {NOSAM_MAX_DEPTH_KM:.0f} km."
        )

    if rupture_distance_km is None:
        reasons.append(
            "Falta Rrup (distancia a la ruptura); no se puede sustituir automáticamente "
            "por distancia epicentral o hipocentral."
        )
    elif not _finite_number(rupture_distance_km):
        reasons.append("Rrup debe ser un número finito.")
    elif not NOSAM_MIN_RRUP_KM <= rupture_distance_km <= NOSAM_MAX_RRUP_KM:
        reasons.append(
            f"Rrup fuera del rango publicado {NOSAM_MIN_RRUP_KM:.0f}–"
            f"{NOSAM_MAX_RRUP_KM:.0f} km."
        )

    if not site_category:
        reasons.append("Falta la categoría de sitio requerida por el modelo.")
    if volcanic_path_km is None:
        reasons.append("Falta la longitud documentada de trayectoria por zona volcánica.")
    elif not _finite_number(volcanic_path_km) or volcanic_path_km < 0:
        reasons.append("La trayectoria volcánica debe ser finita y no negativa.")

    return ModelCheck(
        eligible=not reasons,
        model="NoSAm Crustal GMM (Arteta et al., 2023)",
        reasons=tuple(reasons),
    )


def estimate_intensity(**_kwargs: object) -> float:
    """Punto de entrada reservado para GMM + GMICE, aún no implementados."""
    raise NotImplementedError(
        "No se calcula MMI todavía: falta implementar el GMM validado y una "
        "relación GMICE documentada. No se deben publicar intensidades ficticias."
    )
