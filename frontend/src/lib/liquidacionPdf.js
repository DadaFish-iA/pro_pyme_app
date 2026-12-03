import { jsPDF } from 'jspdf'
import autoTable from 'jspdf-autotable'
import { periodoLabel, formatRut } from './format'

const clp = (val) => '$ ' + new Intl.NumberFormat('es-CL').format(Math.round(val || 0))

const SLATE = [30, 41, 59]
const GRIS = [241, 245, 249]
const LINEA = [203, 213, 225]

const fmtFecha = (d) => (d ? new Date(d) : new Date())
  .toLocaleDateString('es-CL', { day: '2-digit', month: '2-digit', year: 'numeric' })

// Compatibilidad entre versiones del plugin: dónde terminó la última tabla
const finalY = (doc, fallback) =>
  doc.lastAutoTable?.finalY ?? doc.previousAutoTable?.finalY ?? fallback

/**
 * Genera una "Liquidación de Remuneraciones" formal en PDF: datos del emisor,
 * identificación del trabajador, haberes, descuentos, líquido y firmas.
 */
/** Carga el logo como data URL para poder incrustarlo en el PDF. */
export async function cargarLogo(ruta) {
  if (!ruta) return null
  try {
    const respuesta = await fetch(ruta)
    if (!respuesta.ok) return null
    const blob = await respuesta.blob()
    const dataUrl = await new Promise((listo, falla) => {
      const lector = new FileReader()
      lector.onload = () => listo(lector.result)
      lector.onerror = falla
      lector.readAsDataURL(blob)
    })
    const imagen = await new Promise((listo, falla) => {
      const i = new Image()
      i.onload = () => listo(i)
      i.onerror = falla
      i.src = dataUrl
    })
    return { dataUrl, ancho: imagen.naturalWidth, alto: imagen.naturalHeight }
  } catch {
    return null
  }
}

export function generarLiquidacionPDF(payroll, company, employee, logo = null) {
  const doc = new jsPDF({ unit: 'mm', format: 'a4' })
  const M = 14
  const ANCHO = 210 - M * 2
  const empresa = company || {}
  const razonSocial = empresa.name?.trim() || 'EMPRESA NO CONFIGURADA'
  const esHonorarios = (employee?.contract_type || payroll.contract_type) === 'Honorarios'

  // ---------- Encabezado ----------
  doc.setFillColor(...SLATE)
  doc.rect(M, 12, ANCHO, 24, 'F')

  // Logo dentro de una caja blanca para que se lea sobre la barra oscura
  let xTexto = M + 4
  if (logo?.dataUrl && logo.ancho > 0 && logo.alto > 0) {
    try {
      const caja = { x: M + 4, y: 15, w: 24, h: 18 }
      doc.setFillColor(255, 255, 255)
      doc.rect(caja.x - 1, caja.y - 1, caja.w + 2, caja.h + 2, 'F')
      const escala = Math.min(caja.w / logo.ancho, caja.h / logo.alto)
      const ancho = logo.ancho * escala
      const alto = logo.alto * escala
      doc.addImage(logo.dataUrl, 'PNG',
        caja.x + (caja.w - ancho) / 2, caja.y + (caja.h - alto) / 2, ancho, alto, undefined, 'FAST')
      xTexto = caja.x + caja.w + 5
    } catch {
      xTexto = M + 4
    }
  }

  doc.setTextColor(255, 255, 255)
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(12)
  doc.text(razonSocial, xTexto, 20)

  doc.setFont('helvetica', 'normal')
  doc.setFontSize(7.5)
  const lineasEmpresa = [
    [empresa.rut ? `RUT: ${empresa.rut}` : '', empresa.activity ? `Giro: ${empresa.activity}` : '']
      .filter(Boolean).join('   |   '),
    [empresa.address, empresa.city].filter(Boolean).join(', '),
  ].filter(Boolean)
  lineasEmpresa.forEach((linea, i) => doc.text(linea, xTexto, 25 + i * 4))

  doc.setFont('helvetica', 'bold')
  doc.setFontSize(10)
  doc.text('LIQUIDACIÓN DE REMUNERACIONES', 210 - M - 4, 19, { align: 'right' })
  doc.setFont('helvetica', 'normal')
  doc.setFontSize(7.5)
  doc.text(`N° ${String(payroll.id).padStart(6, '0')}`, 210 - M - 4, 24, { align: 'right' })
  doc.text(`Periodo: ${periodoLabel(payroll.period)}`, 210 - M - 4, 28.5, { align: 'right' })
  doc.text(`Emisión: ${fmtFecha(payroll.date)}`, 210 - M - 4, 33, { align: 'right' })

  doc.setTextColor(0, 0, 0)

  // ---------- Identificación del trabajador ----------
  autoTable(doc, {
    startY: 42,
    margin: { left: M, right: M },
    theme: 'grid',
    styles: { fontSize: 8, cellPadding: 2, lineColor: LINEA, lineWidth: 0.1, textColor: [30, 41, 59] },
    body: [
      ['Trabajador', payroll.employee_name || '', 'RUT', formatRut(payroll.rut || '')],
      ['Cargo', payroll.position || employee?.position || '', 'Contrato',
        payroll.contract_type || employee?.contract_type || ''],
      ['AFP', esHonorarios ? 'No aplica' : (payroll.afp_code || ''),
        'Salud', esHonorarios ? 'No aplica' : (payroll.health_system || '')],
    ],
    columnStyles: {
      0: { fontStyle: 'bold', fillColor: GRIS, cellWidth: 24 },
      1: { cellWidth: 63 },
      2: { fontStyle: 'bold', fillColor: GRIS, cellWidth: 24 },
      3: { cellWidth: 57 },
    },
  })

  const yTabla = finalY(doc, 42) + 6

  // ---------- Haberes (valores numéricos) ----------
  const base = payroll.base_salary || 0
  const bonos = payroll.bonuses || 0
  const extras = payroll.overtime || 0
  let haberes
  if (base === 0 && bonos === 0 && extras === 0 && payroll.gross_salary) {
    haberes = [{ label: 'Sueldo bruto', monto: payroll.gross_salary }]
  } else {
    haberes = [
      { label: 'Sueldo base', monto: base },
      { label: 'Bonos imponibles', monto: bonos },
      { label: 'Horas extras', monto: extras },
    ].filter((h) => h.monto > 0)
  }
  const totalHaberes = haberes.reduce((acc, h) => acc + h.monto, 0)

  // ---------- Descuentos ----------
  const descuentos = []
  if (esHonorarios) {
    descuentos.push({ label: 'Retención honorarios (15,25%)', monto: payroll.retention_amount || 0 })
  } else {
    const tasa = payroll.afp_rate ? ` (${(payroll.afp_rate * 100).toFixed(2)}%)` : ''
    descuentos.push({ label: `AFP ${payroll.afp_code || ''}${tasa}`.trim(), monto: payroll.afp_amount || 0 })
    descuentos.push({
      label: `Salud ${payroll.health_system === 'Isapre' ? 'Isapre' : 'Fonasa (7%)'}`,
      monto: payroll.health_amount || 0,
    })
    if ((payroll.unemployment_amount || 0) > 0) {
      descuentos.push({ label: 'Seguro de cesantía (0,6%)', monto: payroll.unemployment_amount })
    }
  }
  const totalDescuentos = descuentos.reduce((acc, d) => acc + d.monto, 0)

  const estiloLado = {
    theme: 'grid',
    styles: { fontSize: 8, cellPadding: 2, lineColor: LINEA, lineWidth: 0.1, textColor: [30, 41, 59] },
    headStyles: { fillColor: SLATE, textColor: 255, fontSize: 8, fontStyle: 'bold', halign: 'left' },
    columnStyles: { 0: { cellWidth: 56 }, 1: { cellWidth: 32, halign: 'right' } },
  }

  autoTable(doc, {
    ...estiloLado,
    startY: yTabla,
    margin: { left: M, right: 108 },
    head: [['HABERES', 'MONTO']],
    body: haberes.map((h) => [h.label, clp(h.monto)]),
    foot: [['Total haberes', clp(totalHaberes)]],
    footStyles: { fillColor: GRIS, textColor: [30, 41, 59], fontStyle: 'bold' },
  })
  const yIzquierda = finalY(doc, yTabla)

  autoTable(doc, {
    ...estiloLado,
    startY: yTabla,
    margin: { left: 108, right: M },
    head: [['DESCUENTOS', 'MONTO']],
    body: descuentos.map((d) => [d.label, clp(d.monto)]),
    foot: [['Total descuentos', clp(totalDescuentos)]],
    footStyles: { fillColor: GRIS, textColor: [30, 41, 59], fontStyle: 'bold' },
  })
  const yDerecha = finalY(doc, yTabla)

  const yFin = Math.max(yIzquierda, yDerecha) + 6

  // ---------- Líquido a pagar ----------
  doc.setFillColor(...SLATE)
  doc.rect(M, yFin, ANCHO, 14, 'F')
  doc.setTextColor(255, 255, 255)
  doc.setFont('helvetica', 'bold')
  doc.setFontSize(10)
  doc.text('LÍQUIDO A PAGAR', M + 4, yFin + 9)
  doc.setFontSize(13)
  doc.text(clp(payroll.net_salary), 210 - M - 4, yFin + 9.5, { align: 'right' })
  doc.setTextColor(0, 0, 0)

  // ---------- Aportes del empleador ----------
  let yNota = yFin + 22
  if (!esHonorarios) {
    const aportes = [
      ['SIS (1,27%)', clp(payroll.sis_amount || 0)],
      [`Seguro de cesantía (${payroll.contract_type === 'Indefinido' ? '2,4%' : '3,0%'})`,
        clp(payroll.cesantia_employer_amount || 0)],
    ]
    if ((payroll.mutual_amount || 0) > 0) {
      aportes.push(['Accidentes del trabajo (mutual)', clp(payroll.mutual_amount)])
    }

    autoTable(doc, {
      startY: yFin + 18,
      margin: { left: M, right: M },
      theme: 'grid',
      styles: { fontSize: 8, cellPadding: 2, lineColor: LINEA, lineWidth: 0.1, textColor: [30, 41, 59] },
      head: [['APORTES DEL EMPLEADOR', 'MONTO']],
      headStyles: { fillColor: [71, 85, 105], textColor: 255, fontSize: 8, fontStyle: 'bold' },
      body: aportes,
      foot: [['Costo total empresa', clp(payroll.employer_cost || 0)]],
      footStyles: { fillColor: GRIS, textColor: [30, 41, 59], fontStyle: 'bold' },
      columnStyles: { 0: { cellWidth: 120 }, 1: { cellWidth: 62, halign: 'right' } },
    })
    yNota = finalY(doc, yFin + 18) + 8
  }

  // ---------- Nota legal ----------
  doc.setFont('helvetica', 'normal')
  doc.setFontSize(7)
  doc.setTextColor(100, 116, 139)
  const nota = esHonorarios
    ? 'El presente documento corresponde a una liquidación de honorarios. La retención de impuestos se aplica según la normativa vigente y no constituye cotización previsional.'
    : 'Los descuentos legales consideran AFP, cotización de salud y seguro de cesantía según la normativa vigente. Los aportes del empleador (SIS, cesantía y mutual) no se descuentan del trabajador.'
  const notaCesantia = payroll.cesantia_mode === 'exento'
    ? ' Trabajador no afecto al seguro de cesantía (sueldo empresarial).'
    : (payroll.cesantia_mode === 'voluntario'
      ? ' El aporte al seguro de cesantía se efectúa de forma voluntaria.'
      : '')
  const notaUf = payroll.uf_value > 0
    ? ` Topes imponibles calculados con la UF de $${new Intl.NumberFormat('es-CL').format(payroll.uf_value)}.`
    : ''
  doc.text(doc.splitTextToSize(nota + notaCesantia + notaUf, ANCHO), M, yNota)

  // ---------- Firmas ----------
  const yFirma = Math.min(250, yNota + 26)
  doc.setDrawColor(...LINEA)
  doc.line(M, yFirma, M + 70, yFirma)
  doc.line(210 - M - 70, yFirma, 210 - M, yFirma)
  doc.setTextColor(30, 41, 59)
  doc.setFontSize(7.5)
  doc.text(empresa.representative || razonSocial, M, yFirma + 4.5)
  doc.text('Empleador', M, yFirma + 8.5)
  doc.text(payroll.employee_name || '', 210 - M - 70, yFirma + 4.5)
  doc.text(`Recibí conforme — RUT ${formatRut(payroll.rut || '')}`, 210 - M - 70, yFirma + 8.5)

  // ---------- Pie ----------
  doc.setFontSize(6.5)
  doc.setTextColor(148, 163, 184)
  doc.text(`Documento generado el ${fmtFecha()} por Pro Pyme · ${razonSocial}`,
    105, 285, { align: 'center' })

  doc.save(`Liquidacion_${(payroll.rut || 'trabajador').replace(/[^\dkK]/g, '')}_${payroll.period}.pdf`)
}
