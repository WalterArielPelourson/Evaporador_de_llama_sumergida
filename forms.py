# D:\Documents\Desktop\App_Trat_residuos\forms.py

from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, BooleanField, SelectField, FloatField, HiddenField, TextAreaField, DateField, TimeField, FileField, IntegerField 
from wtforms.validators import DataRequired, Email, EqualTo, Length, ValidationError, NumberRange, Optional
from wtforms import FormField, FieldList 
# MODIFICACIÓN: Se agregan los nuevos modelos al import, incluyendo Plant
from models import User, Company, Material, Substance, RemanentConfig, SertecPriceHistory, DailyProductionData, AuditLog, SolidWasteData, QualityControl, QualityControlParameter, Plant 
from extensions import db
from datetime import datetime, time, timedelta, date
from werkzeug.datastructures import FileStorage 
import re 
import os 

# =========================================================================
# NUEVO FORMULARIO: Para generar el backup de la base de datos
# =========================================================================
class DatabaseBackupForm(FlaskForm):
    submit = SubmitField('Generar Backup de Base de Datos')

# =========================================================================
# NUEVO FORMULARIO: Para la gestión de Plantas
# =========================================================================
class PlantForm(FlaskForm):
    name = StringField('Nombre de la Planta', validators=[DataRequired(), Length(min=2, max=100)])
    location = StringField('Ubicación / Descripción', validators=[Optional(), Length(max=200)])
    is_active = BooleanField('Activa', default=True)
    submit = SubmitField('Guardar Planta')

    # Para usar en la edición, para que la validación no falle si el nombre no cambia
    original_name = None 

    def validate_name(self, name):
        if name.data != self.original_name: # Solo valida si el nombre ha cambiado
            plant = db.session.query(Plant).filter_by(name=name.data).first()
            if plant:
                raise ValidationError('Ya existe una planta con este nombre. Por favor, elige otro.')


class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Contraseña', validators=[DataRequired()])
    submit = SubmitField('Ingresar')


class ChangePasswordForm(FlaskForm):
    old_password = PasswordField('Contraseña Actual', validators=[DataRequired()])
    new_password = PasswordField('Nueva Contraseña', validators=[DataRequired(), Length(min=6)])
    confirm_new_password = PasswordField('Confirmar Nueva Contraseña',
                                         validators=[DataRequired(), EqualTo('new_password', message='Las contraseñas no coinciden.')])
    submit = SubmitField('Cambiar Contraseña')


class CompanyForm(FlaskForm):
    social_reason = StringField('Razón Social', validators=[DataRequired(), Length(min=2, max=100)])
    address = StringField('Dirección', validators=[DataRequired(), Length(min=5, max=200)])
    city = StringField('Localidad', validators=[DataRequired(), Length(min=2, max=100)])
    province = StringField('Provincia', validators=[DataRequired(), Length(min=2, max=100)])
    country = StringField('País', validators=[DataRequired(), Length(min=2, max=100)])
    is_active = BooleanField('Activa')
    submit = SubmitField('Guardar Empresa')

    def validate_social_reason(self, social_reason):
        company = db.session.query(Company).filter_by(social_reason=social_reason.data).first()
        if company:
            if hasattr(self, 'company_id') and self.company_id.data == company.id:
                return
            raise ValidationError('Esa razón social ya está registrada.')


class UserForm(FlaskForm):
    first_name = StringField('Nombre', validators=[DataRequired(), Length(min=2, max=60)])
    last_name = StringField('Apellido', validators=[DataRequired(), Length(min=2, max=60)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Contraseña (vacío para no cambiar)', validators=[Length(min=6, message='La contraseña debe tener al menos 6 caracteres.')])
    role = SelectField('Rol', choices=[('admin', 'Administrador'), ('viewer', 'Visualizador')], validators=[DataRequired()])
    company_id = SelectField('Empresa', coerce=int, validators=[DataRequired()])
    is_active = BooleanField('Activo')
    must_change_password = BooleanField('Debe cambiar contraseña en el primer ingreso')
    submit = SubmitField('Guardar Usuario')

    user_id = HiddenField() 

    def __init__(self, *args, **kwargs):
        super(UserForm, self).__init__(*args, **kwargs)
        # La carga de opciones se hace en la vista (routes/users.py)

    def validate_email(self, email):
        user = db.session.query(User).filter_by(email=email.data).first()
        if user and user.id != self.user_id.data: 
            raise ValidationError('Ese email ya está registrado. Por favor elige otro.')


class GasPriceForm(FlaskForm):
    value_usd_per_m3 = FloatField('Valor del metro cúbico de gas (USD)', validators=[DataRequired()])
    submit = SubmitField('Guardar Valor')
    
    
# ----------------------------------------------------
# NUEVOS FORMULARIOS DE CONFIGURACIÓN (ABM)
# ----------------------------------------------------

class MaterialForm(FlaskForm):
    material_number = StringField('Número de Material', validators=[DataRequired(), Length(max=50)])
    description = StringField('Descripción del Material', validators=[DataRequired(), Length(max=200)])
    submit = SubmitField('Guardar Material')

    def __init__(self, original_material_number=None, *args, **kwargs):
        super(MaterialForm, self).__init__(*args, **kwargs)
        self.original_material_number = original_material_number

    def validate_material_number(self, material_number):
        if material_number.data != self.original_material_number:
            material = db.session.query(Material).filter_by(material_number=material_number.data).first()
            if material:
                raise ValidationError('Este número de material ya está registrado.')

class SubstanceForm(FlaskForm):
    substance_name = StringField('Nombre de la Sustancia', validators=[DataRequired(), Length(max=100)])
    unit_of_measure = SelectField('Unidad de Medida', choices=[('Litros', 'Litros'), ('Kilos', 'Kilos')], validators=[DataRequired()])
    submit = SubmitField('Guardar Sustancia')

    def __init__(self, original_substance_name=None, *args, **kwargs):
        super(SubstanceForm, self).__init__(*args, **kwargs)
        self.original_substance_name = original_substance_name

    def validate_substance_name(self, substance_name):
        if substance_name.data != self.original_substance_name:
            substance = db.session.query(Substance).filter_by(substance_name=substance_name.data).first()
            if substance:
                raise ValidationError('Esta sustancia ya está registrada.')

class RemanentConfigForm(FlaskForm):
    default_remanent_weight_kg = FloatField('Peso Remanente por Defecto (Kilos)', validators=[DataRequired(), NumberRange(min=0)])
    submit = SubmitField('Actualizar Remanente')

class SertecPriceForm(FlaskForm):
    value_usd_per_kg = FloatField('Valor USD/Kilo SERTEC', validators=[DataRequired(), NumberRange(min=0)])
    submit = SubmitField('Guardar Valor SERTEC')


# ----------------------------------------------------
# FORMULARIO DE CARGA DE DATOS PRINCIPAL (MODIFICADO para Plant)
# ----------------------------------------------------

def generate_time_choices():
    choices = [('', 'Seleccione Hora')] 
    base_datetime = datetime.min 
    start_time_dt = base_datetime.replace(hour=0, minute=0)
    end_time_dt = base_datetime.replace(hour=23, minute=45)

    current_dt = start_time_dt
    while current_dt <= end_time_dt:
        time_str = current_dt.strftime("%H:%M")
        choices.append((time_str, time_str))
        current_dt += timedelta(minutes=15)
    return choices


class DailyProductionDataForm(FlaskForm):
    date = DateField('Fecha', format='%Y-%m-%d', validators=[DataRequired()])
    start_time = SelectField('Hora de Inicio', choices=generate_time_choices()[1:], validators=[DataRequired()]) 
    end_time = SelectField('Hora de Fin', choices=generate_time_choices()[1:], validators=[DataRequired()]) 
    shift = SelectField('Turno', choices=[('Mañana', 'Mañana'), ('Tarde', 'Tarde'), ('Noche', 'Noche')], validators=[DataRequired()])

    material_id = SelectField('Número de Material', coerce=int, validators=[DataRequired()])
    substance_id = SelectField('Sustancia Usada', coerce=int, validators=[Optional()])
    dosis_substance_value = FloatField('Dosis de Sustancia', validators=[Optional(), NumberRange(min=0)])

    process_type = SelectField('Tipo de Proceso', choices=[
        ('Evaporado', 'Evaporado'),
        ('Limpieza', 'Limpieza'),
        ('Alistamiento', 'Alistamiento')
    ], validators=[DataRequired()])

    net_weight_ibc_kg = FloatField('Peso Neto IBC (Kilos)', validators=[Optional(), NumberRange(min=0)])
    initial_meter_state_m3 = FloatField('Estado Medidor Inicial (m³)', validators=[Optional(), NumberRange(min=0)])
    initial_image = FileField('Imagen Toma Inicial')
    final_meter_state_m3 = FloatField('Estado Medidor Final (m³)', validators=[Optional(), NumberRange(min=0)])
    final_image = FileField('Imagen Toma Final')

    # MODIFICACIÓN CLAVE: Ahora es un SelectField que carga dinámicamente las plantas
    plant_id = SelectField('Planta', coerce=int, validators=[DataRequired()])
    observations = TextAreaField('Observaciones', validators=[Length(max=500)], render_kw={"rows": 3})

    apply_remanent = BooleanField('Aplicar Remanente (+2500kg)')

    delay_type_selector = SelectField('Tipo de Falla', 
                                      choices=[('', 'Ninguna'), 
                                               ('pump', 'Falla Bombas'), 
                                               ('electric', 'Falla Eléctrica'), 
                                               ('gas', 'Falla de Gas'),
                                               ('rebalse', 'Falla por Rebalse'),
                                               ('otras', 'Otras Fallas')], 
                                      validators=[Optional()])

    delay_pump_start = SelectField('Inicio Falla Bombas', choices=generate_time_choices(), validators=[Optional()])
    delay_pump_end = SelectField('Fin Falla Bombas', choices=generate_time_choices(), validators=[Optional()])
    
    delay_electric_start = SelectField('Inicio Falla Eléctrica', choices=generate_time_choices(), validators=[Optional()])
    delay_electric_end = SelectField('Fin Falla Eléctrica', choices=generate_time_choices(), validators=[Optional()])
    
    delay_gas_start = SelectField('Inicio Falla de Gas', choices=generate_time_choices(), validators=[Optional()])
    delay_gas_end = SelectField('Fin Falla de Gas', choices=generate_time_choices(), validators=[Optional()])

    delay_rebalse_start = SelectField('Inicio Falla por Rebalse', choices=generate_time_choices(), validators=[Optional()])
    delay_rebalse_end = SelectField('Fin Falla por Rebalse', choices=generate_time_choices(), validators=[Optional()])

    delay_otras_start = SelectField('Inicio Falla Otras', choices=generate_time_choices(), validators=[Optional()])
    delay_otras_end = SelectField('Fin Falla Otras', choices=generate_time_choices(), validators=[Optional()])

    
    submit = SubmitField('Guardar Datos de Producción')

    def __init__(self, *args, **kwargs):
        super(DailyProductionDataForm, self).__init__(*args, **kwargs)
        
        materials = db.session.query(Material).order_by(Material.material_number).all()
        material_choices = [(m.id, f"{m.material_number} - {m.description}") for m in materials]
        
        if not material_choices:
            self.material_id.choices = [(0, 'No hay materiales registrados')] 
        else:
            self.material_id.choices = [(0, 'Seleccione un material')] + material_choices 


        substances = db.session.query(Substance).order_by(Substance.substance_name).all()
        substance_choices = [(s.id, f"{s.substance_name} ({s.unit_of_measure})") for s in substances]
        
        if not substance_choices:
            self.substance_id.choices = [(0, 'No hay sustancias registradas')]
        else:
            self.substance_id.choices = [(0, 'Ninguna')] + substance_choices

        # Carga dinámica para el SelectField de Plantas
        plants = db.session.query(Plant).filter_by(is_active=True).order_by(Plant.name).all()
        plant_choices = [(p.id, p.name) for p in plants]
        
        if not plant_choices:
            self.plant_id.choices = [(0, 'No hay plantas registradas')]
        else:
            self.plant_id.choices = [(0, 'Seleccione una planta')] + plant_choices


    def validate_end_time(self, end_time):
        start_t_str = self.start_time.data
        end_t_str = end_time.data

        if start_t_str and end_t_str and start_t_str != '' and end_t_str != '':
            start_t = datetime.strptime(start_t_str, "%H:%M").time()
            end_t = datetime.strptime(end_t_str, "%H:%M").time()

            if end_t <= start_t:
                raise ValidationError('La hora de fin debe ser posterior a la hora de inicio.')
        
    def validate_delay_pump_end(self, field):
        start_str = self.delay_pump_start.data
        end_str = field.data
        if start_str and end_str and start_str != '' and end_str != '': 
            start_time_obj = datetime.strptime(start_str, "%H:%M").time()
            end_time_obj = datetime.strptime(end_str, "%H:%M").time()
            if end_time_obj <= start_time_obj:
                raise ValidationError('La hora de fin de la falla de bombas debe ser posterior a la de inicio.')

    def validate_delay_electric_end(self, field):
        start_str = self.delay_electric_start.data
        end_str = field.data
        if start_str and end_str and start_str != '' and end_str != '': 
            start_time_obj = datetime.strptime(start_str, "%H:%M").time()
            end_time_obj = datetime.strptime(end_str, "%H:%M").time()
            if end_time_obj <= start_time_obj:
                raise ValidationError('La hora de fin de la falla eléctrica debe ser posterior a la de inicio.')

    def validate_delay_gas_end(self, field):
        start_str = self.delay_gas_start.data
        end_str = field.data
        if start_str and end_str and start_str != '' and end_str != '': 
            start_time_obj = datetime.strptime(start_str, "%H:%M").time()
            end_time_obj = datetime.strptime(end_str, "%H:%M").time()
            if end_time_obj <= start_time_obj:
                raise ValidationError('La hora de fin de la falla de gas debe ser posterior a la de inicio.')

    def validate_delay_rebalse_end(self, field):
        start_str = self.delay_rebalse_start.data
        end_str = field.data
        if start_str and end_str and start_str != '' and end_str != '': 
            start_time_obj = datetime.strptime(start_str, "%H:%M").time()
            end_time_obj = datetime.strptime(end_str, "%H:%M").time()
            if end_time_obj <= start_time_obj:
                raise ValidationError('La hora de fin de la falla de rebalse debe ser posterior a la de inicio.')

    def validate_delay_otras_end(self, field):
        start_str = self.delay_otras_start.data
        end_str = field.data
        if start_str and end_str and start_str != '' and end_str != '': 
            start_time_obj = datetime.strptime(start_str, "%H:%M").time()
            end_time_obj = datetime.strptime(end_str, "%H:%M").time()
            if end_time_obj <= start_time_obj:
                raise ValidationError('La hora de fin de la falla otras debe ser posterior a la de inicio.')

    

class AuditFilterForm(FlaskForm):
    start_date = DateField('Fecha Inicio', format='%Y-%m-%d', validators=[Optional()])
    end_date = DateField('Fecha Fin', format='%Y-%m-%d', validators=[Optional()])
    action_type = SelectField('Tipo de Acción', choices=[('', 'Todos'), ('CREATE', 'Creación'), ('UPDATE', 'Actualización'), ('DELETE', 'Eliminación')], validators=[Optional()])
    
    model_name = SelectField('Modelo Afectado', choices=[('', 'Todos')], validators=[Optional()]) 
    
    user_id = SelectField('Usuario', coerce=int, choices=[(0, 'Todos')], validators=[Optional()])
    submit = SubmitField('Filtrar')

    def __init__(self, *args, **kwargs):
        model_choices = kwargs.pop('model_choices', None)
        super(AuditFilterForm, self).__init__(*args, **kwargs)
        
        users = db.session.query(User).order_by(User.first_name).all()
        self.user_id.choices = [(0, 'Todos')] + [(u.id, f"{u.first_name} {u.last_name} ({u.email})") for u in users]

        if model_choices is not None:
            self.model_name.choices = [('', 'Todos')] + [(m, m) for m in sorted(model_choices)]


# ----------------------------------------------------
# FORMULARIO: Kilos Tratados por Hora Reporte
# ----------------------------------------------------
class KilosPerHourReportForm(FlaskForm):
    start_date = DateField('Fecha Inicio', format='%Y-%m-%d', validators=[Optional()])
    end_date = DateField('Fecha Fin', format='%Y-%m-%d', validators=[Optional()])
    week_number = IntegerField('Número de Semana (ISO)', validators=[Optional(), NumberRange(min=1, max=53)], render_kw={"placeholder": "Ej: 1-53"})
    year = IntegerField('Año', validators=[Optional(), NumberRange(min=2000, max=datetime.now().year + 1)], render_kw={"placeholder": "Ej: 2023"})
    user_id = SelectField('Usuario', coerce=int, choices=[(0, 'Todos')], validators=[Optional()])
    group_by = SelectField('Agrupar por', choices=[('day', 'Día'), ('week', 'Semana'), ('month', 'Mes'), ('year', 'Año')], default='day', validators=[DataRequired()])
    submit = SubmitField('Generar Reporte')

    def __init__(self, *args, **kwargs):
        super(KilosPerHourReportForm, self).__init__(*args, **kwargs)
        users = db.session.query(User).order_by(User.first_name).all()
        self.user_id.choices = [(0, 'Todos')] + [(u.id, f"{u.first_name} {u.last_name} ({u.email})") for u in users]

    def validate(self, extra_validators=None):
        initial_validation = super(KilosPerHourReportForm, self).validate(extra_validators)
        if not initial_validation:
            return False

        if self.start_date.data and self.end_date.data and self.start_date.data > self.end_date.data:
            self.start_date.errors.append('La fecha de inicio no puede ser posterior a la fecha de fin.')
            return False
        
        if self.week_number.data and not self.year.data:
            self.year.errors.append('Debe especificar un año si filtra por número de semana.')
            return False
        
        if (self.week_number.data or self.year.data) and (self.start_date.data or self.end_date.data):
            self.week_number.errors.append('No se puede filtrar por rango de fechas y por semana/año a la vez. Elija uno de los métodos de filtrado.')
            self.year.errors.append('No se puede filtrar por rango de fechas y por semana/año a la vez. Elija uno de los métodos de filtrado.')
            return False

        return True


# ----------------------------------------------------
# FORMULARIO: Porcentaje de Evaporado y Remanente
# ----------------------------------------------------
class EvaporatedRemanentReportForm(FlaskForm):
    start_date = DateField('Fecha Inicio', format='%Y-%m-%d', validators=[Optional()])
    end_date = DateField('Fecha Fin', format='%Y-%m-%d', validators=[Optional()])
    week_number = IntegerField('Número de Semana (ISO)', validators=[Optional(), NumberRange(min=1, max=53)], render_kw={"placeholder": "Ej: 1-53"})
    year = IntegerField('Año', validators=[Optional(), NumberRange(min=2000, max=datetime.now().year + 1)], render_kw={"placeholder": "Ej: 2023"})
    user_id = SelectField('Usuario', coerce=int, choices=[(0, 'Todos')], validators=[Optional()])
    submit = SubmitField('Generar Reporte')

    def __init__(self, *args, **kwargs):
        super(EvaporatedRemanentReportForm, self).__init__(*args, **kwargs)
        users = db.session.query(User).order_by(User.first_name).all()
        self.user_id.choices = [(0, 'Todos')] + [(u.id, f"{u.first_name} {u.last_name} ({u.email})") for u in users]

    def validate(self, extra_validators=None):
        initial_validation = super(EvaporatedRemanentReportForm, self).validate(extra_validators)
        if not initial_validation:
            return False

        if self.start_date.data and self.end_date.data and self.start_date.data > self.end_date.data:
            self.start_date.errors.append('La fecha de inicio no puede ser posterior a la fecha de fin.')
            return False
        
        if self.week_number.data and not self.year.data:
            self.year.errors.append('Debe especificar un año si filtra por número de semana.')
            return False
        
        if (self.week_number.data or self.year.data) and (self.start_date.data or self.end_date.data):
            self.week_number.errors.append('No se puede filtrar por rango de fechas y por semana/año a la vez. Elija uno de los métodos de filtrado.')
            self.year.errors.append('No se puede filtrar por rango de fechas y por semana/año a la vez. Elija uno de los métodos de filtrado.')
            return False

        return True


# ----------------------------------------------------
# FORMULARIO: Resumen de Tratamiento (MODIFICADO para Plant)
# ----------------------------------------------------
class TreatmentSummaryReportForm(FlaskForm):
    start_date = DateField('Fecha Inicio', format='%Y-%m-%d', validators=[Optional()])
    end_date = DateField('Fecha Fin', format='%Y-%m-%d', validators=[Optional()])
    week_number = IntegerField('Número de Semana (ISO)', validators=[Optional(), NumberRange(min=1, max=53)], render_kw={"placeholder": "Ej: 1-53"})
    year = IntegerField('Año', validators=[Optional(), NumberRange(min=2000, max=datetime.now().year + 1)], render_kw={"placeholder": "Ej: 2023"})
    
    # MODIFICACIÓN CLAVE: Ahora es un SelectField que carga dinámicamente las plantas
    plant_id = SelectField('Planta', coerce=int, choices=[(0, 'Todas')], validators=[Optional()])
    submit = SubmitField('Generar Reporte')

    def __init__(self, *args, **kwargs):
        super(TreatmentSummaryReportForm, self).__init__(*args, **kwargs)
        plants = db.session.query(Plant).filter_by(is_active=True).order_by(Plant.name).all()
        plant_choices = [(p.id, p.name) for p in plants]
        self.plant_id.choices = [(0, 'Todas')] + plant_choices

    def validate(self, extra_validators=None):
        initial_validation = super(TreatmentSummaryReportForm, self).validate(extra_validators)
        if not initial_validation:
            return False

        if self.start_date.data and self.end_date.data and self.start_date.data > self.end_date.data:
            self.start_date.errors.append('La fecha de inicio no puede ser posterior a la fecha de fin.')
            return False
        
        if self.week_number.data and not self.year.data:
            self.year.errors.append('Debe especificar un año si filtra por número de semana.')
            return False
        
        if (self.week_number.data or self.year.data) and (self.start_date.data or self.end_date.data):
            self.week_number.errors.append('No se puede filtrar por rango de fechas y por semana/año a la vez. Elija uno de los métodos de filtrado.')
            self.year.errors.append('No se puede filtrar por rango de fechas y por semana/año a la vez. Elija uno de los métodos de filtrado.')
            return False

        return True


# ----------------------------------------------------
# FORMULARIO: Tendencia Histórica del Precio del Gas (MODIFICADO)
# ----------------------------------------------------
class GasPriceTrendReportForm(FlaskForm):
    start_date = DateField('Fecha Inicio', format='%Y-%m-%d', validators=[Optional()])
    end_date = DateField('Fecha Fin', format='%Y-%m-%d', validators=[Optional()])
    group_by = SelectField('Agrupar por', choices=[('month', 'Mes'), ('year', 'Año')], default='month', validators=[DataRequired()])
    show_consumption = BooleanField('Mostrar Consumo de Gas (m³)') 
    submit = SubmitField('Actualizar Gráfico')

    def validate(self, extra_validators=None):
        initial_validation = super(GasPriceTrendReportForm, self).validate(extra_validators)
        if not initial_validation:
            return False

        if self.start_date.data and self.end_date.data and self.start_date.data > self.end_date.data:
            self.start_date.errors.append('La fecha de inicio no puede ser posterior a la fecha de fin.')
            return False
        return True
    
# ----------------------------------------------------
# NUEVO FORMULARIO PARA KILOS DE RESIDUO SÓLIDO (EXISTENTE)
# ----------------------------------------------------
class SolidWasteDataForm(FlaskForm):
    date = DateField('Fecha', format='%Y-%m-%d', validators=[DataRequired()])
    solid_waste_kg = FloatField('Kilos de Residuo', validators=[DataRequired(), NumberRange(min=0, message='Los kilos deben ser un valor positivo.')])
    submit = SubmitField('Guardar Kilos de Residuo')

# ----------------------------------------------------
# NUEVOS FORMULARIOS PARA CONTROLES DE CALIDAD
# ----------------------------------------------------

class QualityControlParameterForm(FlaskForm):
    class Meta:
        csrf = False 

    id = HiddenField('ID Parámetro') 
    description = StringField('Descripción del Parámetro', validators=[DataRequired(), Length(max=200)])
    value = StringField('Valor', validators=[DataRequired(), Length(max=200)])
    delete = HiddenField('Eliminar Parámetro', default='False')


class QualityControlForm(FlaskForm):
    date = DateField('Fecha del Control', format='%Y-%m-%d', validators=[DataRequired()])
    analysis_file = FileField('Archivo de Análisis (PDF, JPG, Excel, etc.)', validators=[Optional()])
    observations = TextAreaField('Observaciones Adicionales', validators=[Optional(), Length(max=500)], render_kw={"rows": 3})

    parameters = FieldList(FormField(QualityControlParameterForm), min_entries=0, max_entries=20) 

    submit = SubmitField('Guardar Control de Calidad')

    def validate_analysis_file(self, field):
        from flask import current_app 
        if field.data and isinstance(field.data, FileStorage): 
            filename = field.data.filename
            if not self.allowed_file(filename, current_app.config['ALLOWED_EXTENSIONS']):
                raise ValidationError(f'Tipo de archivo no permitido. Extensiones permitidas: {", ".join(current_app.config["ALLOWED_EXTENSIONS"])}')
            
    def allowed_file(self, filename, allowed_extensions):
        if not filename:
            return False
        return '.' in filename and \
               filename.rsplit('.', 1)[1].lower() in allowed_extensions
               
               
class SolidWasteSertecReportForm(FlaskForm):
    # Deshabilitar CSRF para este formulario GET de filtros
    class Meta:
        csrf = False

    start_date = DateField('Fecha de Inicio', format='%Y-%m-%d', default=date(date.today().year, 1, 1), validators=[Optional()])
    end_date = DateField('Fecha de Fin', format='%Y-%m-%d', default=date.today(), validators=[Optional()])
    group_by = SelectField('Agrupar por', choices=[('day', 'Día'), ('week', 'Semana'), ('month', 'Mes'), ('year', 'Año')], default='month', validators=[DataRequired()])
    submit = SubmitField('Generar Reporte')
    
    
    
    
# condiciones atmosfericas

class AtmosphericConditionForm(FlaskForm):
    date = DateField('Fecha', format='%Y-%m-%d', default=date.today, validators=[DataRequired()])
    shift = SelectField('Turno', choices=[('Mañana', 'Mañana'), ('Tarde', 'Tarde'), ('Noche', 'Noche')], validators=[DataRequired()])
    
    temperature = FloatField('Temperatura (°C)', validators=[DataRequired()])
    wind_direction = SelectField('Dirección del Viento', choices=[
        ('N', 'Norte'), ('S', 'Sur'), ('E', 'Este'), ('O', 'Oeste'),
        ('NE', 'Nordeste'), ('NO', 'Noroeste'), ('SE', 'Sudeste'), ('SO', 'Sudoeste')
    ], validators=[DataRequired()])
    
    wind_speed = FloatField('Velocidad del Viento (Km/h)', validators=[DataRequired(), NumberRange(min=0)])
    humidity = FloatField('Humedad (%)', validators=[DataRequired(), NumberRange(min=0, max=100)])
    pressure = FloatField('Presión Atmosférica (hPa)', validators=[DataRequired(), NumberRange(min=800, max=1200)])
    precipitation = FloatField('Precipitaciones (mm)', default=0.0, validators=[Optional(), NumberRange(min=0)])
    weather_alerts = TextAreaField('Alertas Meteorológicas', validators=[Optional(), Length(max=500)], render_kw={"rows": 2})
    
    submit = SubmitField('Guardar Registro Atmosférico')
    
    
    
# filtros atmosfericos

class AtmosphericOperabilityReportForm(FlaskForm):
    start_date = DateField('Fecha Inicio', format='%Y-%m-%d', validators=[Optional()])
    end_date = DateField('Fecha Fin', format='%Y-%m-%d', validators=[Optional()])
    
    # Umbrales de configuración
    max_temp = FloatField('Temp. Máxima Permitida (°C)', default=45.0)
    min_temp = FloatField('Temp. Mínima Permitida (°C)', default=-5.0)
    max_wind = FloatField('Velocidad Viento Máx. (Km/h)', default=50.0)
    max_humidity = FloatField('Humedad Máx. (%)', default=95.0)
    max_precip = FloatField('Precipitación Máx. (mm)', default=5.0)
    
    submit = SubmitField('Generar Reporte de Operatividad')