"""Esquema normalizado, taxonomía, geocodificador y deduplicación para EventJach v3."""

from __future__ import annotations

import math
import re
import unicodedata
from datetime import date, timedelta
from typing import Any

# Punto de referencia: Caballito (Av. Rivadavia y Av. Acoyte)
CABALLITO_LAT = -34.6186
CABALLITO_LNG = -58.4365

CATEGORIES = {
    "deportivo": {
        "label": "Deportivo",
        "subcategories": {
            "trail": "Trail / Montaña",
            "running": "Running / Calle",
            "trekking": "Trekking / Travesías",
            "espectador": "Deportes espectador",
        },
    },
    "cine": {
        "label": "Cine",
        "subcategories": {
            "independiente": "Independiente / Autor",
            "ciclos": "Clásicos / Ciclos",
            "festivales_cine": "Festivales de cine",
            "aire_libre": "Cineclubs / Aire libre",
        },
    },
    "teatro": {
        "label": "Teatro",
        "subcategories": {
            "off": "Off / Independiente",
            "comercial": "Comercial / Corrientes",
            "publico": "Público / CTBA",
            "performance": "Stand-up / Performance",
        },
    },
    "recital": {
        "label": "Recitales",
        "subcategories": {
            "main": "Main / Estadios",
            "salas": "Salas medianas",
            "under": "Under / Clubes",
            "jazz_autor": "Jazz / Autor",
        },
    },
    "eventos": {
        "label": "Festivales, Expos y Eventos",
        "subcategories": {
            "festival": "Festivales",
            "exposicion": "Exposiciones / Museos",
            "feria": "Ferias / Cultura",
            "especial": "Charlas / Especiales",
        },
    },
}

# Deportes explícitamente excluidos por preferencia del usuario
EXCLUDED_SPORTS_RE = re.compile(
    r"\b(mtb|mountain\s*bike|ciclismo|bicicleta|bici|gravel|kayak|remo|canotaje|paddle|sup|"
    r"triatl[oó]n|duatl[oó]n|ironman|aguas\s*abiertas|nataci[oó]n|nadar|swimrun)\b",
    re.I,
)

# Base de geocodificación ordenada por especificidad:
# clave normalizada -> (lat, lng, zone, neighborhood_or_city, province, precision)
# precision: "venue" (edificio exacto), "neighborhood" (barrio), "city" (localidad/ciudad)
GEO_LOOKUP: list[tuple[str, tuple[float, float, str, str, str, str]]] = [
    # Caballito (prioridad máxima · direcciones exactas)
    ("anfiteatro del parque centenario", (-34.6085, -58.4357, "CABA", "Caballito", "CABA", "venue")),
    ("anfiteatro parque centenario", (-34.6085, -58.4357, "CABA", "Caballito", "CABA", "venue")),
    ("anfiteatro eva peron", (-34.6085, -58.4357, "CABA", "Caballito", "CABA", "venue")),
    ("el anfi", (-34.6085, -58.4357, "CABA", "Caballito", "CABA", "venue")),
    ("predio ferro", (-34.6184, -58.4475, "CABA", "Caballito", "CABA", "venue")),
    ("microestadio de ferro", (-34.6184, -58.4475, "CABA", "Caballito", "CABA", "venue")),
    ("estadio ferro", (-34.6184, -58.4475, "CABA", "Caballito", "CABA", "venue")),
    ("el piso", (-34.6119, -58.4418, "CABA", "Caballito", "CABA", "venue")),
    ("parque centenario", (-34.6065, -58.4357, "CABA", "Caballito", "CABA", "venue")),
    ("parque rivadavia", (-34.6180, -58.4332, "CABA", "Caballito", "CABA", "venue")),
    # Nuevos venues solicitados + venues clave CABA (coordenadas puerta a puerta)
    ("chacarerean", (-34.5829, -58.4366, "CABA", "Palermo", "CABA", "venue")),
    ("paseo la plaza", (-34.6046, -58.3905, "CABA", "San Nicolás", "CABA", "venue")),
    ("cultural san martin", (-34.6054, -58.3886, "CABA", "San Nicolás", "CABA", "venue")),
    ("centro cultural san martin", (-34.6054, -58.3886, "CABA", "San Nicolás", "CABA", "venue")),
    ("palacio libertad", (-34.6035, -58.3694, "CABA", "San Nicolás", "CABA", "venue")),
    ("cck", (-34.6035, -58.3694, "CABA", "San Nicolás", "CABA", "venue")),
    ("usina del arte", (-34.6285, -58.3563, "CABA", "La Boca", "CABA", "venue")),
    ("microteatro", (-34.5931, -58.4375, "CABA", "Villa Crespo", "CABA", "venue")),
    ("camarin de las musas", (-34.5994, -58.4148, "CABA", "Almagro", "CABA", "venue")),
    ("mario bravo 960", (-34.5994, -58.4148, "CABA", "Almagro", "CABA", "venue")),
    ("movistar arena", (-34.5944, -58.4479, "CABA", "Villa Crespo", "CABA", "venue")),
    ("estadio river", (-34.5453, -58.4498, "CABA", "Núñez", "CABA", "venue")),
    ("river plate", (-34.5453, -58.4498, "CABA", "Núñez", "CABA", "venue")),
    ("estadio malvinas argentinas", (-34.5995, -58.4727, "CABA", "La Paternal", "CABA", "venue")),
    ("estadio velez", (-34.6354, -58.5207, "CABA", "Liniers", "CABA", "venue")),
    ("estadio huracan", (-34.6435, -58.3965, "CABA", "Parque Patricios", "CABA", "venue")),
    ("estadio obras", (-34.5457, -58.4596, "CABA", "Núñez", "CABA", "venue")),
    ("luna park", (-34.6022, -58.3688, "CABA", "San Nicolás", "CABA", "venue")),
    ("autodromo", (-34.6943, -58.4593, "CABA", "Villa Riachuelo", "CABA", "venue")),
    ("lawn tennis", (-34.5656, -58.4316, "CABA", "Palermo", "CABA", "venue")),
    ("the roxy live", (-34.5865, -58.4379, "CABA", "Palermo", "CABA", "venue")),
    ("roxy live", (-34.5865, -58.4379, "CABA", "Palermo", "CABA", "venue")),
    ("niceto", (-34.5868, -58.4375, "CABA", "Palermo", "CABA", "venue")),
    ("humboldt", (-34.5868, -58.4375, "CABA", "Palermo", "CABA", "venue")),
    ("c art media", (-34.5880, -58.4487, "CABA", "Chacarita", "CABA", "venue")),
    ("complejo art media", (-34.5880, -58.4487, "CABA", "Chacarita", "CABA", "venue")),
    ("vorterix", (-34.5763, -58.4517, "CABA", "Colegiales", "CABA", "venue")),
    ("teatro flores", (-34.6291, -58.4631, "CABA", "Flores", "CABA", "venue")),
    ("el teatro flores", (-34.6291, -58.4631, "CABA", "Flores", "CABA", "venue")),
    ("teatro gran rivadavia", (-34.6327, -58.4856, "CABA", "Floresta", "CABA", "venue")),
    ("konex", (-34.6064, -58.4106, "CABA", "Abasto", "CABA", "venue")),
    ("uniclub", (-34.6022, -58.4124, "CABA", "Abasto", "CABA", "venue")),
    ("la tangente", (-34.5835, -58.4397, "CABA", "Palermo", "CABA", "venue")),
    ("bebop", (-34.5880, -58.4293, "CABA", "Palermo", "CABA", "venue")),
    ("makena", (-34.5855, -58.4368, "CABA", "Palermo", "CABA", "venue")),
    ("strummer", (-34.5881, -58.4337, "CABA", "Palermo", "CABA", "venue")),
    ("lucille", (-34.5844, -58.4389, "CABA", "Palermo", "CABA", "venue")),
    ("deseo", (-34.5889, -58.4514, "CABA", "Chacarita", "CABA", "venue")),
    ("roseti", (-34.5864, -58.4547, "CABA", "Chacarita", "CABA", "venue")),
    ("casa brandon", (-34.6010, -58.4383, "CABA", "Villa Crespo", "CABA", "venue")),
    ("club cultural bula", (-34.6001, -58.4165, "CABA", "Almagro", "CABA", "venue")),
    ("club social 911", (-34.6019, -58.4167, "CABA", "Almagro", "CABA", "venue")),
    ("el teatrito", (-34.6054, -58.3917, "CABA", "San Nicolás", "CABA", "venue")),
    ("teatro xirgu", (-34.6182, -58.3755, "CABA", "San Telmo", "CABA", "venue")),
    ("punta carrasco", (-34.5648, -58.4043, "CABA", "Palermo", "CABA", "venue")),
    ("cafe berlin", (-34.5999, -58.5037, "CABA", "Villa Devoto", "CABA", "venue")),
    ("groove", (-34.5815, -58.4239, "CABA", "Palermo", "CABA", "venue")),
    ("la trastienda", (-34.6143, -58.3712, "CABA", "San Telmo", "CABA", "venue")),
    ("teatro gran rex", (-34.6034, -58.3788, "CABA", "San Nicolás", "CABA", "venue")),
    ("gran rex", (-34.6034, -58.3788, "CABA", "San Nicolás", "CABA", "venue")),
    ("teatro opera", (-34.6036, -58.3790, "CABA", "San Nicolás", "CABA", "venue")),
    ("teatro coliseo", (-34.5964, -58.3834, "CABA", "Retiro", "CABA", "venue")),
    ("teatro colon", (-34.6011, -58.3831, "CABA", "San Nicolás", "CABA", "venue")),
    ("teatro san martin", (-34.6041, -58.3886, "CABA", "San Nicolás", "CABA", "venue")),
    ("sala lugones", (-34.6041, -58.3886, "CABA", "San Nicolás", "CABA", "venue")),
    ("multiteatro", (-34.6041, -58.3849, "CABA", "San Nicolás", "CABA", "venue")),
    ("multitabaris", (-34.6037, -58.3783, "CABA", "San Nicolás", "CABA", "venue")),
    ("politeama", (-34.6045, -58.3879, "CABA", "San Nicolás", "CABA", "venue")),
    ("teatro liceo", (-34.6095, -58.3876, "CABA", "Montserrat", "CABA", "venue")),
    ("metropolitan", (-34.6042, -58.3855, "CABA", "San Nicolás", "CABA", "venue")),
    ("teatro picadero", (-34.6050, -58.3935, "CABA", "Balvanera", "CABA", "venue")),
    ("dumont 4040", (-34.5859, -58.4461, "CABA", "Chacarita", "CABA", "venue")),
    ("timbre 4", (-34.6219, -58.4163, "CABA", "Boedo", "CABA", "venue")),
    ("espacio callejon", (-34.6020, -58.4177, "CABA", "Almagro", "CABA", "venue")),
    ("hasta trilce", (-34.6143, -58.4148, "CABA", "Almagro", "CABA", "venue")),
    ("porton de sanchez", (-34.6079, -58.4127, "CABA", "Almagro", "CABA", "venue")),
    ("excentrico de la 18", (-34.5974, -58.4317, "CABA", "Villa Crespo", "CABA", "venue")),
    ("estacion almagro", (-34.6085, -58.4198, "CABA", "Almagro", "CABA", "venue")),
    ("arthaus", (-34.6069, -58.3728, "CABA", "San Nicolás", "CABA", "venue")),
    ("casa fernandez blanco", (-34.6104, -58.3863, "CABA", "Montserrat", "CABA", "venue")),
    ("cc 25 de mayo", (-34.5761, -58.4847, "CABA", "Villa Urquiza", "CABA", "venue")),
    ("nave01", (-34.5892, -58.4489, "CABA", "Chacarita", "CABA", "venue")),
    ("malba puertos", (-34.3418, -58.7385, "AMBA / Zona Norte", "Escobar", "Buenos Aires", "venue")),
    ("malba", (-34.5769, -58.4034, "CABA", "Palermo", "CABA", "venue")),
    ("bellas artes", (-34.5840, -58.3930, "CABA", "Recoleta", "CABA", "venue")),
    ("mnba", (-34.5840, -58.3930, "CABA", "Recoleta", "CABA", "venue")),
    ("museo moderno", (-34.6223, -58.3705, "CABA", "San Telmo", "CABA", "venue")),
    ("centro cultural recoleta", (-34.5863, -58.3917, "CABA", "Recoleta", "CABA", "venue")),
    ("cc recoleta", (-34.5863, -58.3917, "CABA", "Recoleta", "CABA", "venue")),
    ("casa nacional del bicentenario", (-34.5971, -58.3941, "CABA", "Recoleta", "CABA", "venue")),
    ("la rural", (-34.5784, -58.4208, "CABA", "Palermo", "CABA", "venue")),
    ("gaumont", (-34.6091, -58.3895, "CABA", "Congreso", "CABA", "venue")),
    ("cine cosmos", (-34.6046, -58.3963, "CABA", "Balvanera", "CABA", "venue")),
    ("museo del cine", (-34.6299, -58.3621, "CABA", "La Boca", "CABA", "venue")),
    ("biblioteca nacional", (-34.5843, -58.3982, "CABA", "Recoleta", "CABA", "venue")),
    ("centro de convenciones", (-34.5831, -58.3902, "CABA", "Recoleta", "CABA", "venue")),
    ("obelisco", (-34.6037, -58.3816, "CABA", "San Nicolás", "CABA", "venue")),
    ("bosques de palermo", (-34.5720, -58.4148, "CABA", "Palermo", "CABA", "venue")),
    ("parque sarmiento", (-34.5567, -58.5008, "CABA", "Saavedra", "CABA", "venue")),
    ("puerto madero", (-34.6118, -58.3635, "CABA", "Puerto Madero", "CABA", "venue")),
    ("tecnopolis", (-34.5582, -58.5067, "AMBA / Zona Norte", "Villa Martelli", "Buenos Aires", "venue")),
    # Barrios CABA genéricos
    ("caballito", (-34.6186, -58.4365, "CABA", "Caballito", "CABA", "neighborhood")),
    ("almagro", (-34.6095, -58.4205, "CABA", "Almagro", "CABA", "neighborhood")),
    ("boedo", (-34.6286, -58.4178, "CABA", "Boedo", "CABA", "neighborhood")),
    ("villa crespo", (-34.5993, -58.4422, "CABA", "Villa Crespo", "CABA", "neighborhood")),
    ("chacarita", (-34.5880, -58.4544, "CABA", "Chacarita", "CABA", "neighborhood")),
    ("colegiales", (-34.5754, -58.4508, "CABA", "Colegiales", "CABA", "neighborhood")),
    ("palermo", (-34.5819, -58.4247, "CABA", "Palermo", "CABA", "neighborhood")),
    ("recoleta", (-34.5889, -58.3933, "CABA", "Recoleta", "CABA", "neighborhood")),
    ("belgrano", (-34.5627, -58.4583, "CABA", "Belgrano", "CABA", "neighborhood")),
    ("nunez", (-34.5446, -58.4631, "CABA", "Núñez", "CABA", "neighborhood")),
    ("san telmo", (-34.6212, -58.3731, "CABA", "San Telmo", "CABA", "neighborhood")),
    ("abasto", (-34.6036, -58.4108, "CABA", "Abasto", "CABA", "neighborhood")),
    ("flores", (-34.6289, -58.4628, "CABA", "Flores", "CABA", "neighborhood")),
    ("corrientes", (-34.6040, -58.3850, "CABA", "Centro", "CABA", "neighborhood")),
    # AMBA / Zona Norte
    ("hipodromo de san isidro", (-34.4820, -58.5194, "AMBA / Zona Norte", "San Isidro", "Buenos Aires", "venue")),
    ("san isidro", (-34.4721, -58.5280, "AMBA / Zona Norte", "San Isidro", "Buenos Aires", "city")),
    ("cine york", (-34.5103, -58.4864, "AMBA / Zona Norte", "Olivos", "Buenos Aires", "venue")),
    ("cine teatro york", (-34.5103, -58.4864, "AMBA / Zona Norte", "Olivos", "Buenos Aires", "venue")),
    ("olivos", (-34.5097, -58.4883, "AMBA / Zona Norte", "Olivos", "Buenos Aires", "city")),
    ("vicente lopez", (-34.5256, -58.4744, "AMBA / Zona Norte", "Vicente López", "Buenos Aires", "city")),
    ("quinta trabucco", (-34.5327, -58.4866, "AMBA / Zona Norte", "Florida", "Buenos Aires", "venue")),
    ("tigre", (-34.4260, -58.5796, "AMBA / Zona Norte", "Tigre", "Buenos Aires", "city")),
    ("nini marshall", (-34.4216, -58.5750, "AMBA / Zona Norte", "Tigre", "Buenos Aires", "venue")),
    ("escobar", (-34.3483, -58.7927, "AMBA / Zona Norte", "Escobar", "Buenos Aires", "city")),
    ("pilar", (-34.4587, -58.9142, "AMBA / Zona Norte", "Pilar", "Buenos Aires", "city")),
    ("nordelta", (-34.4038, -58.6512, "AMBA / Zona Norte", "Tigre", "Buenos Aires", "city")),
    ("martinez", (-34.4922, -58.5082, "AMBA / Zona Norte", "Martínez", "Buenos Aires", "city")),
    ("zona norte", (-34.4850, -58.5150, "AMBA / Zona Norte", "Zona Norte", "Buenos Aires", "city")),
    # Interior Argentina (Trail, Montaña, Carreras, Festivales)
    ("tandil", (-37.3217, -59.1332, "Interior", "Tandil", "Buenos Aires", "city")),
    ("mar del plata", (-38.0055, -57.5426, "Interior", "Mar del Plata", "Buenos Aires", "city")),
    ("pinamar", (-37.1079, -56.8615, "Interior", "Pinamar", "Buenos Aires", "city")),
    ("villa gesell", (-37.2639, -56.9730, "Interior", "Villa Gesell", "Buenos Aires", "city")),
    ("miramar", (-38.2703, -57.8398, "Interior", "Miramar", "Buenos Aires", "city")),
    ("bariloche", (-41.1335, -71.3103, "Interior", "San Carlos de Bariloche", "Río Negro", "city")),
    ("san martin de los andes", (-40.1579, -71.3534, "Interior", "San Martín de los Andes", "Neuquén", "city")),
    ("junin de los andes", (-39.9504, -71.0694, "Interior", "Junín de los Andes", "Neuquén", "city")),
    ("villa pehuenia", (-38.8842, -71.1866, "Interior", "Villa Pehuenia", "Neuquén", "city")),
    ("villa la angostura", (-40.7617, -71.6463, "Interior", "Villa La Angostura", "Neuquén", "city")),
    ("el bolson", (-41.9645, -71.5333, "Interior", "El Bolsón", "Río Negro", "city")),
    ("trevelin", (-43.0858, -71.4639, "Interior", "Trevelin", "Chubut", "city")),
    ("comodoro rivadavia", (-45.8641, -67.4966, "Interior", "Comodoro Rivadavia", "Chubut", "city")),
    ("ushuaia", (-54.8019, -68.3030, "Interior", "Ushuaia", "Tierra del Fuego", "city")),
    ("el chalten", (-49.3315, -72.8863, "Interior", "El Chaltén", "Santa Cruz", "city")),
    ("el calafate", (-50.3379, -72.2648, "Interior", "El Calafate", "Santa Cruz", "city")),
    ("aconcagua", (-32.6532, -70.0109, "Interior", "Parque Aconcagua", "Mendoza", "venue")),
    ("las lenas", (-35.1460, -70.0811, "Interior", "Las Leñas", "Mendoza", "city")),
    ("el sosneado", (-35.0757, -69.5750, "Interior", "El Sosneado", "Mendoza", "city")),
    ("valle de uco", (-33.5833, -69.1667, "Interior", "Valle de Uco", "Mendoza", "city")),
    ("mendoza", (-32.8895, -68.8458, "Interior", "Mendoza", "Mendoza", "city")),
    ("barreal", (-31.6350, -69.4700, "Interior", "Barreal", "San Juan", "city")),
    ("san juan", (-31.5375, -68.5364, "Interior", "San Juan", "San Juan", "city")),
    ("santa maria de punilla", (-31.2775, -64.4678, "Interior", "Santa María de Punilla", "Córdoba", "city")),
    ("la cumbre", (-30.9806, -64.4917, "Interior", "La Cumbre", "Córdoba", "city")),
    ("villa general belgrano", (-31.9776, -64.5600, "Interior", "Villa General Belgrano", "Córdoba", "city")),
    ("carlos paz", (-31.4241, -64.4978, "Interior", "Villa Carlos Paz", "Córdoba", "city")),
    ("cordoba", (-31.4201, -64.1888, "Interior", "Córdoba", "Córdoba", "city")),
    ("purmamarca", (-23.7467, -65.4991, "Interior", "Purmamarca", "Jujuy", "city")),
    ("jujuy", (-24.1858, -65.2995, "Interior", "Jujuy", "Jujuy", "city")),
    ("salta", (-24.7821, -65.4232, "Interior", "Salta", "Salta", "city")),
    ("tucuman", (-26.8083, -65.2176, "Interior", "San Miguel de Tucumán", "Tucumán", "city")),
    ("yerba buena", (-26.8167, -65.3167, "Interior", "Yerba Buena", "Tucumán", "city")),
    ("rosario", (-32.9442, -60.6505, "Interior", "Rosario", "Santa Fe", "city")),
    ("misiones", (-27.5620, -55.7060, "Interior", "Misiones", "Misiones", "city")),
    ("profundidad", (-27.5620, -55.7060, "Interior", "Profundidad", "Misiones", "city")),
    ("la plata", (-34.9205, -57.9536, "Interior", "La Plata", "Buenos Aires", "city")),
    ("san nicolas", (-33.3358, -60.2252, "Interior", "San Nicolás", "Buenos Aires", "city")),
    ("neuquen", (-38.9516, -68.0591, "Interior", "Neuquén", "Neuquén", "city")),
    ("chubut", (-43.2934, -65.1115, "Interior", "Chubut", "Chubut", "city")),
    ("rio negro", (-41.1335, -71.3103, "Interior", "Río Negro", "Río Negro", "city")),
    # Fallback CABA
    ("buenos aires", (-34.6037, -58.3816, "CABA", "CABA", "CABA", "fallback")),
    ("caba", (-34.6037, -58.3816, "CABA", "CABA", "CABA", "fallback")),
]


def strip_accents(text: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", text or "")
        if not unicodedata.combining(ch)
    )


def slugify(text: str) -> str:
    s = strip_accents(text).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:64]


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 1)


def geocode_event(venue: str, city: str = "", province: str = "", zone_hint: str = "") -> dict[str, Any]:
    haystack = strip_accents(f"{venue} {city} {province} {zone_hint}").lower()
    for key, (lat, lng, zone, area, prov, precision) in GEO_LOOKUP:
        if key in haystack:
            dist = haversine_km(CABALLITO_LAT, CABALLITO_LNG, lat, lng)
            return {
                "lat": lat,
                "lng": lng,
                "zone": zone_hint if zone_hint in ("CABA", "AMBA / Zona Norte", "Interior") else zone,
                "neighborhood": area,
                "province": province or prov,
                "distance_km": dist,
                "geo_precision": precision,
            }
    # Default CABA si no matchea
    return {
        "lat": -34.6037,
        "lng": -58.3816,
        "zone": zone_hint or "CABA",
        "neighborhood": city or "CABA",
        "province": province or "CABA",
        "distance_km": haversine_km(CABALLITO_LAT, CABALLITO_LNG, -34.6037, -58.3816),
        "geo_precision": "fallback",
    }


def is_excluded_sport(title: str, description: str = "", subcategory: str = "") -> bool:
    text = f"{title} {description} {subcategory}"
    return bool(EXCLUDED_SPORTS_RE.search(text))


def parse_iso_date(s: str | None) -> date | None:
    if not s:
        return None
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(s).strip())
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def format_date_label(d1: date, d2: date | None) -> str:
    months = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
    days = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
    if not d2 or d2 <= d1:
        return f"{days[d1.weekday()]} {d1.day} {months[d1.month - 1]} {d1.year}"
    if d1.year == d2.year and d1.month == d2.month:
        return f"{d1.day} al {d2.day} {months[d1.month - 1]} {d1.year}"
    if d1.year == d2.year:
        return f"{d1.day} {months[d1.month - 1]} – {d2.day} {months[d2.month - 1]} {d1.year}"
    return f"{d1.day} {months[d1.month - 1]} {d1.year} – {d2.day} {months[d2.month - 1]} {d2.year}"


def normalize_event(raw: dict[str, Any], today: date) -> dict[str, Any] | None:
    """Valida, enriquece y normaliza un evento al esquema v3."""
    title = re.sub(r"\s+", " ", str(raw.get("title", "")).strip())
    if len(title) < 3:
        return None

    category = raw.get("category", "eventos")
    if category not in CATEGORIES:
        category = "eventos"

    subcategory = raw.get("subcategory", "")
    valid_subs = CATEGORIES[category]["subcategories"]
    if subcategory not in valid_subs:
        subcategory = next(iter(valid_subs.keys()))

    # Filtrar deportes no deseados (MTB, ciclismo, kayak, remo, etc.)
    if category == "deportivo" and is_excluded_sport(
        title, str(raw.get("description", "")), subcategory
    ):
        return None

    d1 = parse_iso_date(raw.get("start_date"))
    if not d1:
        return None
    d2 = parse_iso_date(raw.get("end_date")) or d1
    if d2 < d1:
        d2 = d1

    # Horizonte: solo eventos vigentes hoy o hasta +185 días
    horizon_end = today + timedelta(days=186)
    if d2 < today or d1 > horizon_end:
        return None

    venue = re.sub(r"\s+", " ", str(raw.get("venue", "")).strip()) or "Sede a confirmar"
    geo = geocode_event(
        venue,
        city=str(raw.get("city", "")),
        province=str(raw.get("province", "")),
        zone_hint=str(raw.get("zone", "")),
    )

    lat = raw.get("lat") if isinstance(raw.get("lat"), (int, float)) else geo["lat"]
    lng = raw.get("lng") if isinstance(raw.get("lng"), (int, float)) else geo["lng"]
    distance_km = haversine_km(CABALLITO_LAT, CABALLITO_LNG, float(lat), float(lng))

    duration_days = (d2 - d1).days + 1
    is_long_running = bool(raw.get("is_long_running", duration_days >= 15))

    ticket_status = raw.get("ticket_status", "sinver")
    if ticket_status not in ("abierta", "proxima", "libre", "sinver", "agotada"):
        ticket_status = "sinver"

    is_free = bool(raw.get("is_free", ticket_status == "libre"))
    if is_free and ticket_status == "sinver":
        ticket_status = "libre"

    url = str(raw.get("url", "")).strip()
    if url.startswith("http://") and "centroculturalrecoleta.org" not in url:
        url = "https://" + url[len("http://"):]

    ev_id = str(raw.get("id") or f"{category[:3]}-{slugify(title)[:36]}-{d1.strftime('%y%m%d')}")

    tags = raw.get("tags") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]

    return {
        "id": ev_id,
        "title": title,
        "category": category,
        "subcategory": subcategory,
        "subcategory_label": valid_subs[subcategory],
        "tags": tags[:5],
        "start_date": d1.isoformat(),
        "end_date": d2.isoformat(),
        "date_label": str(raw.get("date_label") or "").strip() or format_date_label(d1, d2),
        "is_long_running": is_long_running,
        "venue": venue,
        "neighborhood": str(raw.get("neighborhood") or geo["neighborhood"]),
        "province": str(raw.get("province") or geo["province"]),
        "zone": str(raw.get("zone") or geo["zone"]),
        "lat": round(float(lat), 5),
        "lng": round(float(lng), 5),
        "distance_km": distance_km,
        "geo_precision": geo["geo_precision"],
        "price_label": str(raw.get("price_label") or ("Entrada libre" if is_free else "Consultar entradas")).strip(),
        "is_free": is_free,
        "ticket_status": ticket_status,
        "sale_opens": str(raw.get("sale_opens") or "").strip(),
        "description": re.sub(r"\s+", " ", str(raw.get("description") or "").strip()),
        "url": url,
        "source": str(raw.get("source") or "curated"),
        "source_label": str(raw.get("source_label") or raw.get("source") or "Curado"),
        "first_seen": str(raw.get("first_seen") or today.isoformat()),
        "last_verified": str(raw.get("last_verified") or today.isoformat()),
        "notes": str(raw.get("notes") or "").strip(),
    }


def dedupe_key(ev: dict[str, Any]) -> str:
    """Clave canónica para fusionar duplicados entre distintas fuentes."""
    clean_title = strip_accents(ev["title"]).lower()
    # Remover ruido frecuente en títulos de shows/carreras
    clean_title = re.sub(r"\b(2026|2027|en\s+buenos\s+aires|en\s+argentina|ed\.?|edicion|\d+\.?a)\b", "", clean_title)
    clean_title = re.sub(r"\([^)]*\)", "", clean_title)
    clean_title = re.sub(r"[^a-z0-9]+", "", clean_title)
    # Clave por título principal + mes/día
    return f"{ev['category']}:{clean_title[:24]}:{ev['start_date'][:10]}"


STATUS_PRIORITY = {"abierta": 5, "proxima": 4, "libre": 4, "agotada": 3, "sinver": 1}


def merge_events(events: list[dict[str, Any]], previous_first_seen: dict[str, str]) -> list[dict[str, Any]]:
    """Deduplica manteniendo el evento con mejor calidad de datos y preservando first_seen."""
    buckets: dict[str, dict[str, Any]] = {}

    def quality_score(e: dict[str, Any]) -> int:
        score = STATUS_PRIORITY.get(e["ticket_status"], 0) * 10
        if e["description"]:
            score += 8
        if e["price_label"] and "consultar" not in e["price_label"].lower():
            score += 5
        if e["source"] != "curated":
            score += 3  # Preferir dato fresco de conector en vivo si tiene calidad equivalente
        if e["url"] and not any(g in e["url"] for g in ("/shows", "/calendario", "indiehoy.com/eventos/?pno")):
            score += 6  # Link directo específico
        return score

    for ev in events:
        key = dedupe_key(ev)
        existing = buckets.get(key)
        if not existing:
            buckets[key] = ev
        else:
            # Fusionar lo mejor de ambos registros
            winner, loser = (ev, existing) if quality_score(ev) >= quality_score(existing) else (existing, ev)
            merged = dict(winner)
            if not merged["description"] and loser["description"]:
                merged["description"] = loser["description"]
            if not merged["sale_opens"] and loser["sale_opens"]:
                merged["sale_opens"] = loser["sale_opens"]
            if merged["ticket_status"] == "sinver" and loser["ticket_status"] != "sinver":
                merged["ticket_status"] = loser["ticket_status"]
            if not merged["notes"] and loser["notes"]:
                merged["notes"] = loser["notes"]
            if len(loser["tags"]) > len(merged["tags"]):
                merged["tags"] = list(dict.fromkeys(merged["tags"] + loser["tags"]))[:5]
            # Conservar ID estable si uno vino de curated_seed
            if existing["source"] == "curated":
                merged["id"] = existing["id"]
            buckets[key] = merged

    result = []
    for ev in buckets.values():
        if ev["id"] in previous_first_seen:
            ev["first_seen"] = previous_first_seen[ev["id"]]
        result.append(ev)

    result.sort(key=lambda x: (x["start_date"], x["distance_km"], x["title"].lower()))
    return result
