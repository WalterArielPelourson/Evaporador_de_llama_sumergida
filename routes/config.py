# D:\Documents\Desktop\App_Trat_residuos\routes\config.py

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from extensions import db
from models import GasPriceHistory, Material, Substance, RemanentConfig, SertecPriceHistory, User 
from forms import GasPriceForm, MaterialForm, SubstanceForm, RemanentConfigForm, SertecPriceForm
from .companies import admin_required
from datetime import datetime, date 
from sqlalchemy.orm import joinedload 
from sqlalchemy import select as sa_select 

config_bp = Blueprint('config', __name__) 


@config_bp.route('/gas_price', methods=['GET', 'POST'])
@login_required
@admin_required
def gas_price_configuration():
    form = GasPriceForm()
    if form.validate_on_submit():
        new_price_entry = GasPriceHistory(
            value_usd_per_m3=form.value_usd_per_m3.data,
            effective_date=datetime.utcnow(), 
            user_id=current_user.id
        )
        db.session.add(new_price_entry)
        db.session.commit()
        flash(f'Nuevo valor del metro cúbico de gas ({new_price_entry.value_usd_per_m3} USD/m³) registrado exitosamente, efectivo desde ahora.', 'success')
        return redirect(url_for('config.gas_price_configuration'))
    
    # Obtener el precio actual (el más reciente por fecha efectiva y ID)
    current_gas_price_query = sa_select(GasPriceHistory).options(joinedload(GasPriceHistory.user))
    if current_user.role != 'superuser':
        # Filtrar por la compañía del usuario si no es superuser
        current_gas_price_query = current_gas_price_query.join(User).filter(User.company_id == current_user.company_id)
    
    current_gas_price_obj = db.session.execute(
        current_gas_price_query
        .order_by(GasPriceHistory.effective_date.desc(), GasPriceHistory.id.desc()) # Ordenar también por ID
        .limit(1)
    ).scalar_one_or_none() 

    current_gas_price = None
    if current_gas_price_obj:
        current_gas_price = {
            'value_usd_per_m3': current_gas_price_obj.value_usd_per_m3,
            'effective_date': current_gas_price_obj.effective_date.isoformat(),
            'user_first_name': current_gas_price_obj.user.first_name if current_gas_price_obj.user else 'N/A',
            'user_last_name': current_gas_price_obj.user.last_name if current_gas_price_obj.user else 'N/A'
        }
    
    # Obtener todo el historial de precios de gas
    all_gas_price_history_query = sa_select(GasPriceHistory).options(joinedload(GasPriceHistory.user))
    if current_user.role != 'superuser':
        all_gas_price_history_query = all_gas_price_history_query.join(User).filter(User.company_id == current_user.company_id)
    
    all_gas_price_history_objs = db.session.execute(all_gas_price_history_query.order_by(GasPriceHistory.effective_date.desc(), GasPriceHistory.id.desc())).scalars().all()

    history_for_table = []
    for entry_obj in all_gas_price_history_objs:
        history_for_table.append({
            'value_usd_per_m3': entry_obj.value_usd_per_m3,
            'effective_date': entry_obj.effective_date.isoformat(),
            'user_first_name': entry_obj.user.first_name if entry_obj.user else 'N/A',
            'user_last_name': entry_obj.user.last_name if entry_obj.user else 'N/A'
        })

    # Datos para el gráfico de tendencia (mostrar por fecha de efectividad, ascendente)
    gas_price_history_for_chart_query = sa_select(GasPriceHistory)
    if current_user.role != 'superuser':
        gas_price_history_for_chart_query = gas_price_history_for_chart_query.join(User).filter(User.company_id == current_user.company_id)
    
    gas_price_history_for_chart_objs = db.session.execute(gas_price_history_for_chart_query.order_by(GasPriceHistory.effective_date.asc(), GasPriceHistory.id.asc())).scalars().all()

    chart_data = []
    for entry_obj in gas_price_history_for_chart_objs:
        chart_data.append({
            'effective_date': entry_obj.effective_date.isoformat(),
            'value_usd_per_m3': entry_obj.value_usd_per_m3
        })

    return render_template('config/gas_price.html', 
                           title='Configuración: Precio del Gas', 
                           form=form,
                           current_gas_price=current_gas_price,
                           history=history_for_table,
                           chart_data=chart_data)
    
# ----------------------------------------------------
# Gestión de Materiales (ABM)
# ----------------------------------------------------
@config_bp.route('/materials')
@login_required
@admin_required
def list_materials():
    materials_list = db.session.execute(sa_select(Material)).scalars().all() 
    return render_template('config/materials/list.html', title='Gestión de Materiales', materials=materials_list)

@config_bp.route('/materials/new', methods=['GET', 'POST'])
@login_required
@admin_required
def new_material():
    form = MaterialForm()
    if form.validate_on_submit():
        material = Material(material_number=form.material_number.data, description=form.description.data)
        db.session.add(material)
        db.session.commit()
        flash(f'Material "{material.description}" agregado exitosamente!', 'success')
        return redirect(url_for('config.list_materials')) 
    return render_template('config/materials/form.html', title='Nuevo Material', form=form, is_edit=False)

@config_bp.route('/materials/edit/<int:material_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_material(material_id):
    material = db.get_or_404(Material, material_id) 
    form = MaterialForm(obj=material, original_material_number=material.material_number)
    if form.validate_on_submit():
        material.material_number = form.material_number.data
        material.description = form.description.data
        db.session.commit()
        flash(f'Material "{material.description}" actualizado exitosamente!', 'success')
        return redirect(url_for('config.list_materials'))
    return render_template('config/materials/form.html', title='Editar Material', form=form, is_edit=True)

@config_bp.route('/materials/delete/<int:material_id>')
@login_required
@admin_required
def delete_material(material_id):
    material = db.get_or_404(Material, material_id) 
    db.session.delete(material)
    db.session.commit()
    flash(f'Material "{material.description}" eliminado exitosamente.', 'success')
    return redirect(url_for('config.list_materials'))

# ----------------------------------------------------
# Gestión de Sustancias (ABM)
# ----------------------------------------------------
@config_bp.route('/substances')
@login_required
@admin_required
def list_substances():
    substances_list = db.session.execute(sa_select(Substance)).scalars().all() 
    return render_template('config/substances/list.html', title='Gestión de Sustancias', substances=substances_list)

@config_bp.route('/substances/new', methods=['GET', 'POST'])
@login_required
@admin_required
def new_substance():
    form = SubstanceForm()
    if form.validate_on_submit():
        substance = Substance(substance_name=form.substance_name.data, unit_of_measure=form.unit_of_measure.data)
        db.session.add(substance)
        db.session.commit()
        flash(f'Sustancia "{substance.substance_name}" agregada exitosamente!', 'success')
        return redirect(url_for('config.list_substances'))
    return render_template('config/substances/form.html', title='Nueva Sustancia', form=form, is_edit=False)

@config_bp.route('/substances/edit/<int:substance_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_substance(substance_id):
    substance = db.get_or_404(Substance, substance_id) 
    form = SubstanceForm(obj=substance, original_substance_name=substance.substance_name)
    if form.validate_on_submit():
        substance.substance_name = form.substance_name.data
        substance.unit_of_measure = form.unit_of_measure.data
        db.session.commit()
        flash(f'Sustancia "{substance.substance_name}" actualizada exitosamente!', 'success')
        return redirect(url_for('config.list_substances'))
    return render_template('config/substances/form.html', title='Editar Sustancia', form=form, is_edit=True)

@config_bp.route('/substances/delete/<int:substance_id>')
@login_required
@admin_required
def delete_substance(substance_id):
    substance = db.get_or_404(Substance, substance_id) 
    db.session.delete(substance)
    db.session.commit()
    flash(f'Sustancia "{substance.substance_name}" eliminada exitosamente.', 'success')
    return redirect(url_for('config.list_substances'))

# ----------------------------------------------------
# Configuración de Remanente (MODIFICADO para Fechado Efectivo)
# ----------------------------------------------------
@config_bp.route('/remanent_config', methods=['GET', 'POST'])
@login_required
@admin_required
def remanent_config_view():
    form = RemanentConfigForm()

    if form.validate_on_submit():
        new_remanent_entry = RemanentConfig(
            default_remanent_weight_kg=form.default_remanent_weight_kg.data,
            effective_date=date.today(), 
            updated_by_user_id=current_user.id
        )
        db.session.add(new_remanent_entry)
        db.session.commit()
        flash(f'Nuevo valor de remanente ({new_remanent_entry.default_remanent_weight_kg} kg) registrado exitosamente, efectivo desde hoy.', 'success')
        return redirect(url_for('config.remanent_config_view'))
    
    # Para la visualización: Obtener el valor de remanente ACTUALMENTE efectivo
    current_remanent_obj = db.session.execute(
        sa_select(RemanentConfig).options(joinedload(RemanentConfig.updated_by))
        .filter(RemanentConfig.effective_date <= date.today())
        .order_by(RemanentConfig.effective_date.desc(), RemanentConfig.id.desc()) # AÑADIDO: Ordenar también por ID
        .limit(1)
    ).scalar_one_or_none() 

    current_remanent = None
    if current_remanent_obj:
        current_remanent = {
            'default_remanent_weight_kg': current_remanent_obj.default_remanent_weight_kg,
            'effective_date': current_remanent_obj.effective_date.isoformat(),
            'updated_by_first_name': current_remanent_obj.updated_by.first_name if current_remanent_obj.updated_by else 'N/A',
            'updated_by_last_name': current_remanent_obj.updated_by.last_name if current_remanent_obj.updated_by else 'N/A'
        }
        # Pre-rellenar el formulario con el valor actual si es GET
        # Si el formulario no fue enviado (GET request), entonces llenamos los datos
        if request.method == 'GET':
            form.default_remanent_weight_kg.data = current_remanent_obj.default_remanent_weight_kg
    else:
        # Si no hay ninguna configuración de remanente, sugerir el valor por defecto
        # Solo si no hay datos en la base de datos para esta configuración
        if request.method == 'GET':
            form.default_remanent_weight_kg.data = 2500.0


    # Obtener el historial completo de configuraciones de remanente
    all_remanent_history_query = sa_select(RemanentConfig).options(joinedload(RemanentConfig.updated_by))
    all_remanent_history_objs = db.session.execute(all_remanent_history_query.order_by(RemanentConfig.effective_date.desc(), RemanentConfig.id.desc())).scalars().all() # AÑADIDO: Ordenar también por ID
    
    history_for_table = []
    for entry_obj in all_remanent_history_objs:
        history_for_table.append({
            'default_remanent_weight_kg': entry_obj.default_remanent_weight_kg,
            'effective_date': entry_obj.effective_date.isoformat(),
            'updated_by_first_name': entry_obj.updated_by.first_name if entry_obj.updated_by else 'N/A',
            'updated_by_last_name': entry_obj.updated_by.last_name if entry_obj.updated_by else 'N/A'
        })


    return render_template('config/remanent_config.html', 
                           title='Configuración de Remanente', 
                           form=form,
                           current_remanent=current_remanent,
                           history=history_for_table)

# ----------------------------------------------------
# Historial de Precios SERTEC (MODIFICADO para Fechado Efectivo)
# ----------------------------------------------------
@config_bp.route('/sertec_price', methods=['GET', 'POST'])
@login_required
@admin_required
def sertec_price_configuration():
    form = SertecPriceForm()
    if form.validate_on_submit():
        new_price_entry = SertecPriceHistory(
            value_usd_per_kg=form.value_usd_per_kg.data,
            effective_date=datetime.utcnow(), 
            user_id=current_user.id
        )
        db.session.add(new_price_entry)
        db.session.commit()
        flash(f'Nuevo valor del kilo de residuo SERTEC ({new_price_entry.value_usd_per_kg} USD/kg) registrado exitosamente, efectivo desde ahora.', 'success')
        return redirect(url_for('config.sertec_price_configuration'))
    
    # Obtener el precio actual de Sertec (el más reciente por fecha efectiva y ID)
    current_sertec_price_query = sa_select(SertecPriceHistory).options(joinedload(SertecPriceHistory.user))
    if current_user.role != 'superuser':
        current_sertec_price_query = current_sertec_price_query.join(User).filter(User.company_id == current_user.company_id)
    
    current_sertec_price_obj = db.session.execute(
        current_sertec_price_query
        .order_by(SertecPriceHistory.effective_date.desc(), SertecPriceHistory.id.desc()) # AÑADIDO: Ordenar también por ID
        .limit(1)
    ).scalar_one_or_none()
    
    current_sertec_price = None
    if current_sertec_price_obj:
        current_sertec_price = {
            'value_usd_per_kg': current_sertec_price_obj.value_usd_per_kg,
            'effective_date': current_sertec_price_obj.effective_date.isoformat(),
            'user_first_name': current_sertec_price_obj.user.first_name if current_sertec_price_obj.user else 'N/A',
            'user_last_name': current_sertec_price_obj.user.last_name if current_sertec_price_obj.user else 'N/A'
        }
        # Pre-rellenar el formulario con el valor actual si es GET
        if request.method == 'GET':
            form.value_usd_per_kg.data = current_sertec_price_obj.value_usd_per_kg
    else:
        # Si no hay ninguna configuración de precio Sertec, sugerir el valor por defecto
        if request.method == 'GET':
            form.value_usd_per_kg.data = 0.0 # O cualquier valor por defecto inicial que consideres

    # Obtener todo el historial de precios de Sertec
    all_sertec_price_history_query = sa_select(SertecPriceHistory).options(joinedload(SertecPriceHistory.user))
    if current_user.role != 'superuser':
        all_sertec_price_history_query = all_sertec_price_history_query.join(User).filter(User.company_id == current_user.company_id)
    
    all_sertec_price_history_objs = db.session.execute(all_sertec_price_history_query.order_by(SertecPriceHistory.effective_date.desc(), SertecPriceHistory.id.desc())).scalars().all()

    history_for_table = []
    for entry_obj in all_sertec_price_history_objs:
        history_for_table.append({
            'value_usd_per_kg': entry_obj.value_usd_per_kg,
            'effective_date': entry_obj.effective_date.isoformat(),
            'user_first_name': entry_obj.user.first_name if entry_obj.user else 'N/A',
            'user_last_name': entry_obj.user.last_name if entry_obj.user else 'N/A'
        })

    # Datos para el gráfico de tendencia
    sertec_price_history_for_chart_query = sa_select(SertecPriceHistory)
    if current_user.role != 'superuser':
        sertec_price_history_for_chart_query = sertec_price_history_for_chart_query.join(User).filter(User.company_id == current_user.company_id)
    
    sertec_price_history_for_chart_objs = db.session.execute(sertec_price_history_for_chart_query.order_by(SertecPriceHistory.effective_date.asc(), SertecPriceHistory.id.asc())).scalars().all()

    chart_data_sertec = []
    for entry_obj in sertec_price_history_for_chart_objs:
        chart_data_sertec.append({
            'effective_date': entry_obj.effective_date.isoformat(),
            'value_usd_per_kg': entry_obj.value_usd_per_kg
        })

    return render_template('config/sertec_price.html', 
                           title='Configuración: Precio SERTEC', 
                           form=form,
                           current_sertec_price=current_sertec_price,
                           history=history_for_table,
                           chart_data_sertec=chart_data_sertec)