"""Valor de la UF desde el SII.

La UF se publica todos los días y cambia; para remuneraciones no se usa la del
día de la liquidación sino la del **último día del mes anterior** al periodo
(así lo exige el cálculo de topes imponibles).

Se consulta la tabla oficial del SII y se guarda en la base para no depender de
la red en cada cálculo. Si el SII no responde, se usa el último valor conocido.
"""
import datetime
import re
import urllib.request

URL_SII = "https://www.sii.cl/valores_y_fechas/uf/uf{anio}.htm"
MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
}


def _a_float(texto: str):
    """'41.446,78' -> 41446.78"""
    limpio = texto.strip().replace(".", "").replace(",", ".")
    try:
        return float(limpio)
    except ValueError:
        return None


def parsear_pagina(html: str, anio: int) -> dict:
    """Devuelve {'YYYY-MM-DD': valor} a partir de la tabla del SII."""
    valores = {}
    for tabla in re.findall(r"<table.*?</table>", html, re.S | re.I):
        cabecera = re.search(r"<h2>\s*([A-Za-zÁÉÍÓÚáéíóúñÑ]+)\s*</h2>", tabla)
        if not cabecera:
            continue
        mes = MESES.get(cabecera.group(1).strip().lower())
        if not mes:
            continue
        pares = re.findall(
            r"<th[^>]*>\s*<strong>\s*(\d{1,2})\s*</strong>\s*</th>\s*<td[^>]*>\s*([\d.,]*)\s*</td>",
            tabla, re.S,
        )
        for dia, valor in pares:
            if not valor.strip():
                continue
            numero = _a_float(valor)
            if numero is None:
                continue
            dia_int = int(dia)
            if not (1 <= dia_int <= 31):
                continue
            try:
                fecha = datetime.date(anio, mes, dia_int).isoformat()
            except ValueError:
                continue
            valores[fecha] = numero
    return valores


def descargar_anio(anio: int, timeout: int = 20) -> dict:
    """Baja y parsea la tabla del SII para un año. Lanza excepción si falla la red."""
    peticion = urllib.request.Request(
        URL_SII.format(anio=anio),
        headers={"User-Agent": "Mozilla/5.0 (compatible; ProPyme/1.0)"},
    )
    with urllib.request.urlopen(peticion, timeout=timeout) as respuesta:
        html = respuesta.read().decode("utf-8", errors="replace")
    return parsear_pagina(html, anio)
