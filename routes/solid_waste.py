# D:\Documents\Desktop\App_Trat_residuos\routes\solid_waste.py

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from sqlalchemy import select, desc
from datetime import datetime, date
import calendar

from extensions import db
from models import SolidWasteData, User, Company 
from forms import SolidWasteDataForm 
from utils.decorators import role_required 

solid_waste_bp = Blueprint('solid_waste', __name__, template_folder='../templates/solid_waste')


@solid_waste_bp.route('/add', methods=['GET', 'POST'])
@login_required
@role_required(['admin', 'superuser']) # <-- MODIFICADO: Solo 'admin' y 'superuser' pueden agregar
def add_solid_waste():
    form = SolidWasteDataForm()
    if form.validate_on_submit():
        try:
            company_id = current_user.company_id 
            
            new_entry = SolidWasteData(
                date=form.date.data,
                solid_waste_kg=form.solid_waste_kg.data,
                user_id=current_user.id,
                company_id=company_id
            )
            db.session.add(new_entry)
            db.session.commit()
            flash('Registro de kilos de residuo sólido agregado exitosamente.', 'success')
            return redirect(url_for('solid_waste.list_solid_waste'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al agregar el registro: {str(e)}', 'danger')
            # app_logger.error(f"Error adding solid waste data: {e}", exc_info=True)
    return render_template('add_solid_waste.html', title='Cargar Kilos de Residuo Sólido', form=form)


@solid_waste_bp.route('/list')
@login_required
@role_required(['admin', 'superuser', 'viewer']) # <-- MODIFICADO: Permite a 'viewer' ver el listado
def list_solid_waste():
    page = request.args.get('page', 1, type=int)
    per_page = 10

    query = select(SolidWasteData).order_by(desc(SolidWasteData.date), desc(SolidWasteData.created_at))

    if current_user.role not in ['admin', 'superuser']:
        query = query.where(SolidWasteData.company_id == current_user.company_id)

    pagination = db.paginate(query, page=page, per_page=per_page, error_out=False)
    solid_waste_entries = pagination.items

    return render_template('list_solid_waste.html', 
                           title='Kilos de Residuos Sólidos Registrados', 
                           entries=solid_waste_entries,
                           pagination=pagination)


@solid_waste_bp.route('/edit/<int:entry_id>', methods=['GET', 'POST'])
@login_required
@role_required(['admin', 'superuser']) # <-- MODIFICADO: Solo 'admin' y 'superuser' pueden editar
def edit_solid_waste(entry_id):
    entry = db.session.scalar(select(SolidWasteData).where(SolidWasteData.id == entry_id))

    if not entry:
        flash('Registro no encontrado.', 'danger')
        return redirect(url_for('solid_waste.list_solid_waste'))
    
    # Restricción de edición: un admin solo puede editar registros de su compañía, superuser todos.
    # Un usuario normal solo puede editar sus propios registros.
    if current_user.role == 'admin' and entry.company_id != current_user.company_id:
        flash('No tienes permiso para editar este registro de otra compañía.', 'danger')
        return redirect(url_for('solid_waste.list_solid_waste'))
    
    # Si el usuario no es admin/superuser Y el registro no le pertenece
    if not (current_user.role in ['admin', 'superuser'] or entry.user_id == current_user.id):
        flash('No tienes permiso para editar este registro.', 'danger')
        return redirect(url_for('solid_waste.list_solid_waste'))

    form = SolidWasteDataForm(obj=entry) 

    if form.validate_on_submit():
        try:
            form.populate_obj(entry)
            db.session.commit()
            flash('Registro actualizado exitosamente.', 'success')
            return redirect(url_for('solid_waste.list_solid_waste'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al actualizar el registro: {str(e)}', 'danger')
            # app_logger.error(f"Error updating solid waste data: {e}", exc_info=True)
    
    return render_template('edit_solid_waste.html', title='Editar Registro de Residuo Sólido', form=form, entry_id=entry.id)


@solid_waste_bp.route('/delete/<int:entry_id>', methods=['POST'])
@login_required
@role_required(['admin', 'superuser']) # <-- MODIFICADO: Solo 'admin' y 'superuser' pueden eliminar
def delete_solid_waste(entry_id):
    entry = db.session.scalar(select(SolidWasteData).where(SolidWasteData.id == entry_id))

    if not entry:
        flash('Registro no encontrado.', 'danger')
        return redirect(url_for('solid_waste.list_solid_waste'))
    
    # Restricción de eliminación (similar a edición)
    if current_user.role == 'admin' and entry.company_id != current_user.company_id:
        flash('No tienes permiso para eliminar este registro de otra compañía.', 'danger')
        return redirect(url_for('solid_waste.list_solid_waste'))
    
    # Si el usuario no es admin/superuser Y el registro no le pertenece
    if not (current_user.role in ['admin', 'superuser'] or entry.user_id == current_user.id):
        flash('No tienes permiso para eliminar este registro.', 'danger')
        return redirect(url_for('solid_waste.list_solid_waste'))

    try:
        db.session.delete(entry)
        db.session.commit()
        flash('Registro eliminado exitosamente.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al eliminar el registro: {str(e)}', 'danger')
        # app_logger.error(f"Error deleting solid waste data: {e}", exc_info=True)
    
    return redirect(url_for('solid_waste.list_solid_waste'))


def get_iso_week_number(date_obj):
    return date_obj.isocalendar()[1]