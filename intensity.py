"""Interfaz reservada para GMPE e intensidad estimada; no es una fuente SGC oficial."""


def estimate_intensity(*, magnitude: float, distance_km: float, **metadata: object) -> float:
    """Estimate intensity after a documented, validated GMPE is implemented."""
    raise NotImplementedError("Select and implement a documented GMPE before use")
