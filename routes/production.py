# D:\Documents\Desktop\App_Trat_residuos\routes\production.py

from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from extensions import db
from models import DailyProductionData, Material, Substance, RemanentConfig, User, Plant 
from forms import DailyProductionDataForm
from .companies import admin_required, superuser_required # Se mantiene por si se usa en otros Blueprints
from datetime import date, time, datetime, timedelta
import calendar
import os
from werkzeug.utils import secure_filename
from sqlalchemy.orm import joinedload
from sqlalchemy import select as sa_select # Importar select de SQLAlchemy y renombrarlo

# Importamos el decorador role_required
from utils.decorators import role_required

production_bp = Blueprint('production', __name__)

# --- Funciones auxiliares para subir imágenes (sin cambios) ---
UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_image(file):
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        if not os.path.exists(UPLOAD_FOLDER):
            os.makedirs(UPLOAD_FOLDER)
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        base, ext = os.path.splitext(filename)
        counter = 1
        while os.path.exists(filepath):
            filename = f"{base}_{counter}{ext}"
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            counter += 1

        file.save(filepath)
        return url_for('static', filename=f'uploads/{filename}')
    return None
# --- FIN Funciones auxiliares ---

# Helper para convertir un string "HH:MM" y un objeto date a un objeto datetime
def get_datetime_from_date_and_time_str(date_obj, time_str):
    if time_str and time_str != '': 
        try:
            return datetime.combine(date_obj, datetime.strptime(time_str, "%H:%M").time())
        except ValueError: # <-- MODIFICADO: Capturar ValueError
            return None # <-- MODIFICADO: Retornar None si el formato es incorrecto
    return None

# ----------------------------------------------------
# VISTA: LISTADO DIARIO DE CARGAS (MODIFICADO para Plant)
# ----------------------------------------------------
@production_bp.route('/daily_data_list', methods=['GET'])
@login_required
@role_required(['admin', 'superuser', 'viewer']) # <-- MODIFICADO: Permite a 'viewer' ver el listado
def list_daily_data():
    page = request.args.get('page', 1, type=int)
    per_page = 20

    start_date_str = request.args.get('start_date')
    end_date_str = request.args.get('end_date')
    plant_id_filter = request.args.get('plant_id', type=int)

    query = db.session.query(DailyProductionData).options(
        joinedload(DailyProductionData.material_rel),
        joinedload(DailyProductionData.substance_rel),
        joinedload(DailyProductionData.user_rel),
        joinedload(DailyProductionData.plant_rel)
    )
    
    if current_user.role != 'superuser':
        query = query.filter(DailyProductionData.company_id == current_user.company_id)

    if start_date_str:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        query = query.filter(DailyProductionData.date >= start_date)
    if end_date_str:
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        query = query.filter(DailyProductionData.date <= end_date)
    
    if plant_id_filter and plant_id_filter != 0:
        query = query.filter(DailyProductionData.plant_id == plant_id_filter)

    query = query.order_by(DailyProductionData.date.desc(), DailyProductionData.start_time.desc())
    
    daily_data_entries = query.paginate(page=page, per_page=per_page, error_out=False)

    plants_for_filter = db.session.query(Plant).filter_by(is_active=True).order_by(Plant.name).all()

    return render_template('production/list_daily_data.html',
                           title='Listado Diario de Cargas',
                           daily_data_entries=daily_data_entries,
                           start_date=start_date_str,
                           end_date=end_date_str,
                           plants_for_filter=plants_for_filter,
                           selected_plant_id=plant_id_filter)

# ----------------------------------------------------
# VISTA: CREAR NUEVA CARGA (MODIFICADO para Fechado Efectivo de Remanente y Roles)
# ----------------------------------------------------
@production_bp.route('/data_entry/new', methods=['GET', 'POST'])
@login_required
@role_required(['admin', 'superuser']) # <-- MODIFICADO: Solo 'admin' y 'superuser' pueden agregar
def new_daily_data():
    form = DailyProductionDataForm()

    # --- Lógica para obtener el valor de remanente efectivo ---
    default_remanent_value = 2500.0 # Valor por defecto de fallback
    
    date_for_remanent_check = form.date.data if form.date.data else date.today()

    effective_remanent_obj = db.session.execute(
        sa_select(RemanentConfig.default_remanent_weight_kg)
        .filter(RemanentConfig.effective_date <= date_for_remanent_check)
        .order_by(RemanentConfig.effective_date.desc(), RemanentConfig.id.desc()) 
        .limit(1)
    ).scalar_one_or_none() 

    if effective_remanent_obj is not None:
        default_remanent_value = float(effective_remanent_obj)
    # --- FIN Lógica para obtener el valor de remanente efectivo ---

    if form.validate_on_submit():
        selected_date = form.date.data
        week_number = selected_date.isocalendar()[1] 

        start_t_str = form.start_time.data
        end_t_str = form.end_time.data
        
        # --- MODIFICADO: Asegurar que los objetos datetime sean válidos ---
        start_dt_full = get_datetime_from_date_and_time_str(selected_date, start_t_str)
        end_dt_full = get_datetime_from_date_and_time_str(selected_date, end_t_str)

        working_hours = 0.0 # Valor por defecto

        if start_dt_full and end_dt_full: # Solo calcular si ambos tiempos son válidos
            if end_dt_full < start_dt_full:
                end_dt_full += timedelta(days=1)
            time_difference = end_dt_full - start_dt_full
            working_hours = time_difference.total_seconds() / 3600.0
        # --- FIN MODIFICADO ---

        # --- Recalcular Demoras y Tiempo Operativo ---
        total_delay_seconds = 0.0

        def calculate_delay_duration(start_time_form_data, end_time_form_data):
            # Usamos el helper get_datetime_from_date_and_time_str que ahora maneja errores
            start_dt_delay = get_datetime_from_date_and_time_str(selected_date, start_time_form_data)
            end_dt_delay = get_datetime_from_date_and_time_str(selected_date, end_time_form_data)
            
            if start_dt_delay and end_dt_delay:
                if end_dt_delay < start_dt_delay:
                    return (end_dt_delay - start_dt_delay + timedelta(days=1)).total_seconds()
                return (end_dt_delay - start_dt_delay).total_seconds()
            return 0.0

        total_delay_seconds += calculate_delay_duration(form.delay_pump_start.data, form.delay_pump_end.data)
        total_delay_seconds += calculate_delay_duration(form.delay_electric_start.data, form.delay_electric_end.data)
        total_delay_seconds += calculate_delay_duration(form.delay_gas_start.data, form.delay_gas_end.data)
        total_delay_seconds += calculate_delay_duration(form.delay_rebalse_start.data, form.delay_rebalse_end.data)
        total_delay_seconds += calculate_delay_duration(form.delay_otras_start.data, form.delay_otras_end.data)
        
        total_delay_hours = total_delay_seconds / 3600.0
        
        # --- MODIFICADO: Bloque de seguridad para operational_time_hours ---
        _operational_time_hours = working_hours - total_delay_hours
        if _operational_time_hours < 0:
            _operational_time_hours = 0.0
        
        try:
            operational_time_hours_to_save = float(_operational_time_hours)
        except (ValueError, TypeError):
            operational_time_hours_to_save = None 
        # --- FIN Bloque de seguridad ---

        meter_difference_m3 = None
        if form.initial_meter_state_m3.data is not None and form.final_meter_state_m3.data is not None:
            meter_difference_m3 = form.final_meter_state_m3.data - form.initial_meter_state_m3.data

        net_weight_ibc_kg_val = form.net_weight_ibc_kg.data if form.net_weight_ibc_kg.data is not None else 0.0
        
        total_weight_kg = net_weight_ibc_kg_val
        if form.apply_remanent.data:
            total_weight_kg += default_remanent_value 

        initial_image_url = None
        final_image_url = None
        
        if 'initial_image' in request.files:
            initial_image_file = request.files['initial_image']
            if initial_image_file.filename != '':
                initial_image_url = save_image(initial_image_file)

        if 'final_image' in request.files:
            final_image_file = request.files['final_image']
            if final_image_file.filename != '':
                final_image_url = save_image(final_image_file)

        new_data = DailyProductionData(
            company_id=current_user.company_id,
            user_id=current_user.id,
            date=selected_date,
            week_number=week_number,
            start_time=start_dt_full.time() if start_dt_full else None, # <--- MODIFICADO: Guarda solo el time si es válido
            end_time=end_dt_full.time() if end_dt_full else None,       # <--- MODIFICADO: Guarda solo el time si es válido
            shift=form.shift.data,
            material_id=form.material_id.data,
            substance_id=form.substance_id.data if form.substance_id.data != 0 else None,
            dosis_substance_value=form.dosis_substance_value.data if form.dosis_substance_value.data is not None else None,
            process_type=form.process_type.data,
            working_hours=working_hours,
            net_weight_ibc_kg=form.net_weight_ibc_kg.data if form.net_weight_ibc_kg.data is not None else None,
            initial_meter_state_m3=form.initial_meter_state_m3.data if form.initial_meter_state_m3.data is not None else None,
            initial_image_url=initial_image_url,
            final_meter_state_m3=form.final_meter_state_m3.data if form.final_meter_state_m3.data is not None else None,
            meter_difference_m3=meter_difference_m3,
            plant_id=form.plant_id.data,
            observations=form.observations.data,
            apply_remanent=form.apply_remanent.data,
            total_weight_kg=total_weight_kg,
            delay_pump_start=get_datetime_from_date_and_time_str(selected_date, form.delay_pump_start.data),
            delay_pump_end=get_datetime_from_date_and_time_str(selected_date, form.delay_pump_end.data),
            delay_electric_start=get_datetime_from_date_and_time_str(selected_date, form.delay_electric_start.data),
            delay_electric_end=get_datetime_from_date_and_time_str(selected_date, form.delay_electric_end.data),
            delay_gas_start=get_datetime_from_date_and_time_str(selected_date, form.delay_gas_start.data),
            delay_gas_end=get_datetime_from_date_and_time_str(selected_date, form.delay_gas_end.data),
            delay_rebalse_start=get_datetime_from_date_and_time_str(selected_date, form.delay_rebalse_start.data),
            delay_rebalse_end=get_datetime_from_date_and_time_str(selected_date, form.delay_rebalse_end.data),
            delay_otras_start=get_datetime_from_date_and_time_str(selected_date, form.delay_otras_start.data),
            delay_otras_end=get_datetime_from_date_and_time_str(selected_date, form.delay_otras_end.data),         
            operational_time_hours=operational_time_hours_to_save
        )
        db.session.add(new_data)
        db.session.commit()
        flash('Datos de producción guardados exitosamente!', 'success')
        return redirect(url_for('production.list_daily_data'))

    return render_template('production/data_entry.html', 
                           title='Carga de Datos de Producción Diaria', 
                           form=form, 
                           default_remanent_value=default_remanent_value, 
                           is_edit=False)

# ----------------------------------------------------
# VISTA: EDITAR CARGA EXISTENTE (MODIFICADO para Fechado Efectivo de Remanente y Roles)
# ----------------------------------------------------
@production_bp.route('/daily_data/edit/<int:entry_id>', methods=['GET', 'POST'])
@login_required
@role_required(['admin', 'superuser']) # <-- MODIFICADO: Solo 'admin' y 'superuser' pueden editar
def edit_daily_data(entry_id):
    entry = db.get_or_404(DailyProductionData, entry_id)

    if current_user.role == 'admin' and entry.company_id != current_user.company_id:
        flash('No tienes permiso para editar este registro de otra compañía.', 'danger')
        return redirect(url_for('production.list_daily_data'))
    
    form = DailyProductionDataForm(obj=entry)

    default_remanent_value = 2500.0 
    date_for_remanent_check = entry.date 
    
    if request.method == 'POST' and form.date.data:
        date_for_remanent_check = form.date.data
    
    effective_remanent_obj = db.session.execute(
        sa_select(RemanentConfig.default_remanent_weight_kg)
        .filter(RemanentConfig.effective_date <= date_for_remanent_check)
        .order_by(RemanentConfig.effective_date.desc(), RemanentConfig.id.desc()) 
        .limit(1)
    ).scalar_one_or_none()

    if effective_remanent_obj is not None:
        default_remanent_value = float(effective_remanent_obj)

    if request.method == 'GET':
        if entry.delay_pump_start or entry.delay_pump_end:
            form.delay_type_selector.data = 'pump'
        elif entry.delay_electric_start or entry.delay_electric_end:
            form.delay_type_selector.data = 'electric'
        elif entry.delay_gas_start or entry.delay_gas_end:
            form.delay_type_selector.data = 'gas'
        elif entry.delay_rebalse_start or entry.delay_rebalse_end:
            form.delay_type_selector.data = 'rebalse'
        elif entry.delay_otras_start or entry.delay_otras_end:
            form.delay_type_selector.data = 'otras'        
        else:
            form.delay_type_selector.data = '' 

        # --- MODIFICADO: Usar el helper para los tiempos, maneja None ---
        form.delay_pump_start.data = entry.delay_pump_start.strftime('%H:%M') if entry.delay_pump_start else ''
        form.delay_pump_end.data = entry.delay_pump_end.strftime('%H:%M') if entry.delay_pump_end else ''
        form.delay_electric_start.data = entry.delay_electric_start.strftime('%H:%M') if entry.delay_electric_start else ''
        form.delay_electric_end.data = entry.delay_electric_end.strftime('%H:%M') if entry.delay_electric_end else ''
        form.delay_gas_start.data = entry.delay_gas_start.strftime('%H:%M') if entry.delay_gas_start else ''
        form.delay_gas_end.data = entry.delay_gas_end.strftime('%H:%M') if entry.delay_gas_end else ''
        form.delay_rebalse_start.data = entry.delay_rebalse_start.strftime('%H:%M') if entry.delay_rebalse_start else ''
        form.delay_rebalse_end.data = entry.delay_rebalse_end.strftime('%H:%M') if entry.delay_rebalse_end else ''
        form.delay_otras_start.data = entry.delay_otras_start.strftime('%H:%M') if entry.delay_otras_start else ''
        form.delay_otras_end.data = entry.delay_otras_end.strftime('%H:%M') if entry.delay_otras_end else ''
        
        
        # --- FIN MODIFICADO ---

        form.plant_id.data = entry.plant_id

    if form.validate_on_submit():
        initial_image_url_before_update = entry.initial_image_url
        final_image_url_before_update = entry.final_image_url

        entry.date = form.date.data
        selected_date = entry.date
        entry.week_number = selected_date.isocalendar()[1] 
        
        # --- MODIFICADO: Asegurar que los objetos datetime sean válidos para guardar ---
        start_dt_full = get_datetime_from_date_and_time_str(selected_date, form.start_time.data)
        end_dt_full = get_datetime_from_date_and_time_str(selected_date, form.end_time.data)
        
        entry.start_time = start_dt_full.time() if start_dt_full else None
        entry.end_time = end_dt_full.time() if end_dt_full else None
        # --- FIN MODIFICADO ---

        entry.shift = form.shift.data
        entry.material_id = form.material_id.data
        entry.substance_id = form.substance_id.data if form.substance_id.data != 0 else None
        entry.dosis_substance_value=form.dosis_substance_value.data if form.dosis_substance_value.data is not None else None
        entry.process_type = form.process_type.data
        entry.plant_id = form.plant_id.data
        entry.observations = form.observations.data
        entry.apply_remanent = form.apply_remanent.data

        entry.net_weight_ibc_kg = form.net_weight_ibc_kg.data if form.net_weight_ibc_kg is not None else None
        entry.initial_meter_state_m3 = form.initial_meter_state_m3.data if form.initial_meter_state_m3 is not None else None
        entry.final_meter_state_m3 = form.final_meter_state_m3.data if form.final_meter_state_m3 is not None else None

        # --- Lógica para manejar y guardar los campos de demora ---
        selected_delay_type = form.delay_type_selector.data

        if selected_delay_type != 'pump':
            entry.delay_pump_start = None
            entry.delay_pump_end = None
        else: 
            entry.delay_pump_start = get_datetime_from_date_and_time_str(selected_date, form.delay_pump_start.data)
            entry.delay_pump_end = get_datetime_from_date_and_time_str(selected_date, form.delay_pump_end.data)

        if selected_delay_type != 'electric':
            entry.delay_electric_start = None
            entry.delay_electric_end = None
        else: 
            entry.delay_electric_start = get_datetime_from_date_and_time_str(selected_date, form.delay_electric_start.data)
            entry.delay_electric_end = get_datetime_from_date_and_time_str(selected_date, form.delay_electric_end.data)

        if selected_delay_type != 'gas':
            entry.delay_gas_start = None
            entry.delay_gas_end = None
        else: 
            entry.delay_gas_start = get_datetime_from_date_and_time_str(selected_date, form.delay_gas_start.data)
            entry.delay_gas_end = get_datetime_from_date_and_time_str(selected_date, form.delay_gas_end.data)
        
        if selected_delay_type != 'rebalse':
            entry.delay_rebalse_start = None
            entry.delay_rebalse_end = None
        else: 
            entry.delay_rebalse_start = get_datetime_from_date_and_time_str(selected_date, form.delay_rebalse_start.data)
            entry.delay_rebalse_end = get_datetime_from_date_and_time_str(selected_date, form.delay_rebalse_end.data)
        
        if selected_delay_type != 'otras':
            entry.delay_otras_start = None
            entry.delay_otras_end = None
        else: 
            entry.delay_otras_start = get_datetime_from_date_and_time_str(selected_date, form.delay_otras_start.data)
            entry.delay_otras_end = get_datetime_from_date_and_time_str(selected_date, form.delay_otras_end.data)
        
                
        # --- FIN Lógica para manejar y guardar los campos de demora ---

        # Recalcular working_hours
        # Solo calcular si start_dt_full y end_dt_full son válidos
        if start_dt_full and end_dt_full:
            _end_dt_full = end_dt_full
            if _end_dt_full < start_dt_full:
                _end_dt_full += timedelta(days=1)
            time_difference = _end_dt_full - start_dt_full
            entry.working_hours = time_difference.total_seconds() / 3600.0
        else:
            entry.working_hours = 0.0 # O None, dependiendo de cómo quieras manejarlo si los tiempos son inválidos

        # Recalcular Demoras y Tiempo Operativo
        total_delay_seconds = 0.0

        def calculate_delay_duration_dt(start_dt_val, end_dt_val): 
            if start_dt_val and end_dt_val:
                if end_dt_val < start_dt_val:
                    return (end_dt_val - start_dt_val + timedelta(days=1)).total_seconds()
                return (end_dt_val - start_dt_val).total_seconds()
            return 0.0
        
        total_delay_seconds += calculate_delay_duration_dt(entry.delay_pump_start, entry.delay_pump_end)
        total_delay_seconds += calculate_delay_duration_dt(entry.delay_electric_start, entry.delay_electric_end)
        total_delay_seconds += calculate_delay_duration_dt(entry.delay_gas_start, entry.delay_gas_end)
        total_delay_seconds += calculate_delay_duration_dt(entry.delay_rebalse_start, entry.delay_rebalse_end)
        total_delay_seconds += calculate_delay_duration_dt(entry.delay_otras_start, entry.delay_otras_end)
        
        total_delay_hours = total_delay_seconds / 3600.0
        
        # --- MODIFICADO: Bloque de seguridad para operational_time_hours ---
        if entry.working_hours is not None: # Solo calcular si working_hours es un número válido
            _operational_time_hours = entry.working_hours - total_delay_hours
            if _operational_time_hours < 0:
                _operational_time_hours = 0.0
            
            try:
                entry.operational_time_hours = float(_operational_time_hours)
            except (ValueError, TypeError):
                entry.operational_time_hours = None 
        else:
            entry.operational_time_hours = None # Si working_hours no es válido, operational_time_hours tampoco
        # --- FIN Bloque de seguridad ---

        meter_difference_m3 = None
        if entry.initial_meter_state_m3 is not None and entry.final_meter_state_m3 is not None:
            entry.meter_difference_m3 = entry.final_meter_state_m3 - entry.initial_meter_state_m3
        else:
            entry.meter_difference_m3 = None

        # Manejo de imágenes 
        if 'initial_image' in request.files:
            initial_image_file = request.files['initial_image']
            if initial_image_file.filename != '':
                entry.initial_image_url = save_image(initial_image_file)

        if 'final_image' in request.files:
            final_image_file = request.files['final_image']
            if final_image_file.filename != '':
                entry.final_image_url = save_image(final_image_file)

        net_weight_ibc_kg_val = entry.net_weight_ibc_kg if entry.net_weight_ibc_kg is not None else 0.0
        entry.total_weight_kg = net_weight_ibc_kg_val
        if entry.apply_remanent:
            entry.total_weight_kg += default_remanent_value # Usar el valor efectivo obtenido

        db.session.commit()
        flash('Entrada de producción actualizada exitosamente!', 'success')
        return redirect(url_for('production.list_daily_data'))

    return render_template('production/data_entry.html', 
                           title='Editar Carga de Producción Diaria', 
                           form=form, 
                           default_remanent_value=default_remanent_value, 
                           is_edit=True,
                           entry=entry)

# ----------------------------------------------------
# VISTA: ELIMINAR CARGA EXISTENTE (MODIFICADO para Roles)
# ----------------------------------------------------
@production_bp.route('/daily_data/delete/<int:entry_id>', methods=['POST'])
@login_required
@role_required(['admin', 'superuser']) 
def delete_daily_data(entry_id):
    entry = db.get_or_404(DailyProductionData, entry_id) 

    if current_user.role == 'admin' and entry.company_id != current_user.company_id:
        flash('No tienes permiso para eliminar esta entrada de otra compañía.', 'danger')
        return redirect(url_for('production.list_daily_data'))
    
    try:
        db.session.delete(entry)
        db.session.commit()
        flash('Entrada de producción eliminada exitosamente.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al eliminar la entrada: {str(e)}', 'danger')
    
    return redirect(url_for('production.list_daily_data'))

# Endpoint para obtener la descripción del material por AJAX (usado en JS) (sin cambios)
@production_bp.route('/get_material_description/<int:material_id>')
@login_required
@role_required(['admin', 'superuser', 'viewer']) 
def get_material_description(material_id):
    material = db.session.query(Material).get(material_id)
    if material:
        return jsonify({'description': material.description})
    return jsonify({'description': 'Material no encontrado'}), 404

# Endpoint para obtener la unidad de medida de la sustancia por AJAX (usado en JS) (sin cambios)
@production_bp.route('/get_substance_unit/<int:substance_id>')
@login_required
@role_required(['admin', 'superuser', 'viewer']) 
def get_substance_unit(substance_id):
    if substance_id == 0:
        return jsonify({'unit': 'N/A'})
    substance = db.session.query(Substance).get(substance_id)
    if substance:
        return jsonify({'unit': substance.unit_of_measure})
    return jsonify({'unit': 'N/A'}), 404

