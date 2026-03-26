from typing import List, Dict, Any

# Seed estático de inmuebles para pruebas
SEED_INMUEBLES = [
    {
        "id": 1,
        "tipo_inmueble": "apartamento",
        "operacion": "arriendo",
        "ciudad": "bogota",
        "zona": "norte",
        "precio": 2500000,
        "moneda": "COP",
        "habitaciones": 2,
        "banos": 2,
        "area_total": 65.0,
        "piscina": False,
        "mascotas": True,
        "ascensor": True,
        "descripcion": "Hermoso apartamento iluminado en el norte de Bogotá, ideal para parejas."
    },
    {
        "id": 2,
        "tipo_inmueble": "casa",
        "operacion": "venta",
        "ciudad": "medellin",
        "zona": "poblado",
        "precio": 850000000,
        "moneda": "COP",
        "habitaciones": 4,
        "banos": 3,
        "area_total": 200.0,
        "piscina": True,
        "mascotas": True,
        "ascensor": False,
        "descripcion": "Amplia casa en El Poblado con jardín y piscina privada. Excelente oportunidad."
    },
    {
        "id": 3,
        "tipo_inmueble": "apartamento",
        "operacion": "venta",
        "ciudad": "bogota",
        "zona": "chapinero",
        "precio": 450000000,
        "moneda": "COP",
        "habitaciones": 1,
        "banos": 1,
        "area_total": 45.0,
        "piscina": False,
        "mascotas": False,
        "ascensor": True,
        "descripcion": "Acogedor apartamento tipo estudio, cerca a universidades y zona G."
    },
    {
        "id": 4,
        "tipo_inmueble": "local",
        "operacion": "arriendo",
        "ciudad": "cali",
        "zona": "centro",
        "precio": 5000000,
        "moneda": "COP",
        "habitaciones": 0,
        "banos": 2,
        "area_total": 120.0,
        "piscina": False,
        "mascotas": False,
        "ascensor": False,
        "descripcion": "Local comercial en excelente punto de alto tráfico peatonal."
    },
    {
        "id": 5,
        "tipo_inmueble": "apartamento",
        "operacion": "arriendo",
        "ciudad": "medellin",
        "zona": "laureles",
        "precio": 3200000,
        "moneda": "COP",
        "habitaciones": 3,
        "banos": 2,
        "area_total": 85.0,
        "piscina": False,
        "mascotas": True,
        "ascensor": True,
        "descripcion": "Apartamento familiar en sector tranquilo y residencial de Laureles."
    },
    {
        "id": 6,
        "tipo_inmueble": "finca",
        "operacion": "venta",
        "ciudad": "pereira",
        "zona": "cerritos",
        "precio": 1200000000,
        "moneda": "COP",
        "habitaciones": 5,
        "banos": 4,
        "area_total": 5000.0,
        "piscina": True,
        "mascotas": True,
        "ascensor": False,
        "descripcion": "Espectacular finca de recreo con árboles frutales y gran piscina."
    }
]

def normalizar_texto(texto: str) -> str:
    """Normaliza texto para comparaciones simples (sin tildes y minúsculas)."""
    if not texto:
        return ""
    t = texto.lower().strip()
    reemplazos = (
        ("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u")
    )
    for a, b in reemplazos:
        t = t.replace(a, b)
    return t

def buscar_inmuebles(params_dict: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Filtra la lista de SEED_INMUEBLES basándose en los parámetros detectados por el pipeline.
    Si params_dict está vacío o casi vacío, se retorna la lista completa o limitada.
    """
    resultados = []

    operacion = normalizar_texto(params_dict.get("operacion", ""))
    tipo_inmueble = normalizar_texto(params_dict.get("tipo_inmueble", ""))
    ciudad = normalizar_texto(params_dict.get("ciudad", ""))

    precio_max = params_dict.get("precio_max")
    precio_min = params_dict.get("precio_min")
    habitaciones_min = params_dict.get("habitaciones_min")

    for inm in SEED_INMUEBLES:
        coincide = True

        if operacion and normalizar_texto(inm["operacion"]) != operacion:
            coincide = False

        if tipo_inmueble and normalizar_texto(inm["tipo_inmueble"]) != tipo_inmueble:
            coincide = False

        if ciudad and normalizar_texto(inm["ciudad"]) != ciudad:
            coincide = False

        if precio_max is not None and inm["precio"] > precio_max:
            coincide = False

        if precio_min is not None and inm["precio"] < precio_min:
            coincide = False

        if habitaciones_min is not None and inm["habitaciones"] < habitaciones_min:
            coincide = False

        if coincide:
            resultados.append(inm)

    return resultados
