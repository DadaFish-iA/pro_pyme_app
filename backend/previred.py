"""Archivo de Nóminas de Trabajadores para Previred.

Implementa el formato de LARGO VARIABLE POR SEPARADOR, versión 58 (abril 2022):
105 campos separados por ";" y una línea principal por trabajador.

Reglas del documento oficial que se respetan aquí:
- No se omite ningún campo: los no aplicables van en "0" (numéricos) o "" (alfanuméricos).
- Los montos son enteros, sin decimales ni separador de miles.
- Sin espacios entre el valor y el separador.
- Los trabajadores a honorarios no se informan (no son dependientes).
"""

import unicodedata

SEPARADOR = ";"
NOMINA_MENSUAL = "01"          # Tabla N°3, campo 8
REGIMEN_AFP = "AFP"            # Tabla N°4, campo 11
TRABAJADOR_ACTIVO = "0"        # Tabla N°5, campo 12
LINEA_PRINCIPAL = "00"         # Tabla N°6, campo 14
SIN_MOVIMIENTO = "0"           # Tabla N°7, campo 15
TRAMO_SIN_DERECHO = "D"        # Tabla N°8, campo 18
SIN_AFP = "00"                 # Tabla N°10
SIN_CCAF = "00"                # Tabla N°18
SIN_MUTUAL = "00"              # Tabla N°19
SIN_EX_CAJA = "0000"           # Tabla N°14
SIN_APVI = "000"               # Tabla N°11
SIN_APVC = "000"
FONASA = "07"                  # Tabla N°16
SIN_ISAPRE = "00"

# Tabla N°10: código de AFP
AFP_CODIGOS = {
    "Cuprum": "03",
    "Habitat": "05",
    "Provida": "08",
    "PlanVital": "29",
    "Capital": "33",
    "Modelo": "34",
    "Uno": "35",
}

# Tabla N°16: instituciones de salud. El código se guarda tal cual en la ficha.
SALUD_INSTITUCIONES = {
    "00": "Sin Isapre",
    "01": "Banmédica",
    "02": "Consalud",
    "03": "Vida Tres",
    "04": "Colmena",
    "05": "Isapre Cruz Blanca",
    "07": "Fonasa",
    "10": "Nueva Masvida",
    "11": "Isapre de Codelco",
    "12": "Isapre Banco Estado",
    "25": "Cruz del Norte",
}

# Tabla N°19: mutualidades
MUTUALIDADES = {
    "00": "Sin mutual (aporte al ISL)",
    "01": "Asociación Chilena de Seguridad (ACHS)",
    "02": "Mutual de Seguridad CCHC",
    "03": "Instituto de Seguridad del Trabajo (IST)",
}

# Tabla N°18: cajas de compensación
CCAES = {
    "00": "Sin CCAF",
    "01": "Los Andes",
    "02": "La Araucana",
    "03": "Los Héroes",
    "06": "18 de Septiembre",
}

SEXOS = {"M": "Masculino", "F": "Femenino"}
NACIONALIDADES = {"0": "Chilena", "1": "Extranjera"}
REGIMENES = {"AFP": "AFP", "INP": "IPS (ex-INP)", "SIP": "Sin institución provisional"}
TRAMOS = {"A": "Primer tramo", "B": "Segundo tramo", "C": "Tercer tramo", "D": "Sin derecho"}


def limpiar(valor, largo: int = 30, con_espacios: bool = True) -> str:
    """Previred rechaza acentos y caracteres no alfabéticos en los campos de texto."""
    texto = str(valor or "")
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = texto.upper()
    if con_espacios:
        texto = "".join(c if (c.isalnum() or c == " ") else " " for c in texto)
        texto = " ".join(texto.split())
    else:
        texto = "".join(c for c in texto if c.isalnum())
    return texto[:largo]


def entero(valor) -> str:
    """Los montos van sin decimales y sin ceros ni espacios extras."""
    try:
        return str(int(round(float(valor or 0))))
    except (TypeError, ValueError):
        return "0"


def periodo_mmaaaa(period: str) -> str:
    """'2026-11' -> '112026'"""
    anio, mes = period.split("-")
    return f"{int(mes):02d}{anio}"


def rut_partes(rut: str):
    """Devuelve (cuerpo, dv) sin puntos ni guion."""
    limpio = "".join(c for c in (rut or "") if c.isalnum()).upper()
    if len(limpio) < 2:
        return "", ""
    return limpio[:-1], limpio[-1]


def construir_registro(emp, payroll, company) -> list:
    """Devuelve la lista de los 105 campos, en el orden del formato."""
    company = company or {}
    rut_cuerpo, dv = rut_partes(emp.rut)
    periodo = periodo_mmaaaa(payroll.period)
    dias = min(max(int(payroll.days_worked or 30), 0), 30)
    es_fonasa = (emp.health_institution or FONASA) == FONASA
    cod_afp = AFP_CODIGOS.get(emp.afp_code or "", SIN_AFP)
    cod_salud = emp.health_institution or FONASA
    mutual = getattr(company, "mutual_code", SIN_MUTUAL) or SIN_MUTUAL

    renta_afp = entero(payroll.taxable_income or payroll.gross_salary)
    cotiz_afp = entero(payroll.afp_amount)
    sis = entero(payroll.sis_amount)
    salud = entero(payroll.health_amount)
    # Trabajador no afecto (sueldo empresarial): los campos 100 a 102 van en cero.
    exento_cesantia = (getattr(payroll, "cesantia_mode", "obligatorio") == "exento")
    ces_renta = "0" if exento_cesantia else entero(payroll.gross_salary)
    ces_trab = "0" if exento_cesantia else entero(payroll.unemployment_amount)
    ces_empl = "0" if exento_cesantia else entero(payroll.cesantia_employer_amount)
    plan_pactado = entero(emp.health_plan_value)

    campos = [
        rut_cuerpo,                                  # 1  RUT
        dv,                                          # 2  DV
        limpiar(emp.last_name),                     # 3  Apellido paterno
        limpiar(emp.mother_last_name),               # 4  Apellido materno
        limpiar(emp.first_name),                     # 5  Nombres
        emp.sex or "",                               # 6  Sexo
        emp.nationality or "0",                      # 7  Nacionalidad
        NOMINA_MENSUAL,                              # 8  Tipo de nómina
        periodo,                                     # 9  Período desde
        periodo,                                     # 10 Período hasta
        emp.pension_regime or REGIMEN_AFP,           # 11 Régimen previsional
        TRABAJADOR_ACTIVO,                           # 12 Tipo de trabajador
        str(dias),                                   # 13 Días trabajados
        LINEA_PRINCIPAL,                             # 14 Tipo de línea
        SIN_MOVIMIENTO,                              # 15 Código movimiento
        "",                                          # 16 Fecha desde movimiento
        "",                                          # 17 Fecha hasta movimiento
        emp.family_allowance_tranche or TRAMO_SIN_DERECHO,  # 18 Tramo asignación
        "0",                                         # 19 Cargas simples
        "0",                                         # 20 Cargas maternales
        "0",                                         # 21 Cargas inválidas
        "0",                                         # 22 Asignación familiar
        "0",                                         # 23 Asignación familiar retroactiva
        "0",                                         # 24 Reintegro cargas familiares
        "N",                                         # 25 Subsidio trabajador joven
        cod_afp,                                     # 26 Código AFP
        renta_afp,                                   # 27 Renta imponible AFP
        cotiz_afp,                                   # 28 Cotización obligatoria AFP
        sis,                                         # 29 SIS (cargo empleador)
        "0",                                         # 30 Cuenta ahorro voluntario
        "0",                                         # 31 Renta imponible sustitutiva
        "0",                                         # 32 Tasa pactada sustitutiva
        "0",                                         # 33 Aporte indemnización
        "0",                                         # 34 N° períodos sustitutiva
        "",                                          # 35 Período desde sustitutiva
        "",                                          # 36 Período hasta sustitutiva
        "",                                          # 37 Puesto trabajo pesado
        "0",                                         # 38 % cotización trabajo pesado
        "0",                                         # 39 Cotización trabajo pesado
        SIN_APVI,                                    # 40 Código institución APVI
        "",                                          # 41 N° contrato APVI
        "0",                                         # 42 Forma de pago APVI
        "0",                                         # 43 Cotización APVI
        "0",                                         # 44 Depósitos convenidos
        SIN_APVC,                                    # 45 Código institución APVC
        "",                                          # 46 N° contrato APVC
        "0",                                         # 47 Forma de pago APVC
        "0",                                         # 48 Cotización trabajador APVC
        "0",                                         # 49 Cotización empleador APVC
        "",                                          # 50 RUT afiliado voluntario
        "",                                          # 51 DV afiliado voluntario
        "",                                          # 52 Apellido paterno AV
        "",                                          # 53 Apellido materno AV
        "",                                          # 54 Nombres AV
        "0",                                         # 55 Código movimiento AV
        "",                                          # 56 Fecha desde AV
        "",                                          # 57 Fecha hasta AV
        "0",                                         # 58 Código AFP AV
        "0",                                         # 59 Capitalización voluntaria
        "0",                                         # 60 Ahorro voluntario
        "0",                                         # 61 N° períodos de cotización
        SIN_EX_CAJA,                                 # 62 Código ex-caja
        "0",                                         # 63 Tasa ex-caja
        "0",                                         # 64 Renta imponible IPS
        "0",                                         # 65 Cotización obligatoria IPS
        "0",                                         # 66 Renta imponible desahucio
        SIN_EX_CAJA,                                 # 67 Ex-caja desahucio
        "0",                                         # 68 Tasa desahucio
        "0",                                         # 69 Cotización desahucio
        salud if es_fonasa else "0",                 # 70 Cotización Fonasa
        "0",                                         # 71 Cotización accidentes ISL
        "0",                                         # 72 Bonificación Ley 15.386
        "0",                                         # 73 Descuento cargas IPS
        "0",                                         # 74 Bonos gobierno
        cod_salud,                                   # 75 Código institución salud
        limpiar(emp.health_contract_number, 16, False),  # 76 FUN (contrato Isapre)
        "0" if es_fonasa else renta_afp,             # 77 Renta imponible Isapre
        emp.health_plan_currency or "1",             # 78 Moneda del plan
        "0" if es_fonasa else plan_pactado,          # 79 Cotización pactada
        "0" if es_fonasa else salud,                 # 80 Cotización obligatoria Isapre
        "0",                                         # 81 Cotización adicional voluntaria
        "0",                                         # 82 GES
        getattr(company, "ccaf_code", SIN_CCAF) or SIN_CCAF,  # 83 Código CCAF
        "0",                                         # 84 Renta imponible CCAF
        "0",                                         # 85 Créditos personales CCAF
        "0",                                         # 86 Descuento dental
        "0",                                         # 87 Leasing
        "0",                                         # 88 Seguro de vida
        "0",                                         # 89 Otros descuentos CCAF
        "0",                                         # 90 Cotización CCAF no afiliados
        "0",                                         # 91 Descuento cargas CCAF
        "0",                                         # 92 Otros descuentos CCAF 1
        "0",                                         # 93 Otros descuentos CCAF 2
        "0",                                         # 94 Bonos gobierno
        "",                                          # 95 Código de sucursal
        mutual,                                      # 96 Código mutualidad
        "0" if mutual == SIN_MUTUAL else renta_afp,  # 97 Renta imponible mutual
        entero(payroll.mutual_amount),               # 98 Cotización AT mutual
        "",                                          # 99 Sucursal pago mutual
        ces_renta,                                   # 100 Renta imponible cesantía
        ces_trab,                                    # 101 Aporte trabajador cesantía
        ces_empl,                                    # 102 Aporte empleador cesantía
        "",                                          # 103 RUT pagadora subsidio
        "",                                          # 104 DV pagadora subsidio
        "",                                          # 105 Centro de costos
    ]
    return campos


def construir_linea(emp, payroll, company) -> str:
    campos = construir_registro(emp, payroll, company)
    assert len(campos) == 105, f"se generaron {len(campos)} campos y deben ser 105"
    return SEPARADOR.join(campos)


def validar(emp, payroll, company) -> list:
    """Problemas que harían que Previred rechace el archivo, con nombre y RUT."""
    problemas = []
    nombre = f"{emp.first_name or ''} {emp.last_name or ''}".strip() or f"ID {emp.id}"
    rut = f" ({emp.rut})" if emp.rut else ""

    def falta(msg):
        problemas.append(f"{nombre}{rut}: {msg}")

    cuerpo, dv = rut_partes(emp.rut)
    if not cuerpo or not dv:
        falta("RUT incompleto o inválido")
    if not (emp.last_name or "").strip():
        falta("falta el apellido paterno")
    if not (emp.first_name or "").strip():
        falta("faltan los nombres")
    if emp.sex not in SEXOS:
        falta("falta el sexo (M/F)")
    if (emp.nationality or "") not in NACIONALIDADES:
        falta("falta la nacionalidad (0 chileno / 1 extranjero)")
    if (emp.pension_regime or "") not in REGIMENES:
        falta("régimen previsional inválido")
    if emp.afp_code not in AFP_CODIGOS:
        falta(f"AFP desconocida para Previred: {emp.afp_code!r}")
    if (emp.health_institution or "") not in SALUD_INSTITUCIONES:
        falta(f"institución de salud desconocida: {emp.health_institution!r}")
    if (emp.health_institution or FONASA) != FONASA and not (emp.health_contract_number or "").strip():
        falta("falta el FUN (número de contrato de la Isapre)")
    if (emp.family_allowance_tranche or "") not in TRAMOS:
        falta("tramo de asignación familiar inválido")
    if not payroll.period or len(payroll.period.split("-")) != 2:
        falta("periodo de la liquidación inválido")
    dias = payroll.days_worked or 0
    if not (1 <= int(dias) <= 30):
        falta(f"días trabajados fuera de rango: {dias}")
    # Una liquidación emitida antes del cálculo de aportes tendría SIS y cesantía
    # del empleador en cero: declararla así sería informar montos falsos.
    if getattr(payroll, "cesantia_mode", "obligatorio") == "exento" and (
        (payroll.unemployment_amount or 0) > 0 or (payroll.cesantia_employer_amount or 0) > 0
    ):
        falta("está marcado como no afecto al seguro de cesantía pero la liquidación tiene aportes de cesantía: vuelve a emitirla")
    if (payroll.afp_amount or 0) > 0 and (payroll.sis_amount or 0) == 0:
        falta("la liquidación no tiene SIS calculado porque se emitió antes de esta versión: vuelve a emitirla")
    return problemas
