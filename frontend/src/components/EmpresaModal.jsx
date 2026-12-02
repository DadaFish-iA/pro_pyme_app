import { useState, useEffect } from 'react'
import { formatRut } from '../lib/format'
import { MUTUALIDADES, CCAF } from '../lib/payroll'
import { IconX } from './Icons'

const API_URL = '/api'
const VACIO = {
  name: '', rut: '', activity: '', address: '', city: '', representative: '',
  mutual_code: '00', mutual_rate: '', ccaf_code: '00', uf_value: '39000',
}

export default function EmpresaModal({ company, onClose, onSaved }) {
  const [form, setForm] = useState(() => ({
    ...VACIO,
    ...(company || {}),
    rut: company?.rut ? formatRut(company.rut) : '',
    mutual_rate: company?.mutual_rate ? String(company.mutual_rate * 100) : '',
    uf_value: String(company?.uf_value || 39000),
  }))
  const [guardando, setGuardando] = useState(false)
  const [ufSii, setUfSii] = useState(null)
  const [consultando, setConsultando] = useState(false)

  const tasa = parseFloat(form.mutual_rate) || 0

  const consultarUf = async () => {
    setConsultando(true)
    try {
      const r = await fetch(`${API_URL}/uf`)
      const data = await r.json()
      setUfSii(data)
    } catch {
      setUfSii({ error: true })
    } finally {
      setConsultando(false)
    }
  }

  useEffect(() => { consultarUf() }, [])

  const guardar = async (e) => {
    e.preventDefault()
    setGuardando(true)
    try {
      const payload = {
        ...form,
        mutual_rate: (parseFloat(form.mutual_rate) || 0) / 100,
        uf_value: parseFloat(form.uf_value) || 39000,
      }
      const response = await fetch(`${API_URL}/company`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
      if (response.ok) { onSaved(); onClose() } else alert('Error al guardar los datos de la empresa')
    } catch { alert('Error de conexión') } finally { setGuardando(false) }
  }

  return (
    <div className="modal-overlay">
      <div className="modal-content">
        <div className="modal-header">
          <h2>Datos de la empresa</h2>
          <button className="btn-close" onClick={onClose}><IconX /></button>
        </div>
        <p className="modal-hint">
          Encabezado de cada liquidación y datos que exige el archivo de Previred.
        </p>
        <form onSubmit={guardar}>
          <div className="form-grid">
            <div className="form-group" style={{ gridColumn: 'span 2' }}>
              <label>Razón social</label>
              <input type="text" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required />
            </div>
            <div className="form-group">
              <label>RUT empresa</label>
              <input type="text" value={form.rut} onChange={(e) => setForm({ ...form, rut: formatRut(e.target.value) })} placeholder="76.543.210-K" />
            </div>
          </div>
          <div className="form-grid">
            <div className="form-group">
              <label>Giro</label>
              <input type="text" value={form.activity} onChange={(e) => setForm({ ...form, activity: e.target.value })} placeholder="Ej: Servicios de consultoría" />
            </div>
            <div className="form-group">
              <label>Dirección</label>
              <input type="text" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
            </div>
            <div className="form-group">
              <label>Comuna / Ciudad</label>
              <input type="text" value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} />
            </div>
          </div>
          <div className="form-grid">
            <div className="form-group">
              <label>Representante legal</label>
              <input type="text" value={form.representative} onChange={(e) => setForm({ ...form, representative: e.target.value })}
                placeholder="Nombre de quien firma" />
            </div>
          </div>

          <div className="form-separator">Previsión y Previred</div>

          <div className="form-grid">
            <div className="form-group">
              <label>Mutualidad de accidentes</label>
              <select value={form.mutual_code} onChange={(e) => setForm({ ...form, mutual_code: e.target.value })}>
                {Object.entries(MUTUALIDADES).map(([codigo, nombre]) => (
                  <option key={codigo} value={codigo}>{nombre}</option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label>Tasa mutual (%)</label>
              <input type="number" min="0" step="0.01" value={form.mutual_rate}
                onChange={(e) => setForm({ ...form, mutual_rate: e.target.value })}
                placeholder="Ej: 1,5" disabled={form.mutual_code === '00'} />
            </div>
            <div className="form-group">
              <label>Caja de compensación</label>
              <select value={form.ccaf_code} onChange={(e) => setForm({ ...form, ccaf_code: e.target.value })}>
                {Object.entries(CCAF).map(([codigo, nombre]) => (
                  <option key={codigo} value={codigo}>{nombre}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="uf-panel">
            <div className="uf-panel-head">
              <span>Valor de la UF</span>
              <button type="button" className="btn-secondary small" onClick={consultarUf} disabled={consultando}>
                {consultando ? 'Consultando…' : 'Consultar SII'}
              </button>
            </div>
            <div className="uf-panel-body">
              <strong>
                {ufSii?.hoy ? `$${ufSii.hoy.valor.toLocaleString('es-CL')}` : '—'}
              </strong>
              <span>
                {ufSii?.hoy ? `al ${ufSii.hoy.fecha} (SII)` : (ufSii?.error ? 'sin conexión con el SII' : 'consultando…')}
              </span>
            </div>
            <p className="field-hint">
              Para los topes imponibles se usa la UF del <strong>último día del mes anterior</strong> al
              periodo de la liquidación (AFP y salud 81,6 UF · cesantía 122,4 UF). Se obtiene sola del SII
              al emitir; el valor de abajo es solo el respaldo si el SII no responde.
            </p>
            <div className="form-group" style={{ marginTop: '10px' }}>
              <label>UF de respaldo</label>
              <input type="number" min="1" step="0.01" value={form.uf_value}
                onChange={(e) => setForm({ ...form, uf_value: e.target.value })} />
            </div>
            {tasa > 0 && form.mutual_code !== '00' && (
              <span className="field-hint">Tasa mutual aplicada: {tasa.toFixed(2)}%.</span>
            )}
          </div>

          <button type="submit" className="btn-submit" disabled={guardando}>
            {guardando ? 'Guardando...' : 'Guardar datos'}
          </button>
        </form>
      </div>
    </div>
  )
}
