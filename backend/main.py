from fastapi import FastAPI, Depends, HTTPException, Response, Form, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from database import engine, Base, SessionLocal, run_light_migrations
import models
import previred
import uf
from pydantic import BaseModel
from typing import Optional
import datetime
import calendar
import io
import os
import shutil
import uuid
from PIL import Image

Base.metadata.create_all(bind=engine)
run_light_migrations()

app = FastAPI(title="Pro Pyme API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

os.makedirs("static/uploads", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class EmployeeInput(BaseModel):
    rut: str; first_name: str; last_name: str; position: str
    afp_code: str; health_system: str; health_plan_value: float
    contract_type: str; base_salary: float
    # Datos que exige el archivo de Previred (con valores por defecto por compatibilidad)
    mother_last_name: str = ""
    sex: str = ""
    nationality: str = "0"
    pension_regime: str = "AFP"
    family_allowance_tranche: str = "D"
    health_institution: str = "07"
    health_plan_currency: str = "1"
    health_contract_number: str = ""
    cesantia_mode: str = "obligatorio"


class PayrollInput(BaseModel):
    employee_id: int; period: str; gross_salary: float
    bonuses: float = 0.0; overtime: float = 0.0
    days_worked: int = 30


class CompanyInput(BaseModel):
    name: str = ""; rut: str = ""; address: str = ""
    city: str = ""; activity: str = ""; representative: str = ""
    # Datos para el archivo de Previred
    mutual_code: str = "00"
    mutual_rate: float = 0.0
    ccaf_code: str = "00"
    uf_value: float = 39000.0


# --- TRANSACCIONES ---
@app.get("/api/transactions")
def get_transactions(db: Session = Depends(get_db)):
    return db.query(models.Transaction).order_by(models.Transaction.date.desc()).all()


def _calcular_iva(amount: float, document_type: str) -> float:
    """El monto que se ingresa es el TOTAL (bruto); el IVA se despeja de ahí."""
    if document_type == "Factura":
        return round(amount - (amount / 1.19), 2)
    return 0.0


def _guardar_adjunto(receipt: UploadFile) -> str:
    ext = os.path.splitext(receipt.filename)[1]
    name = f"{uuid.uuid4()}{ext}"
    with open(f"static/uploads/{name}", "wb") as buffer:
        shutil.copyfileobj(receipt.file, buffer)
    return f"/static/uploads/{name}"


@app.post("/api/transactions")
def create_transaction(
    date: str = Form(...), type: str = Form(...), amount: float = Form(...),
    description: str = Form(...), category: str = Form(None),
    document_type: str = Form("Factura"),
    receipt: UploadFile = File(None), db: Session = Depends(get_db)
):
    image_path = None
    if receipt and document_type != "Gasto sin Documento":
        image_path = _guardar_adjunto(receipt)

    nueva_tx = models.Transaction(
        date=datetime.datetime.fromisoformat(date.replace("Z", "+00:00")),
        type=type, amount=amount, description=description, category=category,
        document_type=document_type, tax_amount=_calcular_iva(amount, document_type),
        receipt_image=image_path
    )
    db.add(nueva_tx); db.commit(); db.refresh(nueva_tx)
    return nueva_tx


@app.put("/api/transactions/{tx_id}")
def update_transaction(
    tx_id: int,
    date: str = Form(...), type: str = Form(...), amount: float = Form(...),
    description: str = Form(...), category: str = Form(None),
    document_type: str = Form("Factura"),
    receipt: UploadFile = File(None),
    remove_receipt: bool = Form(False),
    db: Session = Depends(get_db)
):
    tx = db.query(models.Transaction).filter(models.Transaction.id == tx_id).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Movimiento no encontrado")

    tx.date = datetime.datetime.fromisoformat(date.replace("Z", "+00:00"))
    tx.type = type
    tx.amount = amount
    tx.description = description
    tx.category = category
    tx.document_type = document_type
    tx.tax_amount = _calcular_iva(amount, document_type)

    if remove_receipt and tx.receipt_image:
        try:
            os.remove(tx.receipt_image.lstrip('/'))
        except OSError:
            pass
        tx.receipt_image = None

    if receipt and document_type != "Gasto sin Documento":
        if tx.receipt_image:
            try:
                os.remove(tx.receipt_image.lstrip('/'))
            except OSError:
                pass
        tx.receipt_image = _guardar_adjunto(receipt)
    elif document_type == "Gasto sin Documento":
        tx.receipt_image = None

    db.commit(); db.refresh(tx)
    return tx


@app.delete("/api/transactions/{tx_id}")
def delete_transaction(tx_id: int, db: Session = Depends(get_db)):
    tx = db.query(models.Transaction).filter(models.Transaction.id == tx_id).first()
    if not tx:
        raise HTTPException(status_code=404, detail="No encontrada")
    if tx.receipt_image:
        try:
            os.remove(tx.receipt_image.lstrip('/'))
        except OSError:
            pass
    db.delete(tx); db.commit()
    return {"status": "success"}


# --- EMPLEADOS ---
@app.get("/api/employees")
def get_employees(db: Session = Depends(get_db)):
    return db.query(models.Employee).all()


@app.post("/api/employees")
def create_employee(data: EmployeeInput, db: Session = Depends(get_db)):
    if db.query(models.Employee).filter(models.Employee.rut == data.rut).first():
        raise HTTPException(status_code=400, detail="El RUT ya está registrado")
    nuevo = models.Employee(**data.model_dump())
    db.add(nuevo); db.commit(); db.refresh(nuevo)
    return nuevo


@app.put("/api/employees/{emp_id}")
def update_employee(emp_id: int, data: EmployeeInput, db: Session = Depends(get_db)):
    emp = db.query(models.Employee).filter(models.Employee.id == emp_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    duplicado = db.query(models.Employee).filter(
        models.Employee.rut == data.rut, models.Employee.id != emp_id
    ).first()
    if duplicado:
        raise HTTPException(status_code=400, detail="Ese RUT pertenece a otro trabajador")
    for key, value in data.model_dump().items():
        setattr(emp, key, value)
    db.commit(); db.refresh(emp)
    return emp


@app.delete("/api/employees/{emp_id}")
def delete_employee(emp_id: int, db: Session = Depends(get_db)):
    emp = db.query(models.Employee).filter(models.Employee.id == emp_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    db.delete(emp); db.commit()
    return {"status": "success"}


# --- VALOR DE LA UF (SII) ---
def _guardar_uf(db: Session, datos: dict) -> int:
    cambios = 0
    for fecha, valor in datos.items():
        registro = db.query(models.UfValue).filter(models.UfValue.fecha == fecha).first()
        if registro:
            if abs((registro.valor or 0) - valor) > 0.001:
                registro.valor = valor
                registro.actualizado = datetime.datetime.now()
                cambios += 1
        else:
            db.add(models.UfValue(fecha=fecha, valor=valor, fuente="SII"))
            cambios += 1
    if cambios:
        db.commit()
    return cambios


def _uf_en_fecha(db: Session, fecha: str):
    registro = db.query(models.UfValue).filter(models.UfValue.fecha == fecha).first()
    if registro:
        return registro
    try:
        _guardar_uf(db, uf.descargar_anio(int(fecha[:4])))
    except Exception:
        return None
    return db.query(models.UfValue).filter(models.UfValue.fecha == fecha).first()


def _uf_para_periodo(db: Session, period: str):
    """UF del último día del mes anterior al periodo: la que aplica a los topes."""
    anio, mes = map(int, period.split("-"))
    fin_anterior = datetime.date(anio, mes, 1) - datetime.timedelta(days=1)
    registro = _uf_en_fecha(db, fin_anterior.isoformat())
    if registro:
        return registro.valor, registro.fecha, "SII"
    # si ese día no está publicado, se usa el último valor anterior conocido
    registro = (db.query(models.UfValue)
                .filter(models.UfValue.fecha <= fin_anterior.isoformat())
                .order_by(models.UfValue.fecha.desc()).first())
    if registro:
        return registro.valor, registro.fecha, "SII (último disponible)"
    return None, None, None


@app.get("/api/uf")
def get_uf(periodo: Optional[str] = None, db: Session = Depends(get_db)):
    """Valor de la UF del día y, si se pide un periodo, la que aplica a sus topes."""
    try:
        _guardar_uf(db, uf.descargar_anio(datetime.date.today().year))
    except Exception:
        pass

    # "hoy" es el valor del día; "ultimo" puede ser posterior, porque el SII
    # publica la UF con varios días de anticipación.
    hoy_iso = datetime.date.today().isoformat()
    del_dia = db.query(models.UfValue).filter(models.UfValue.fecha == hoy_iso).first()
    ultimo = db.query(models.UfValue).order_by(models.UfValue.fecha.desc()).first()
    respuesta = {
        "hoy": {"fecha": del_dia.fecha, "valor": del_dia.valor} if del_dia else None,
        "ultimo": {"fecha": ultimo.fecha, "valor": ultimo.valor} if ultimo else None,
        "periodo": None,
        "aplicable": None,
    }
    if periodo:
        if len(periodo.split("-")) != 2:
            raise HTTPException(status_code=400, detail="Periodo inválido: use AAAA-MM.")
        valor, fecha, fuente = _uf_para_periodo(db, periodo)
        respuesta["periodo"] = periodo
        if valor:
            respuesta["aplicable"] = {"fecha": fecha, "valor": valor, "fuente": fuente}
    return respuesta


@app.post("/api/uf/actualizar")
def actualizar_uf(anio: Optional[int] = None, db: Session = Depends(get_db)):
    objetivo = anio or datetime.date.today().year
    try:
        datos = uf.descargar_anio(objetivo)
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"No se pudo consultar el SII: {error}")
    cambios = _guardar_uf(db, datos)
    return {"anio": objetivo, "valores_recibidos": len(datos), "cambios": cambios}


# --- LIQUIDACIONES ---
# Comisión de cada AFP, que paga el trabajador además del 10% obligatorio.
# Actualizar cuando la Superintendencia de Pensiones cambie las tasas.
AFP_COMISIONES = {"Habitat": 0.0127, "Cuprum": 0.0144, "Modelo": 0.0058, "Capital": 0.0144,
                  "Provida": 0.0145, "PlanVital": 0.0116, "Uno": 0.0069}
AFP_OBLIGATORIO = 0.10
SIS_TASA = 0.0127                        # cargo del empleador
SALUD_TASA = 0.07
CESANTIA_TRABAJADOR_INDEFINIDO = 0.006
CESANTIA_EMPLEADOR_INDEFINIDO = 0.024
CESANTIA_EMPLEADOR_PLAZO_FIJO = 0.030
# Topes imponibles expresados en UF (Superintendencia de Pensiones)
TOPE_AFP_UF = 81.6
TOPE_SALUD_UF = 81.6
TOPE_CESANTIA_UF = 122.4
HONORARIOS_RETENTION = 0.1525
HONORARIOS_MINIMO = 220417


@app.get("/api/payroll")
def get_payrolls(db: Session = Depends(get_db)):
    payrolls = db.query(models.Payroll).order_by(models.Payroll.date.desc()).all()
    result = []
    for p in payrolls:
        emp = p.employee
        result.append({
            "id": p.id, "employee_id": p.employee_id,
            "employee_name": f"{emp.first_name} {emp.last_name}" if emp else "",
            "rut": emp.rut if emp else "",
            "position": emp.position if emp else "",
            "contract_type": emp.contract_type if emp else "",
            "afp_code": emp.afp_code if emp else "",
            "health_system": emp.health_system if emp else "",
            "period": p.period,
            "base_salary": p.base_salary or 0.0,
            "bonuses": p.bonuses or 0.0,
            "overtime": p.overtime or 0.0,
            "gross_salary": p.gross_salary,
            "days_worked": p.days_worked or 30,
            "taxable_income": p.taxable_income or 0.0,
            "afp_rate": p.afp_rate or 0.0,
            "afp_amount": p.afp_amount,
            "sis_amount": p.sis_amount or 0.0,
            "health_amount": p.health_amount,
            "unemployment_amount": p.unemployment_amount,
            "cesantia_employer_amount": p.cesantia_employer_amount or 0.0,
            "cesantia_mode": p.cesantia_mode or "obligatorio",
            "mutual_amount": p.mutual_amount or 0.0,
            "employer_cost": p.employer_cost or 0.0,
            "uf_value": p.uf_value or 0.0,
            "retention_amount": p.retention_amount or 0.0,
            "net_salary": p.net_salary,
            "date": p.date,
            # datos que necesita el archivo de Previred
            "sex": emp.sex if emp else "",
            "nationality": emp.nationality if emp else "0",
            "mother_last_name": emp.mother_last_name if emp else "",
            "health_institution": emp.health_institution if emp else "",
            "health_system": emp.health_system if emp else "",
        })
    return result


@app.post("/api/payroll")
def calculate_payroll(data: PayrollInput, db: Session = Depends(get_db)):
    emp = db.query(models.Employee).filter(models.Employee.id == data.employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")

    existing = db.query(models.Payroll).filter(
        models.Payroll.employee_id == data.employee_id,
        models.Payroll.period == data.period
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Ya existe una liquidación para este periodo.")

    base = data.gross_salary
    bonos = data.bonuses
    extras = data.overtime
    bruto_total = base + bonos + extras
    dias = min(max(int(data.days_worked or 30), 1), 30)
    company = _get_or_create_company(db)
    # La UF aplicable es la del último día del mes anterior al periodo.
    uf_periodo, uf_fecha, uf_fuente = _uf_para_periodo(db, data.period)
    if not uf_periodo:
        uf_periodo = company.uf_value or 39000.0
        uf_fecha, uf_fuente = None, "valor de respaldo configurado"
    uf_valor = uf_periodo

    afp_rate = 0.0
    retention = 0.0
    sis_amount = 0.0
    cesantia_empleador = 0.0
    mutual_amount = 0.0
    taxable_income = bruto_total

    if emp.contract_type == 'Honorarios':
        # No cotiza: no va en el archivo de Previred y no genera aportes del empleador.
        afp_amount = 0.0
        health_amount = 0.0
        unemployment_amount = 0.0
        retention = 0.0 if bruto_total < HONORARIOS_MINIMO else round(bruto_total * HONORARIOS_RETENTION, 2)
        net_salary = bruto_total - retention
        employer_cost = bruto_total
    else:
        # Renta imponible con tope (en UF) para cada tipo de cotización
        renta_afp = min(bruto_total, TOPE_AFP_UF * uf_valor) if uf_valor else bruto_total
        renta_salud = min(bruto_total, TOPE_SALUD_UF * uf_valor) if uf_valor else bruto_total
        renta_cesantia = min(bruto_total, TOPE_CESANTIA_UF * uf_valor) if uf_valor else bruto_total

        comision = AFP_COMISIONES.get(emp.afp_code, 0.0127)
        afp_rate = AFP_OBLIGATORIO + comision
        afp_amount = round(renta_afp * afp_rate, 2)
        sis_amount = round(renta_afp * SIS_TASA, 2)

        if emp.health_system == "Fonasa":
            health_amount = round(renta_salud * SALUD_TASA, 2)
        else:
            health_amount = round(max(renta_salud * SALUD_TASA, emp.health_plan_value or 0), 2)

        cesantia_mode = emp.cesantia_mode or "obligatorio"
        if cesantia_mode == "exento":
            # Sueldo empresarial sin contrato: no hay cotización de cesantía.
            # En Previred se informa con ceros (campos 100 a 102).
            unemployment_amount = 0.0
            cesantia_empleador = 0.0
        elif emp.contract_type == "Indefinido":
            unemployment_amount = round(renta_cesantia * CESANTIA_TRABAJADOR_INDEFINIDO, 2)
            cesantia_empleador = round(renta_cesantia * CESANTIA_EMPLEADOR_INDEFINIDO, 2)
        else:
            # Plazo fijo: el trabajador no aporta, el empleador paga 3,0%
            unemployment_amount = 0.0
            cesantia_empleador = round(renta_cesantia * CESANTIA_EMPLEADOR_PLAZO_FIJO, 2)

        if company.mutual_code and company.mutual_code != "00":
            mutual_amount = round(renta_afp * (company.mutual_rate or 0), 2)

        taxable_income = round(renta_afp, 2)
        net_salary = round(bruto_total - afp_amount - health_amount - unemployment_amount, 2)
        employer_cost = round(bruto_total + sis_amount + cesantia_empleador + mutual_amount, 2)

    nueva_liq = models.Payroll(
        employee_id=emp.id, period=data.period, days_worked=dias,
        base_salary=base, bonuses=bonos, overtime=extras,
        gross_salary=bruto_total, taxable_income=taxable_income,
        afp_rate=afp_rate, afp_amount=afp_amount, sis_amount=sis_amount,
        health_amount=health_amount, unemployment_amount=unemployment_amount,
        cesantia_employer_amount=cesantia_empleador, mutual_amount=mutual_amount,
        cesantia_mode=emp.cesantia_mode or "obligatorio",
        employer_cost=employer_cost, uf_value=uf_periodo,
        retention_amount=retention, net_salary=net_salary
    )
    db.add(nueva_liq)

    try:
        year, month = map(int, data.period.split('-'))
        last_day = calendar.monthrange(year, month)[1]
        tx_date = datetime.datetime(year, month, last_day, 12, 0, 0)
    except ValueError:
        tx_date = datetime.datetime.now()

    new_tx = models.Transaction(
        date=tx_date, type="EGRESO", amount=net_salary,
        description=f"Pago de sueldo {emp.first_name} {emp.last_name} - Periodo {data.period}",
        category="Sueldos", document_type="Liquidación", tax_amount=0.0
    )
    db.add(new_tx)
    db.commit(); db.refresh(nueva_liq)
    return {"status": "success", "id": nueva_liq.id}


@app.delete("/api/payroll/{payroll_id}")
def delete_payroll(payroll_id: int, db: Session = Depends(get_db)):
    payroll = db.query(models.Payroll).filter(models.Payroll.id == payroll_id).first()
    if not payroll:
        raise HTTPException(status_code=404, detail="Liquidación no encontrada")
    emp = payroll.employee
    if emp:
        desc_match = f"Pago de sueldo {emp.first_name} {emp.last_name} - Periodo {payroll.period}"
        tx = db.query(models.Transaction).filter(models.Transaction.description == desc_match).first()
        if tx:
            db.delete(tx)
    db.delete(payroll); db.commit()
    return {"status": "success"}


# --- EMPRESA (datos del emisor para la liquidación) ---
def _get_or_create_company(db: Session) -> models.Company:
    company = db.query(models.Company).first()
    if not company:
        company = models.Company(name="", rut="", address="", city="", activity="",
                                 representative="", mutual_code="00", mutual_rate=0.0,
                                 ccaf_code="00", uf_value=39000.0)
        db.add(company); db.commit(); db.refresh(company)
    return company


@app.get("/api/company")
def get_company(db: Session = Depends(get_db)):
    return _get_or_create_company(db)


@app.put("/api/company")
def update_company(data: CompanyInput, db: Session = Depends(get_db)):
    company = _get_or_create_company(db)
    for key, value in data.model_dump().items():
        setattr(company, key, value)
    db.commit(); db.refresh(company)
    return company


# --- ARCHIVO PARA PREVIRED ---
@app.get("/api/payroll/export-previred")
def export_previred(period: str, db: Session = Depends(get_db)):
    """Nóminas de Trabajadores para Previred: 105 campos por línea, separados por ";".

    Los trabajadores a honorarios no se informan. Si falta algún dato obligatorio se
    devuelve el detalle de lo que falta en lugar de un archivo que Previred rechazaría.
    """
    if not period or len(period.split("-")) != 2:
        raise HTTPException(status_code=400, detail="Periodo inválido: use el formato AAAA-MM.")

    payrolls = db.query(models.Payroll).filter(models.Payroll.period == period).all()
    if not payrolls:
        raise HTTPException(status_code=404, detail="No hay liquidaciones en el periodo " + period + ".")

    company = _get_or_create_company(db)

    dependientes = []
    for p in payrolls:
        emp = p.employee
        if not emp:
            continue
        if (emp.contract_type or "") == "Honorarios":
            continue
        dependientes.append((emp, p))

    if not dependientes:
        raise HTTPException(
            status_code=400,
            detail="El periodo solo tiene trabajadores a honorarios, que no se informan en esta nómina.",
        )

    problemas = []
    for emp, p in dependientes:
        problemas.extend(previred.validar(emp, p, company))
    if problemas:
        raise HTTPException(status_code=400, detail={"errores": problemas, "total": len(problemas)})

    lineas = [previred.construir_linea(emp, p, company) for emp, p in dependientes]
    contenido = "\r\n".join(lineas) + "\r\n"
    return Response(
        content=contenido,
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="Previred_' + period + '.txt"'},
    )


# --- LOGO DE LA EMPRESA ---
LOGO_LADO_MAXIMO = 600
LOGO_PESO_MAXIMO = 2 * 1024 * 1024  # 2 MB


@app.post("/api/company/logo")
async def subir_logo(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Guarda el logo de la empresa normalizado a 600x600 px como máximo, en PNG."""
    contenido = await file.read()
    if not contenido:
        raise HTTPException(status_code=400, detail="El archivo está vacío.")
    if len(contenido) > LOGO_PESO_MAXIMO:
        raise HTTPException(status_code=400, detail="La imagen supera los 2 MB.")

    try:
        imagen = Image.open(io.BytesIO(contenido))
        imagen.verify()
        # verify() deja el objeto inutilizable: hay que reabrirlo
        imagen = Image.open(io.BytesIO(contenido))
    except Exception:
        raise HTTPException(status_code=400, detail="El archivo no es una imagen válida (JPG o PNG).")

    if imagen.format not in ("JPEG", "PNG"):
        raise HTTPException(status_code=400, detail="Formato no permitido: sube un JPG o un PNG.")

    imagen = imagen.convert("RGBA")
    ancho, alto = imagen.size
    if ancho < 32 or alto < 32:
        raise HTTPException(status_code=400, detail="La imagen es demasiado pequeña (mínimo 32x32).")

    imagen.thumbnail((LOGO_LADO_MAXIMO, LOGO_LADO_MAXIMO), Image.LANCZOS)

    nombre = f"logo_{uuid.uuid4().hex}.png"
    ruta_relativa = f"static/uploads/{nombre}"
    imagen.save(ruta_relativa, "PNG", optimize=True)

    company = _get_or_create_company(db)
    anterior = company.logo_path
    company.logo_path = f"/static/uploads/{nombre}"
    db.commit()
    db.refresh(company)

    if anterior:
        try:
            os.remove(anterior.lstrip("/"))
        except OSError:
            pass

    return {"logo_path": company.logo_path, "ancho": imagen.size[0], "alto": imagen.size[1]}


@app.delete("/api/company/logo")
def borrar_logo(db: Session = Depends(get_db)):
    company = _get_or_create_company(db)
    if company.logo_path:
        try:
            os.remove(company.logo_path.lstrip("/"))
        except OSError:
            pass
        company.logo_path = ""
        db.commit()
    return {"status": "success"}
