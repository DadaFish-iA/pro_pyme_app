from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from database import Base
import datetime


class Transaction(Base):
    __tablename__ = "transactions"
    id = Column(Integer, primary_key=True, index=True)
    date = Column(DateTime, default=datetime.datetime.now)
    type = Column(String)  # INGRESO | EGRESO
    amount = Column(Float, default=0.0)
    description = Column(String)
    category = Column(String, nullable=True)
    document_type = Column(String, default="Factura")
    tax_amount = Column(Float, default=0.0)
    receipt_image = Column(String, nullable=True)


class Employee(Base):
    __tablename__ = "employees"
    id = Column(Integer, primary_key=True, index=True)
    rut = Column(String, unique=True, index=True)
    first_name = Column(String)
    last_name = Column(String)                    # apellido paterno
    mother_last_name = Column(String, default="") # apellido materno (Previred, campo 4)
    position = Column(String)
    # Datos exigidos por el archivo de Previred
    sex = Column(String, default="")                  # M | F
    nationality = Column(String, default="0")         # 0 chileno | 1 extranjero
    pension_regime = Column(String, default="AFP")    # AFP | INP | SIP
    family_allowance_tranche = Column(String, default="D")  # A | B | C | D
    # Previsión
    afp_code = Column(String)
    health_system = Column(String)                    # Fonasa | Isapre
    health_institution = Column(String, default="07") # código Tabla N°16
    health_plan_value = Column(Float, default=0.0)
    health_plan_currency = Column(String, default="1")     # 1 pesos | 2 UF
    health_contract_number = Column(String, default="")    # FUN
    contract_type = Column(String)
    # obligatorio | exento (sueldo empresarial) | voluntario
    cesantia_mode = Column(String, default="obligatorio")
    base_salary = Column(Float)

    payrolls = relationship("Payroll", back_populates="employee", cascade="all, delete-orphan")


class Payroll(Base):
    __tablename__ = "payrolls"
    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"))
    date = Column(DateTime, default=datetime.datetime.now)
    period = Column(String)
    days_worked = Column(Integer, default=30)
    gross_salary = Column(Float)                # bruto total (base + bonos + extras)
    base_salary = Column(Float, default=0.0)    # sueldo base del mes
    bonuses = Column(Float, default=0.0)        # bonos imponibles
    overtime = Column(Float, default=0.0)       # horas extras
    taxable_income = Column(Float, default=0.0) # renta imponible con tope aplicado
    uf_value = Column(Float, default=0.0)       # UF con la que se calcularon los topes
    afp_amount = Column(Float)                  # cotización AFP del trabajador (10% + comisión)
    afp_rate = Column(Float, default=0.0)       # tasa aplicada, para el comprobante
    sis_amount = Column(Float, default=0.0)               # SIS, cargo del empleador
    health_amount = Column(Float)
    unemployment_amount = Column(Float)                    # cesantía del trabajador
    cesantia_employer_amount = Column(Float, default=0.0)  # cesantía del empleador
    cesantia_mode = Column(String, default="obligatorio")  # cómo se trató la cesantía
    mutual_amount = Column(Float, default=0.0)             # accidentes del trabajo
    employer_cost = Column(Float, default=0.0)             # costo total para la empresa
    retention_amount = Column(Float, default=0.0)          # retención de honorarios
    net_salary = Column(Float)

    employee = relationship("Employee", back_populates="payrolls")


class Company(Base):
    """Datos del emisor: encabezado de la liquidación y datos que exige Previred."""
    __tablename__ = "company"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, default="")
    rut = Column(String, default="")
    address = Column(String, default="")
    city = Column(String, default="")
    activity = Column(String, default="")      # giro comercial
    representative = Column(String, default="")
    mutual_code = Column(String, default="00")  # Tabla N°19
    mutual_rate = Column(Float, default=0.0)    # tasa de accidentes del trabajo
    ccaf_code = Column(String, default="00")    # Tabla N°18
    uf_value = Column(Float, default=39000.0)   # respaldo si el SII no responde
    logo_path = Column(String, default="")      # logo subido por la empresa


class UfValue(Base):
    """Valor diario de la UF, cacheado desde el SII."""
    __tablename__ = "uf_cache"
    id = Column(Integer, primary_key=True, index=True)
    fecha = Column(String, unique=True, index=True)  # YYYY-MM-DD
    valor = Column(Float)
    fuente = Column(String, default="SII")
    actualizado = Column(DateTime, default=datetime.datetime.now)
