# D:\Documents\Desktop\App_Trat_residuos\routes\plants.py

from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user
from sqlalchemy import select, desc
from extensions import db # db es la instancia de SQLAlchemy
from models import Plant 
from utils.decorators import role_required 
from forms import PlantForm 

plants_bp = Blueprint('plants', __name__, template_folder='../templates/config/plants')

# =========================================================================
# GESTIÓN DE PLANTAS (CRUD)
# =========================================================================

@plants_bp.route('/')
@login_required
@role_required(['admin', 'superuser']) 
def list_plants():
    plants = db.session.execute(select(Plant).order_by(Plant.name)).scalars().all()
    return render_template('list_plants.html', title='Gestión de Plantas', plants=plants)

@plants_bp.route('/new', methods=['GET', 'POST'])
@login_required
@role_required(['admin', 'superuser'])
def new_plant():
    form = PlantForm()
    if form.validate_on_submit():
        new_plant_obj = Plant(name=form.name.data, location=form.location.data, is_active=form.is_active.data)
        db.session.add(new_plant_obj)
        db.session.commit()
        flash(f'Planta "{new_plant_obj.name}" creada exitosamente.', 'success')
        return redirect(url_for('plants.list_plants'))
    return render_template('form_plant.html', title='Nueva Planta', form=form, is_edit=False)

@plants_bp.route('/edit/<int:plant_id>', methods=['GET', 'POST'])
@login_required
@role_required(['admin', 'superuser'])
def edit_plant(plant_id):
    # CORRECCIÓN: Usar db.get_or_404() directamente sobre la instancia de Flask-SQLAlchemy
    plant = db.get_or_404(Plant, plant_id)
    
    form = PlantForm(obj=plant)
    
    # Necesitamos pasar el nombre original de la planta para la validación de unicidad en el formulario
    form.original_name = plant.name

    if form.validate_on_submit():
        plant.name = form.name.data
        plant.location = form.location.data
        plant.is_active = form.is_active.data
        db.session.commit()
        flash(f'Planta "{plant.name}" actualizada exitosamente.', 'success')
        return redirect(url_for('plants.list_plants'))
    return render_template('form_plant.html', title='Editar Planta', form=form, is_edit=True)

@plants_bp.route('/delete/<int:plant_id>', methods=['POST'])
@login_required
@role_required(['superuser']) 
def delete_plant(plant_id):
    # CORRECCIÓN: Usar db.get_or_404()
    plant = db.get_or_404(Plant, plant_id)
    
    # Comprobar si hay DailyProductionData asociados (para evitar Foreign Key violation)
    if plant.production_data_entries: 
        flash(f'No se puede eliminar la planta "{plant.name}" porque tiene registros de producción asociados. Inactívala en su lugar.', 'danger')
        return redirect(url_for('plants.list_plants'))

    db.session.delete(plant)
    db.session.commit()
    flash(f'Planta "{plant.name}" eliminada exitosamente.', 'success')
    return redirect(url_for('plants.list_plants'))

@plants_bp.route('/toggle_status/<int:plant_id>')
@login_required
@role_required(['admin', 'superuser'])
def toggle_plant_status(plant_id):
    # CORRECCIÓN: Usar db.get_or_404()
    plant = db.get_or_404(Plant, plant_id)
    
    plant.is_active = not plant.is_active
    db.session.commit()
    status = "activada" if plant.is_active else "inactivada"
    flash(f'Planta "{plant.name}" ha sido {status}.', 'info')
    return redirect(url_for('plants.list_plants'))