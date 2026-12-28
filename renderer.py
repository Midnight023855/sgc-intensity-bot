"""Generación de PNG para eventos SGC.

Si no se entrega una grilla MMI válida, el archivo es solo una ficha
geográfica preliminar del epicentro y declara que NO hay intensidad calculada.
Nunca se dibujan anillos ni zonas de intensidad inventadas.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import matplotlib

# GitHub Actions no tiene pantalla; Agg genera PNG sin servidor gráfico.
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np


def _finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float, np.number))
        and not isinstance(value, (bool, np.bool_))
        and math.isfinite(float(value))
    )


def _validate_event(event: dict[str, Any]) -> dict[str, Any]:
    """Valida y normaliza los campos usados en la imagen."""
    if not isinstance(event, dict):
        raise ValueError("event debe ser un diccionario.")

    required_numbers = ("latitude", "longitude", "magnitude", "depth_km")
    for key in required_numbers:
        if key not in event or not _finite_number(event[key]):
            raise ValueError(f"El campo {key!r} debe ser un número finito.")

    latitude = float(event["latitude"])
    longitude = float(event["longitude"])
    if not -90 <= latitude <= 90:
        raise ValueError("Latitud fuera de rango.")
    if not -180 <= longitude <= 180:
        raise ValueError("Longitud fuera de rango.")
    if float(event["depth_km"]) < 0:
        raise ValueError("La profundidad no puede ser negativa.")

    return {
        "id": str(event.get("id") or "ID no disponible"),
        "latitude": latitude,
        "longitude": longitude,
        "magnitude": float(event["magnitude"]),
        "magnitude_type": str(event.get("magnitude_type") or "Magnitud"),
        "depth_km": float(event["depth_km"]),
        "place": str(event.get("place") or "Ubicación no informada"),
        "local_time": str(event.get("local_time") or "No disponible"),
        "utc_time": str(event.get("utc_time") or "No disponible"),
    }


def _validate_grid(intensity_grid: dict[str, Any]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Valida una grilla MMI: longitudes, latitudes y matriz mmi."""
    if not isinstance(intensity_grid, dict):
        raise ValueError("intensity_grid debe ser un diccionario o None.")

    try:
        longitudes = np.asarray(intensity_grid["longitudes"], dtype=float)
        latitudes = np.asarray(intensity_grid["latitudes"], dtype=float)
        mmi = np.asarray(intensity_grid["mmi"], dtype=float)
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(
            "La grilla requiere 'longitudes', 'latitudes' y 'mmi' numéricos."
        ) from exc

    if longitudes.ndim != 1 or latitudes.ndim != 1:
        raise ValueError("Las coordenadas de la grilla deben ser arreglos 1D.")
    if len(longitudes) < 2 or len(latitudes) < 2:
        raise ValueError("La grilla debe tener al menos 2 puntos por eje.")
    if not np.all(np.isfinite(longitudes)) or not np.all(np.isfinite(latitudes)):
        raise ValueError("Las coordenadas de la grilla deben ser finitas.")
    if np.any(np.diff(longitudes) <= 0) or np.any(np.diff(latitudes) <= 0):
        raise ValueError("Longitudes y latitudes deben estar estrictamente ordenadas.")
    if np.any((longitudes < -180) | (longitudes > 180)):
        raise ValueError("Longitud de grilla fuera de rango.")
    if np.any((latitudes < -90) | (latitudes > 90)):
        raise ValueError("Latitud de grilla fuera de rango.")
    if mmi.shape != (len(latitudes), len(longitudes)):
        raise ValueError("La matriz MMI debe tener forma (n_latitudes, n_longitudes).")
    if not np.all(np.isfinite(mmi)):
        raise ValueError("La matriz MMI contiene valores no finitos.")
    if np.any((mmi < 1.0) | (mmi > 12.0)):
        raise ValueError("Los valores MMI deben estar entre 1 y 12.")

    return longitudes, latitudes, mmi


def render_intensity_map(
    *,
    event: dict[str, Any],
    intensity_grid: dict[str, Any] | None = None,
    output_path: str,
) -> str:
    """Renderiza una imagen PNG y devuelve su ruta.

    intensity_grid:
        None: crea una ficha geográfica del epicentro, con aviso explícito
        de que no existe una estimación MMI disponible.
        dict: {"longitudes": [...], "latitudes": [...], "mmi": [[...], ...]}.
        La grilla debe proceder de un modelo científico validado; esta función
        solo la representa, no calcula intensidades.
    """
    details = _validate_event(event)
    destination = Path(output_path)
    if destination.suffix.lower() != ".png":
        raise ValueError("output_path debe terminar en .png.")
    destination.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(10, 8), dpi=160)
    fig.patch.set_facecolor("#f7f8fa")
    ax.set_facecolor("#eef2f5")

    has_intensity = intensity_grid is not None
    if has_intensity:
        longitudes, latitudes, mmi = _validate_grid(intensity_grid)
        mesh = ax.pcolormesh(
            longitudes,
            latitudes,
            mmi,
            shading="auto",
            cmap="viridis",
            vmin=1,
            vmax=12,
        )
        colorbar = fig.colorbar(mesh, ax=ax, pad=0.02, ticks=range(1, 13))
        colorbar.set_label("Intensidad estimada (MMI)")
        ax.set_xlim(float(longitudes.min()), float(longitudes.max()))
        ax.set_ylim(float(latitudes.min()), float(latitudes.max()))
        title = "MAPA DE INTENSIDAD ESTIMADA"
        status = "ESTIMACIÓN DE MODELO — NO ES UN DATO OFICIAL DEL SGC"
    else:
        # Ventana geográfica ilustrativa alrededor del epicentro; no representa
        # alcance de sacudida ni una zona de intensidad.
        lat_pad = 0.35
        lon_pad = min(0.6, 0.35 / max(math.cos(math.radians(details["latitude"])), 0.2))
        ax.set_xlim(
            max(-180, details["longitude"] - lon_pad),
            min(180, details["longitude"] + lon_pad),
        )
        ax.set_ylim(
            max(-90, details["latitude"] - lat_pad),
            min(90, details["latitude"] + lat_pad),
        )
        title = "EVENTO SÍSMICO — VISTA PRELIMINAR"
        status = "SIN ESTIMACIÓN MMI — MODELO CIENTÍFICO PENDIENTE"

    ax.scatter(
        [details["longitude"]],
        [details["latitude"]],
        marker="*",
        s=260,
        color="#d62728",
        edgecolors="white",
        linewidths=1.4,
        zorder=5,
        label="Epicentro",
    )
    ax.annotate(
        "Epicentro",
        (details["longitude"], details["latitude"]),
        xytext=(9, 10),
        textcoords="offset points",
        fontsize=9,
        color="#20252b",
        weight="bold",
    )

    ax.set_xlabel("Longitud")
    ax.set_ylabel("Latitud")
    ax.grid(True, linestyle=":", linewidth=0.7, alpha=0.65)
    ax.ticklabel_format(useOffset=False, style="plain")
    ax.set_title(title, loc="left", fontsize=15, weight="bold", pad=16)

    info = (
        f"{details['place']}\n"
        f"{details['magnitude_type']} {details['magnitude']:.1f}  |  "
        f"Profundidad: {details['depth_km']:.1f} km\n"
        f"Lat: {details['latitude']:.5f}  Lon: {details['longitude']:.5f}\n"
        f"Hora local: {details['local_time']}  |  UTC: {details['utc_time']}\n"
        f"ID: {details['id']}"
    )
    fig.text(
        0.10,
        0.035,
        info,
        ha="left",
        va="bottom",
        fontsize=8.5,
        color="#252a30",
    )
    fig.text(
        0.10,
        0.015,
        status,
        ha="left",
        va="bottom",
        fontsize=8,
        weight="bold",
        color="#9b3b16" if not has_intensity else "#315d45",
    )
    fig.subplots_adjust(left=0.10, right=0.91, top=0.88, bottom=0.25)
    fig.savefig(
        destination,
        format="png",
        dpi=160,
        bbox_inches="tight",
        facecolor=fig.get_facecolor(),
        metadata={"Title": title, "Description": status},
    )
    plt.close(fig)

    if not destination.is_file() or destination.stat().st_size == 0:
        raise RuntimeError("No se pudo crear el PNG.")
    return str(destination)
