"""Monitor SGC: consulta el feed GeoJSON y detecta eventos nuevos.

Esta fase solo valida y lista candidatos. No calcula intensidades, no genera
mapas y no envía mensajes. Los IDs NO se marcan como procesados hasta que el
flujo completo (cálculo, mapa y entrega) termine correctamente.
"""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

FEED_URL = os.getenv("SGC_FEED_URL", "https://sesnaquake.pages.dev/api/sgc")
STATE_FILE = Path(os.getenv("SGC_STATE_FILE", "processed_events.json"))
REQUEST_TIMEOUT_SECONDS = 20
USER_AGENT = "SGC-Intensity-Bot/0.1 (+https://github.com/Midnight023855/sgc-intensity-bot)"


class FeedError(RuntimeError):
    """Error al consultar o interpretar el feed."""


def fetch_feed() -> dict[str, Any]:
    """Descarga y devuelve el FeatureCollection del feed SGC."""
    request = Request(
        FEED_URL,
        headers={
            "Accept": "application/geo+json, application/json",
            "User-Agent": USER_AGENT,
        },
    )

    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            status = getattr(response, "status", 200)
            if status != 200:
                raise FeedError(f"El feed respondió HTTP {status}.")
            raw_data = response.read()
    except HTTPError as exc:
        raise FeedError(f"Error HTTP {exc.code} al consultar el feed.") from exc
    except URLError as exc:
        raise FeedError(f"No se pudo conectar con el feed: {exc.reason}") from exc
    except TimeoutError as exc:
        raise FeedError("La consulta al feed agotó el tiempo de espera.") from exc

    try:
        payload = json.loads(raw_data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FeedError("El feed no devolvió JSON UTF-8 válido.") from exc

    if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
        raise FeedError("La respuesta no tiene formato GeoJSON FeatureCollection.")

    if not isinstance(payload.get("features"), list):
        raise FeedError("El campo 'features' no existe o no es una lista.")

    return payload


def load_processed_ids() -> set[str]:
    """Lee los IDs ya completados; un archivo ausente equivale a estado vacío."""
    if not STATE_FILE.exists():
        return set()

    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise FeedError(f"No se pudo leer {STATE_FILE}: {exc}") from exc

    ids = state.get("processed_event_ids") if isinstance(state, dict) else None
    if not isinstance(ids, list) or not all(isinstance(item, str) for item in ids):
        raise FeedError(
            f"{STATE_FILE} debe contener una lista 'processed_event_ids' de textos."
        )

    return set(ids)


def _finite_number(value: Any) -> bool:
    """True solo para números reales finitos; bool no cuenta como número."""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def validate_feature(feature: Any) -> dict[str, Any] | None:
    """Normaliza un Feature SGC. Devuelve None si faltan datos esenciales."""
    if not isinstance(feature, dict) or feature.get("type") != "Feature":
        return None

    event_id = feature.get("id")
    geometry = feature.get("geometry")
    properties = feature.get("properties")

    if not isinstance(event_id, (str, int)) or not str(event_id).strip():
        return None
    if not isinstance(geometry, dict) or geometry.get("type") != "Point":
        return None
    if not isinstance(properties, dict):
        return None

    coordinates = geometry.get("coordinates")
    if not isinstance(coordinates, list) or len(coordinates) < 3:
        return None

    longitude, latitude, depth_km = coordinates[:3]
    magnitude = properties.get("mag")

    if not all(_finite_number(value) for value in (longitude, latitude, depth_km, magnitude)):
        return None
    if not (-180 <= longitude <= 180 and -90 <= latitude <= 90 and depth_km >= 0):
        return None

    return {
        "id": str(event_id),
        "longitude": float(longitude),
        "latitude": float(latitude),
        "depth_km": float(depth_km),
        "magnitude": float(magnitude),
        "magnitude_type": str(properties.get("magType") or "No especificado"),
        "place": str(properties.get("place") or "Ubicación no informada"),
        "utc_time": str(properties.get("utcTime") or ""),
        "local_time": str(properties.get("localTime") or ""),
        "agency": str(properties.get("agency") or "SGC"),
    }


def find_new_events(payload: dict[str, Any], processed_ids: set[str]) -> list[dict[str, Any]]:
    """Devuelve todos los eventos válidos aún no completados, sin filtro de magnitud."""
    new_events: list[dict[str, Any]] = []
    seen_in_feed: set[str] = set()

    for feature in payload["features"]:
        event = validate_feature(feature)
        if event is None:
            print("AVISO: se omitió un Feature con campos ausentes o inválidos.")
            continue

        event_id = event["id"]
        if event_id in processed_ids or event_id in seen_in_feed:
            continue

        seen_in_feed.add(event_id)
        new_events.append(event)

    return new_events


def main() -> int:
    print(f"Consultando feed SGC: {FEED_URL}")

    try:
        payload = fetch_feed()
        processed_ids = load_processed_ids()
        events = find_new_events(payload, processed_ids)
    except FeedError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Eventos recibidos: {len(payload['features'])}")
    print(f"Eventos nuevos válidos: {len(events)}")

    if not events:
        print("No hay eventos nuevos para procesar.")
        return 0

    for event in events:
        print(
            "CANDIDATO | "
            f"ID={event['id']} | "
            f"M{event['magnitude']:.1f} {event['magnitude_type']} | "
            f"profundidad={event['depth_km']:.1f} km | "
            f"lat={event['latitude']:.5f}, lon={event['longitude']:.5f} | "
            f"lugar={event['place']} | "
            f"UTC={event['utc_time'] or 'no disponible'}"
        )

    print(
        "Modo de preparación: los eventos solo se listaron. "
        "No se marcaron como procesados porque aún faltan el cálculo GMPE, "
        "la generación del mapa y la entrega a Telegram."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
