# D:\Documents\Desktop\App_Trat_residuos\models.py

# Importa db y login_manager desde el nuevo archivo extensions.py
from extensions import db, login_manager
from flask_login import UserMixin
from datetime import datetime, date, time 
from werkzeug.security import generate_password_hash, check_password_hash
import json 
import pytz 

# Constante para la zona horaria UTC
UTC = pytz.utc 

# =========================================================================
# NUEVO MODELO: Plantas (AÑADIDO Y CORREGIDO)
# =========================================================================
class Plant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    location = db.Column(db.String(200), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    # Usar UTC.localize para almacenar en UTC timezone-aware
    created_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()))
    updated_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()), onupdate=lambda: UTC.localize(datetime.utcnow()))

    # Relación con DailyProductionData
    production_data_entries = db.relationship('DailyProductionData', back_populates='plant_rel', lazy=True)

    def __repr__(self):
        return f"Plant('{self.name}', Active: {self.is_active})"


class Company(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    social_reason = db.Column(db.String(100), unique=True, nullable=False)
    address = db.Column(db.String(200), nullable=False)
    city = db.Column(db.String(100), nullable=False)
    province = db.Column(db.String(100), nullable=False)
    country = db.Column(db.String(100), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()))
    updated_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()), onupdate=lambda: UTC.localize(datetime.utcnow()))

    users = db.relationship('User', back_populates='company', lazy=True)

    def __repr__(self):
        return f"Company('{self.social_reason}', '{self.is_active}')"

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('company.id'), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    first_name = db.Column(db.String(60), nullable=False)
    last_name = db.Column(db.String(60), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='viewer')
    must_change_password = db.Column(db.Boolean, default=True, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()))
    updated_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()), onupdate=lambda: UTC.localize(datetime.utcnow()))

    company = db.relationship('Company', back_populates='users')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"User('{self.first_name} {self.last_name}', '{self.email}', '{self.role}')"

class GasPriceHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    value_usd_per_m3 = db.Column(db.Float, nullable=False)
    # effective_date ya estaba bien como DateTime
    effective_date = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()), nullable=False) 
    created_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

    user = db.relationship('User', backref='gas_prices', lazy=True)

    def __repr__(self):
        return f"GasPriceHistory('{self.value_usd_per_m3} USD/m3', '{self.effective_date}')"
    
    

# ----------------------------------------------------
# CLASES DE MODELO EXISTENTES
# ----------------------------------------------------

class Material(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    material_number = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()))
    updated_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()), onupdate=lambda: UTC.localize(datetime.utcnow()))

    def __repr__(self):
        return f"Material('{self.material_number}', '{self.description}')"

class Substance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    substance_name = db.Column(db.String(100), unique=True, nullable=False)
    unit_of_measure = db.Column(db.String(10), nullable=False) # 'Litros' o 'Kilos'
    created_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()))
    updated_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()), onupdate=lambda: UTC.localize(datetime.utcnow()))

    def __repr__(self):
        return f"Substance('{self.substance_name}', '{self.unit_of_measure}')"

# MODIFICADO: RemanentConfig para permitir múltiples entradas con fechas de efectividad
class RemanentConfig(db.Model):
    id = db.Column(db.Integer, primary_key=True) 
    effective_date = db.Column(db.Date, nullable=False, default=date.today) # <-- AÑADIDO: Fecha de efectividad
    default_remanent_weight_kg = db.Column(db.Float, nullable=False, default=2500.0)
    
    # Estos campos son para el registro de la creación/actualización del *registro de historial*,
    # no de la efectividad del valor.
    created_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()))
    updated_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()), onupdate=lambda: UTC.localize(datetime.utcnow()))
    updated_by_user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

    updated_by = db.relationship('User', backref='remanent_config_history', lazy=True) # Nombre del backref ajustado

    def __repr__(self):
        return f"RemanentConfig('{self.default_remanent_weight_kg} kg', Effective from: '{self.effective_date}')"

class SertecPriceHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    value_usd_per_kg = db.Column(db.Float, nullable=False)
    # effective_date ya estaba bien como DateTime
    effective_date = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()), nullable=False) 
    created_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

    user = db.relationship('User', backref='sertec_prices', lazy=True)

    def __repr__(self):
        return f"SertecPriceHistory('{self.value_usd_per_kg} USD/kg', '{self.effective_date}')"

class DailyProductionData(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('company.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    date = db.Column(db.Date, nullable=False)
    week_number = db.Column(db.Integer, nullable=False) # Calculado
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    shift = db.Column(db.String(20), nullable=False) # 'Mañana', 'Tarde', 'Noche'

    material_id = db.Column(db.Integer, db.ForeignKey('material.id'), nullable=False)
    substance_id = db.Column(db.Integer, db.ForeignKey('substance.id'), nullable=True)
    dosis_substance_value = db.Column(db.Float, nullable=True) 

    process_type = db.Column(db.String(50), nullable=False) # 'Evaporado', 'Limpieza', 'Alistamiento'
    working_hours = db.Column(db.Float, nullable=False) # Calculado

    net_weight_ibc_kg = db.Column(db.Float, nullable=True)
    initial_meter_state_m3 = db.Column(db.Float, nullable=True)
    initial_image_url = db.Column(db.String(255), nullable=True) 
    final_meter_state_m3 = db.Column(db.Float, nullable=True)
    final_image_url = db.Column(db.String(255), nullable=True) 
    meter_difference_m3 = db.Column(db.Float, nullable=True) 

    plant_id = db.Column(db.Integer, db.ForeignKey('plant.id'), nullable=False) 
    observations = db.Column(db.Text, nullable=True)

    apply_remanent = db.Column(db.Boolean, default=False, nullable=False)
    total_weight_kg = db.Column(db.Float, nullable=False) 

    created_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()))
    updated_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()), onupdate=lambda: UTC.localize(datetime.utcnow()))

    delay_pump_start = db.Column(db.DateTime, nullable=True)
    delay_pump_end = db.Column(db.DateTime, nullable=True)
    delay_electric_start = db.Column(db.DateTime, nullable=True)
    delay_electric_end = db.Column(db.DateTime, nullable=True)
    delay_gas_start = db.Column(db.DateTime, nullable=True)
    delay_gas_end = db.Column(db.DateTime, nullable=True)
    delay_rebalse_start = db.Column(db.DateTime, nullable=True)
    delay_rebalse_end = db.Column(db.DateTime, nullable=True)
    delay_otras_start = db.Column(db.DateTime, nullable=True)
    delay_otras_end = db.Column(db.DateTime, nullable=True)

    operational_time_hours = db.Column(db.Float, nullable=True)

    # Relaciones
    company_rel = db.relationship('Company', backref='production_data', lazy=True)
    user_rel = db.relationship('User', backref='production_data', lazy=True)
    material_rel = db.relationship('Material', backref='production_data', lazy=True)
    substance_rel = db.relationship('Substance', backref='production_data', lazy=True)
    plant_rel = db.relationship('Plant', back_populates='production_data_entries') 

    def __repr__(self):
        return f"DailyProductionData('{self.date}', '{self.process_type}', '{self.net_weight_ibc_kg} kg')"


# ----------------------------------------------------
# NUEVO MODELO PARA EL REGISTRO DE AUDITORÍA
# ----------------------------------------------------
class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True) 
    timestamp = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()), nullable=False)
    action_type = db.Column(db.String(10), nullable=False) 
    model_name = db.Column(db.String(50), nullable=False) 
    record_id = db.Column(db.Integer, nullable=True) 
    old_values = db.Column(db.Text, nullable=True) 
    new_values = db.Column(db.Text, nullable=True) 

    user = db.relationship('User', backref='audit_logs', lazy=True)

    def __repr__(self):
        return f"AuditLog(User:{self.user_id}, {self.action_type} {self.model_name}:{self.record_id} at {self.timestamp})"

    def get_old_values(self):
        return json.loads(self.old_values) if self.old_values else None

    def set_old_values(self, data):
        self.old_values = json.dumps(data, default=str) 

    def get_new_values(self):
        return json.loads(self.new_values) if self.new_values else None

    def set_new_values(self, data):
        self.new_values = json.dumps(data, default=str)
        
        
# ----------------------------------------------------
# NUEVO MODELO PARA EL REGISTRO DE KILOS DE RESIDUO SÓLIDO (EXISTENTE)
# ----------------------------------------------------
class SolidWasteData(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, default=date.today) 
    solid_waste_kg = db.Column(db.Float, nullable=False) 
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False) 
    company_id = db.Column(db.Integer, db.ForeignKey('company.id'), nullable=False) 
    created_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()))
    updated_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()), onupdate=lambda: UTC.localize(datetime.utcnow()))

    user = db.relationship('User', backref='solid_waste_entries', lazy=True)
    company = db.relationship('Company', backref='solid_waste_entries', lazy=True)

    def __repr__(self):
        return f"SolidWasteData(Date: {self.date}, Kilos: {self.solid_waste_kg} kg, User: {self.user_id})"


# ----------------------------------------------------
# NUEVOS MODELOS PARA CONTROLES DE CALIDAD
# ----------------------------------------------------

class QualityControl(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, default=date.today)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    company_id = db.Column(db.Integer, db.ForeignKey('company.id'), nullable=False)
    file_path = db.Column(db.String(255), nullable=True) 
    observations = db.Column(db.Text, nullable=True) 
    created_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()))
    updated_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()), onupdate=lambda: UTC.localize(datetime.utcnow()))

    user = db.relationship('User', backref='quality_controls', lazy=True)
    company = db.relationship('Company', backref='quality_controls', lazy=True)
    parameters = db.relationship('QualityControlParameter', backref='quality_control', lazy=True, cascade="all, delete-orphan") 

    def __repr__(self):
        return f"QualityControl(Date: {self.date}, User: {self.user_id}, File: {self.file_path or 'N/A'})"

class QualityControlParameter(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    quality_control_id = db.Column(db.Integer, db.ForeignKey('quality_control.id'), nullable=False)
    description = db.Column(db.String(200), nullable=False)
    value = db.Column(db.String(200), nullable=False) 
    created_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()))
    updated_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()), onupdate=lambda: UTC.localize(datetime.utcnow()))

    def __repr__(self):
        return f"QualityControlParameter(Description: {self.description}, Value: {self.value})"

# Necesario para Flask-Login para cargar usuarios
@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))



# Condiciones atmosfericas

class AtmosphericCondition(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, default=date.today)
    shift = db.Column(db.String(20), nullable=False) # 'Mañana', 'Tarde', 'Noche'
    
    temperature = db.Column(db.Float, nullable=False) # °C
    wind_direction = db.Column(db.String(10), nullable=False) # N, S, E, O, NE, etc.
    wind_speed = db.Column(db.Float, nullable=False) # Km/h
    humidity = db.Column(db.Float, nullable=False) # %
    pressure = db.Column(db.Float, nullable=False) # hPa
    precipitation = db.Column(db.Float, default=0.0) # mm
    weather_alerts = db.Column(db.Text, nullable=True)
    
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    company_id = db.Column(db.Integer, db.ForeignKey('company.id'), nullable=False)
    
    created_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()))
    updated_at = db.Column(db.DateTime, default=lambda: UTC.localize(datetime.utcnow()), onupdate=lambda: UTC.localize(datetime.utcnow()))

    user = db.relationship('User', backref='weather_entries', lazy=True)
    company = db.relationship('Company', backref='weather_entries', lazy=True)

    def __repr__(self):
        return f"AtmosphericCondition({self.date}, {self.shift}, Temp: {self.temperature}°C)"