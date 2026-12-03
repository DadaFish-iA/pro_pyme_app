import { useState } from 'react'
import { formatRut, isValidRut, formatMoney } from '../lib/format'
import { calcularLiquidacion, AFP_COMISIONES, SALUD_INSTITUCIONES } from '../lib/payroll'
import { IconX } from './Icons'

const API_URL = '/api'

const VACIO = {
  rut: '', first_name: '', last_name: '', mother_last_name: '', position: '',
  contract_type: 'Indefinido', base_salary: '',
  sex: '', nationality: '0', pension_regime: 'AFP', family_allowance_tranche: 'D',
  afp_code: 'Habitat', health_institution: '07',
  health_plan_value: '', health_plan_currency: '1', health_contract_number: '',
  cesantia_mode: 'obligatorio',
}

export default function EmpleadoModal({ employee, company, onClose, onSaved }) {
  const [form, setForm] = useState(() => (employee
    ? { ...VACIO, ...employee, rut: formatRut(employee.rut) }
    : VACIO))
  const [rutError, setRutError] = useState('')
  const [guardando, setGuardando] = useState(false)

  const esFonasa = form.health_institution === '07'

  const preview = calcularLiquidacion({
    base: parseFloat(form.base_salary) || 0,
    afpCode: form.afp_code,
    healthSystem: esFonasa ? 'Fonasa' : 'Isapre',
    healthPlanValue: parseFloat(form.health_plan_value) || 0,
    healthPlanCurrency: form.health_plan_currency,
    contractType: form.contract_type,
    ufValue: parseFloat(company?.uf_value) || 39000,
    mutualCode: company?.mutual_code || '00',
    mutualRate: parseFloat(company?.mutual_rate) || 0,
  })

  const guardar = async (e) => {
    e.preventDefault()
    if (!isValidRut(form.rut)) { setRutError('El RUT ingresado no es válido.'); return }
    if (!form.sex) return alert('Falta el sexo: Previred lo exige para declarar la nómina.')
    if (!esFonasa && !form.health_contract_number.trim()) {
      return alert('Falta el FUN (número de contrato de la Isapre).')
    }
    setRutError('')
    setGuardando(true)
    try {
      const payload = {
        ...form,
        health_system: esFonasa ? 'Fonasa' : 'Isapre',
        base_salary: parseFloat(form.base_salary),
        health_plan_value: parseFloat(form.health_plan_value) || 0,
      }
      const url = employee ? `${API_URL}/employees/${employee.id}` : `${API_URL}/employees`
      const response = await fetch(url, {
        method: employee ? 'PUT' : 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
      if (response.ok) { onSaved(); onClose() }
      else { const err = await response.json(); alert(err.detail || 'Error al guardar') }
    } catch { alert('Error de conexión') } finally { setGuardando(false) }
  }

  return (
    <div className="modal-overlay">
      <div className="modal-content">
        <div className="modal-header">
          <h2>{employee ? 'Editar ficha del trabajador' : 'Nuevo trabajador'}</h2>
          <button className="btn-close" onClick={onClose}><IconX /></button>
        </div>

        <form onSubmit={guardar}>
          <div className="form-grid">
            <div className="form-group">
              <label>RUT</label>
              <input type="text" value={form.rut}
                onChange={(e) => { setForm({ ...form, rut: formatRut(e.target.value) }); if (rutError) setRutError('') }}
                className={rutError ? 'error' : ''} placeholder="12.345.678-9" required />
              {rutError && <span className="field-error">{rutError}</span>}
            </div>
            <div className="form-group">
              <label>Nombres</label>
              <input type="text" value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} required />
            </div>
            <div className="form-group">
              <label>Apellido paterno</label>
              <input type="text" value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} required />
            </div>
          </div>

          <div className="form-grid">
            <div className="form-group">
              <label>Apellido materno</label>
              <input type="text" value={form.mother_last_name} onChange={(e) => setForm({ ...form, mother_last_name: e.target.value })} />
            </div>
            <div className="form-group">
              <label>Cargo</label>
              <input type="text" value={form.position} onChange={(e) => setForm({ ...form, position: e.target.value })} required />
            </div>
            <div className="form-group">
              <label>Tipo de contrato</label>
              <select value={form.contract_type} onChange={(e) => setForm({ ...form, contract_type: e.target.value })}>
                <option value="Indefinido">Indefinido</option>
                <option value="Plazo Fijo">Plazo fijo</option>
                <option value="Honorarios">Honorarios (boleta)</option>
              </select>
            </div>
          </div>

          <div className="form-grid">
            <div className="form-group">
              <label>Sueldo base bruto ($)</label>
              <input type="number" min="0" step="any" value={form.base_salary}
                onChange={(e) => setForm({ ...form, base_salary: e.target.value })} required />
            </div>
            <div className="form-group">
              <label>Sexo</label>
              <select value={form.sex} onChange={(e) => setForm({ ...form, sex: e.target.value })} required>
                <option value="">Seleccionar…</option>
                <option value="M">Masculino</option>
                <option value="F">Femenino</option>
              </select>
            </div>
            <div className="form-group">
              <label>Nacionalidad</label>
              <select value={form.nationality} onChange={(e) => setForm({ ...form, nationality: e.target.value })}>
                <option value="0">Chilena</option>
                <option value="1">Extranjera</option>
              </select>
            </div>
          </div>

          <div className="form-grid">
            <div className="form-group">
              <label>AFP</label>
              <select value={form.afp_code} onChange={(e) => setForm({ ...form, afp_code: e.target.value })}>
                {Object.keys(AFP_COMISIONES).map((afp) => <option key={afp} value={afp}>{afp}</option>)}
              </select>
            </div>
            <div className="form-group">
              <label>Institución de salud</label>
              <select value={form.health_institution} onChange={(e) => setForm({ ...form, health_institution: e.target.value })}>
                {Object.entries(SALUD_INSTITUCIONES).map(([codigo, nombre]) => (
                  <option key={codigo} value={codigo}>{nombre}</option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label>Régimen previsional</label>
              <select value={form.pension_regime} onChange={(e) => setForm({ ...form, pension_regime: e.target.value })}>
                <option value="AFP">AFP</option>
                <option value="INP">IPS (ex-INP)</option>
                <option value="SIP">Sin institución previsional</option>
              </select>
            </div>
          </div>

          {!esFonasa && (
            <div className="form-grid">
              <div className="form-group">
                <label>Valor plan Isapre</label>
                <input type="number" min="0" step="any" value={form.health_plan_value}
                  onChange={(e) => setForm({ ...form, health_plan_value: e.target.value })} />
              </div>
              <div className="form-group">
                <label>Moneda del plan</label>
                <select value={form.health_plan_currency} onChange={(e) => setForm({ ...form, health_plan_currency: e.target.value })}>
                  <option value="1">Pesos</option>
                  <option value="2">UF</option>
                </select>
              </div>
              <div className="form-group">
                <label>FUN (N° de contrato)</label>
                <input type="text" value={form.health_contract_number}
                  onChange={(e) => setForm({ ...form, health_contract_number: e.target.value })}
                  placeholder="Número de contrato de la Isapre" />
              </div>
            </div>
          )}

          <div className="form-grid">
            <div className="form-group">
              <label>Seguro de cesantía</label>
              <select value={form.cesantia_mode} onChange={(e) => setForm({ ...form, cesantia_mode: e.target.value })}>
                <option value="obligatorio">Obligatorio (trabajador dependiente)</option>
                <option value="exento">No afecto — sueldo empresarial</option>
                <option value="voluntario">No afecto, pero cotizando igual</option>
              </select>
            </div>
            <div className="form-group">
              <label>Tramo asignación familiar</label>
              <select value={form.family_allowance_tranche} onChange={(e) => setForm({ ...form, family_allowance_tranche: e.target.value })}>
                <option value="A">Primer tramo</option>
                <option value="B">Segundo tramo</option>
                <option value="C">Tercer tramo</option>
                <option value="D">Sin derecho</option>
              </select>
            </div>
          </div>

          {form.cesantia_mode !== 'obligatorio' && (
            <div className="aviso-inline">
              {form.cesantia_mode === 'exento'
                ? 'Sin contrato de trabajo no hay cotización de cesantía: se informará en cero en Previred y la liquidación lo dejará por escrito.'
                : 'Se cotizará igual que un dependiente. Ojo: el formato de Previred no distingue un aporte voluntario de uno obligatorio.'}
            </div>
          )}

          {preview.bruto > 0 && (
            <div className="preview-box">
              <div className="preview-row">
                <span>Bruto mensual</span><strong>{formatMoney(preview.bruto)}</strong>
              </div>
              {preview.descuentos.map((d) => (
                <div className="preview-row deduction-row" key={d.label}>
                  <span>{d.label}</span><span>-{formatMoney(d.monto)}</span>
                </div>
              ))}
              <div className="preview-row preview-total">
                <span>Líquido estimado</span><strong>{formatMoney(preview.liquido)}</strong>
              </div>
              <div className="preview-row preview-aportes">
                <span>Aportes del empleador</span><span>{formatMoney(preview.sis + preview.cesantiaEmpleador + preview.mutual)}</span>
              </div>
              <div className="preview-row">
                <span>Costo total empresa</span><strong>{formatMoney(preview.costoEmpresa)}</strong>
              </div>
              <p className="preview-note">
                Estimación con topes imponibles y descuentos legales mínimos. El monto final puede variar
                según el plan de Isapre, cotizaciones adicionales o bonos imponibles.
              </p>
            </div>
          )}

          <button type="submit" className="btn-submit" style={{ marginTop: '20px' }} disabled={guardando}>
            {guardando ? 'Guardando...' : 'Guardar ficha'}
          </button>
        </form>
      </div>
    </div>
  )
}
