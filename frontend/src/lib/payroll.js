// Reglas de cálculo de remuneraciones. Deben coincidir con backend/main.py:
// si cambias una tasa acá, cámbiala también allá (y en la tabla de Previred).

// Comisión de cada AFP, que paga el trabajador además del 10% obligatorio.
export const AFP_COMISIONES = {
  Habitat: 0.0127, Cuprum: 0.0144, Modelo: 0.0058, Capital: 0.0144,
  Provida: 0.0145, PlanVital: 0.0116, Uno: 0.0069,
}

export const AFP_OBLIGATORIO = 0.10
export const SIS_TASA = 0.0127
export const SALUD_TASA = 0.07
export const CESANTIA_TRABAJADOR_INDEFINIDO = 0.006
export const CESANTIA_EMPLEADOR_INDEFINIDO = 0.024
export const CESANTIA_EMPLEADOR_PLAZO_FIJO = 0.030

// Topes imponibles en UF (Superintendencia de Pensiones)
export const TOPES_UF = { afp: 81.6, salud: 81.6, cesantia: 122.4 }

export const HONORARIOS_RETENTION = 0.1525
export const HONORARIOS_MINIMO = 220417

export const SALUD_INSTITUCIONES = {
  '01': 'Banmédica', '02': 'Consalud', '03': 'Vida Tres', '04': 'Colmena',
  '05': 'Isapre Cruz Blanca', '07': 'Fonasa', '10': 'Nueva Masvida',
  '11': 'Isapre de Codelco', '12': 'Isapre Banco Estado', '25': 'Cruz del Norte',
}

export const MUTUALIDADES = {
  '00': 'Sin mutual (aporte al ISL)',
  '01': 'ACHS',
  '02': 'Mutual de Seguridad CCHC',
  '03': 'IST',
}

export const CCAF = { '00': 'Sin CCAF', '01': 'Los Andes', '02': 'La Araucana', '03': 'Los Héroes', '06': '18 de Septiembre' }

const top = (monto, uf, tope) => (uf > 0 ? Math.min(monto, tope * uf) : monto)

/**
 * Desglose de una liquidación para la vista previa. El backend es la fuente
 * de verdad al emitir; esto solo anticipa los mismos números.
 */
export function calcularLiquidacion({
  base, bonos = 0, extras = 0,
  afpCode, healthSystem, healthPlanValue = 0, healthPlanCurrency = '1',
  contractType, ufValue = 39000, mutualCode = '00', mutualRate = 0,
}) {
  const bruto = (base || 0) + (bonos || 0) + (extras || 0)
  const haberes = [
    { label: 'Sueldo base', monto: base || 0 },
    { label: 'Bonos imponibles', monto: bonos || 0 },
    { label: 'Horas extras', monto: extras || 0 },
  ].filter((h) => h.monto > 0)

  if (contractType === 'Honorarios') {
    const retencion = bruto < HONORARIOS_MINIMO ? 0 : bruto * HONORARIOS_RETENTION
    return {
      bruto, haberes,
      afpRate: 0, afp: 0, sis: 0, salud: 0, cesantiaTrabajador: 0,
      cesantiaEmpleador: 0, mutual: 0, retencion,
      descuentos: retencion > 0 ? [{ label: 'Retención honorarios (15,25%)', monto: retencion }] : [],
      aportes: [],
      totalDescuentos: retencion,
      liquido: bruto - retencion,
      costoEmpresa: bruto,
    }
  }

  const rentaAfp = top(bruto, ufValue, TOPES_UF.afp)
  const rentaSalud = top(bruto, ufValue, TOPES_UF.salud)
  const rentaCesantia = top(bruto, ufValue, TOPES_UF.cesantia)

  const comision = AFP_COMISIONES[afpCode] ?? 0.0127
  const afpRate = AFP_OBLIGATORIO + comision
  const afp = rentaAfp * afpRate
  const sis = rentaAfp * SIS_TASA

  const planClp = healthPlanCurrency === '2' ? (healthPlanValue || 0) * ufValue : (healthPlanValue || 0)
  const salud = healthSystem === 'Fonasa'
    ? rentaSalud * SALUD_TASA
    : Math.max(rentaSalud * SALUD_TASA, planClp)

  const esIndefinido = contractType === 'Indefinido'
  const cesantiaTrabajador = esIndefinido ? rentaCesantia * CESANTIA_TRABAJADOR_INDEFINIDO : 0
  const cesantiaEmpleador = rentaCesantia * (esIndefinido ? CESANTIA_EMPLEADOR_INDEFINIDO : CESANTIA_EMPLEADOR_PLAZO_FIJO)
  const mutual = mutualCode && mutualCode !== '00' ? rentaAfp * (mutualRate || 0) : 0

  const descuentos = [
    { label: `AFP ${afpCode} (${(afpRate * 100).toFixed(2)}%)`, monto: afp },
    { label: `Salud ${healthSystem === 'Fonasa' ? 'Fonasa (7%)' : 'Isapre'}`, monto: salud },
  ]
  if (cesantiaTrabajador > 0) descuentos.push({ label: 'Seguro de cesantía (0,6%)', monto: cesantiaTrabajador })

  const aportes = [
    { label: 'SIS (1,27%)', monto: sis },
    { label: esIndefinido ? 'Cesantía empleador (2,4%)' : 'Cesantía empleador (3,0%)', monto: cesantiaEmpleador },
  ]
  if (mutual > 0) aportes.push({ label: 'Accidentes del trabajo (mutual)', monto: mutual })

  return {
    bruto, haberes, afpRate, afp, sis, salud, cesantiaTrabajador, cesantiaEmpleador, mutual,
    retencion: 0, descuentos, aportes,
    totalDescuentos: afp + salud + cesantiaTrabajador,
    liquido: bruto - afp - salud - cesantiaTrabajador,
    costoEmpresa: bruto + sis + cesantiaEmpleador + mutual,
  }
}
