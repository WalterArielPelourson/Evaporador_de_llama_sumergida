# D:\Documents\Desktop\App_Trat_residuos\routes\quality_control.py

import os
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, send_from_directory
from flask_login import login_required, current_user
from sqlalchemy import select, desc
from sqlalchemy.orm import joinedload 
from datetime import datetime, date
from werkzeug.utils import secure_filename 
from werkzeug.datastructures import FileStorage

from extensions import db
from models import QualityControl, QualityControlParameter, User, Company 
from forms import QualityControlForm, QualityControlParameterForm 
from utils.decorators import role_required 

quality_control_bp = Blueprint('quality_control', __name__, template_folder='../templates/quality_control')

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']

def save_image(file):
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        if not os.path.exists(current_app.config['UPLOAD_FOLDER']):
            os.makedirs(current_app.config['UPLOAD_FOLDER'])
        filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
        base, ext = os.path.splitext(filename)
        counter = 1
        while os.path.exists(filepath):
            filename = f"{base}_{counter}{ext}"
            filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], filename)
            counter += 1
        file.save(filepath)
        return os.path.join(current_app.config['UPLOAD_FOLDER'], filename) # Retorna la ruta relativa para DB
    return None


@quality_control_bp.route('/add', methods=['GET', 'POST'])
@login_required
@role_required(['admin', 'superuser']) # <-- MODIFICADO: Solo 'admin' y 'superuser' pueden agregar
def add_quality_control():
    form = QualityControlForm()

    # Si es GET y el formulario no tiene parámetros, añade uno vacío por defecto para que se vea en la UI
    if request.method == 'GET' and not form.parameters.entries:
        form.parameters.append_entry()

    if form.validate_on_submit():
        try:
            file_path = None
            if form.analysis_file.data and isinstance(form.analysis_file.data, FileStorage):
                file = form.analysis_file.data
                if allowed_file(file.filename):
                    filename = secure_filename(file.filename)
                    # Asegurarse de que el directorio de subidas exista
                    upload_folder = current_app.config['UPLOAD_FOLDER']
                    os.makedirs(upload_folder, exist_ok=True)
                    file_path = os.path.join(upload_folder, filename)
                    file.save(file_path)
                else:
                    flash('Tipo de archivo no permitido.', 'danger')
                    return render_template('add_quality_control.html', title='Cargar Control de Calidad', form=form)

            new_qc = QualityControl(
                date=form.date.data,
                user_id=current_user.id,
                company_id=current_user.company_id,
                file_path=file_path,
                observations=form.observations.data
            )
            db.session.add(new_qc)
            db.session.flush() # Para obtener el ID de new_qc antes del commit final

            # Guardar los parámetros
            for param_entry in form.parameters.entries: # Renombrado a param_entry para mayor claridad
                param_form = param_entry.form # Acceder al sub-formulario
                if param_form.description.data and param_form.value.data: # Solo guardar si hay datos
                    new_param = QualityControlParameter(
                        quality_control_id=new_qc.id,
                        description=param_form.description.data, 
                        value=param_form.value.data              
                    )
                    db.session.add(new_param)

            db.session.commit()
            flash('Control de calidad agregado exitosamente.', 'success')
            return redirect(url_for('quality_control.list_quality_controls'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al agregar el control de calidad: {str(e)}', 'danger')
            current_app.logger.error(f"Error adding quality control: {e}", exc_info=True)
            return render_template('add_quality_control.html', title='Cargar Control de Calidad', form=form)
    else: 
        flash_messages_exist = False
        for field, errors in form.errors.items():
            if errors and field != 'csrf_token':
                flash_messages_exist = True
                for error in errors:
                    field_label = form[field].label.text if hasattr(form[field], 'label') else field
                    flash(f'Error en el campo "{field_label}": {error}', 'danger')
                    current_app.logger.warning(f'Form validation error in "{field}": {error}')
        
        if form.parameters.errors:
            for i, param_errors in enumerate(form.parameters.errors):
                if param_errors:
                    flash_messages_exist = True
                    for field_name, errors in param_errors.items():
                        if hasattr(form.parameters.entries[i].form, field_name):
                             field_label = getattr(form.parameters.entries[i].form, field_name).label.text
                        else:
                             field_label = field_name

                        for error in errors:
                            flash(f'Error en Parámetro {i+1} - {field_label}: {error}', 'danger')
                            current_app.logger.warning(f'Form validation error in Parameter {i+1} - {field_name}: {error}')

        if not flash_messages_exist:
            flash('El formulario contiene errores. Por favor, revisa los campos e intenta de nuevo.', 'danger')
            current_app.logger.warning(f"Form validation failed for add_quality_control with no specific field errors flashed. Full errors: {form.errors}")

    return render_template('add_quality_control.html', title='Cargar Control de Calidad', form=form)


@quality_control_bp.route('/list')
@login_required
@role_required(['admin', 'superuser', 'viewer']) # <-- CORRECTO: Permite a 'viewer' ver el listado
def list_quality_controls():
    page = request.args.get('page', 1, type=int)
    per_page = 10

    query = select(QualityControl).options(joinedload(QualityControl.user), joinedload(QualityControl.company)).order_by(desc(QualityControl.date), desc(QualityControl.created_at))

    if current_user.role != 'superuser':
        query = query.where(QualityControl.company_id == current_user.company_id)

    pagination = db.paginate(query, page=page, per_page=per_page, error_out=False)
    quality_controls = pagination.items

    return render_template('list_quality_controls.html', 
                           title='Controles de Calidad Registrados', 
                           controls=quality_controls,
                           pagination=pagination)


@quality_control_bp.route('/edit/<int:control_id>', methods=['GET', 'POST'])
@login_required
@role_required(['admin', 'superuser']) # <-- MODIFICADO: Solo 'admin' y 'superuser' pueden editar
def edit_quality_control(control_id):
    qc = db.session.scalar(select(QualityControl).options(joinedload(QualityControl.parameters)).where(QualityControl.id == control_id))

    if not qc:
        flash('Control de calidad no encontrado.', 'danger')
        return redirect(url_for('quality_control.list_quality_controls'))
    
    # Restricción adicional: un admin solo puede editar registros de su compañía, superuser todos.
    # Un usuario normal (si fuera viewer, pero viewers no llegan aquí por el decorador) NO puede editar.
    if current_user.role == 'admin' and qc.company_id != current_user.company_id:
        flash('No tienes permiso para editar este control de otra compañía.', 'danger')
        return redirect(url_for('quality_control.list_quality_controls'))
    
    # Si el usuario no es admin/superuser Y el control no le pertenece, esto ya está cubierto por el decorador.
    # Esta verificación interna es redundante si el decorador es estricto y no incluye 'viewer'.
    # Si el decorador incluyera 'viewer' y esta fuera la restricción para el propio user, entonces sería relevante.
    # Por ahora, con el decorador restringido a admin/superuser, esta línea se puede simplificar o quitar.
    # La dejo comentada para claridad si decides relajar el decorador y usar esta lógica.
    # if not (current_user.role in ['admin', 'superuser'] or qc.user_id == current_user.id):
    #     flash('No tienes permiso para editar este control.', 'danger')
    #     return redirect(url_for('quality_control.list_quality_controls'))


    form = QualityControlForm(obj=qc)

    if request.method == 'GET':
        while len(form.parameters.entries) > 0:
            form.parameters.pop_entry()
            
        for param in qc.parameters:
            form.parameters.append_entry({'id': param.id, 'description': param.description, 'value': param.value})
        if not form.parameters.entries:
            form.parameters.append_entry()
    
    if form.validate_on_submit():
        try:
            form.populate_obj(qc) 

            if form.analysis_file.data and isinstance(form.analysis_file.data, FileStorage):
                file = form.analysis_file.data
                if allowed_file(file.filename):
                    if qc.file_path and os.path.exists(qc.file_path):
                        try:
                            os.remove(qc.file_path)
                        except OSError as e:
                            current_app.logger.warning(f"Error deleting old file {qc.file_path}: {e}")
                    
                    filename = secure_filename(file.filename)
                    upload_folder = current_app.config['UPLOAD_FOLDER']
                    os.makedirs(upload_folder, exist_ok=True)
                    file_path = os.path.join(upload_folder, filename)
                    file.save(file_path)
                    qc.file_path = file_path 
                else:
                    flash('Tipo de archivo no permitido.', 'danger')
                    return render_template('edit_quality_control.html', title='Editar Control de Calidad', form=form, control_id=control_id, qc=qc)
            
            existing_parameters = {p.id: p for p in qc.parameters}
            
            for param_entry in form.parameters.entries: 
                param_form = param_entry.form 
                
                if param_form.id.data and param_form.delete.data == 'True': 
                    param_id = int(param_form.id.data)
                    if param_id in existing_parameters:
                        db.session.delete(existing_parameters[param_id])
                
                elif param_form.description.data and param_form.value.data: 
                    if param_form.id.data: 
                        param_id = int(param_form.id.data)
                        param_obj = existing_parameters.get(param_id)
                        if param_obj:
                            param_obj.description = param_form.description.data 
                            param_obj.value = param_form.value.data             
                        else: 
                            flash(f'Advertencia: Parámetro con ID {param_id} no encontrado para actualizar. Se creará como nuevo.', 'warning')
                            new_param = QualityControlParameter(
                                quality_control_id=qc.id,
                                description=param_form.description.data, 
                                value=param_form.value.data              
                            )
                            db.session.add(new_param)
                    else: 
                        new_param = QualityControlParameter(
                            quality_control_id=qc.id,
                            description=param_form.description.data, 
                            value=param_form.value.data              
                        )
                        db.session.add(new_param)
            
            db.session.commit()
            flash('Control de calidad actualizado exitosamente.', 'success')
            return redirect(url_for('quality_control.list_quality_controls'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error al actualizar el control de calidad: {str(e)}', 'danger')
            current_app.logger.error(f"Error updating quality control {control_id}: {e}", exc_info=True)
            form = QualityControlForm(request.form, obj=qc)

    else: 
        flash_messages_exist = False
        for field, errors in form.errors.items():
            if errors and field != 'csrf_token':
                flash_messages_exist = True
                for error in errors:
                    field_label = form[field].label.text if hasattr(form[field], 'label') else field
                    flash(f'Error en el campo "{field_label}": {error}', 'danger')
                    current_app.logger.warning(f'Form validation error in "{field}": {error}')
        
        if form.parameters.errors:
            for i, param_errors in enumerate(form.parameters.errors):
                if param_errors:
                    flash_messages_exist = True
                    for field_name, errors in param_errors.items():
                        if hasattr(form.parameters.entries[i].form, field_name):
                             field_label = getattr(form.parameters.entries[i].form, field_name).label.text
                        else:
                             field_label = field_name

                        for error in errors:
                            flash(f'Error en Parámetro {i+1} - {field_label}: {error}', 'danger')
                            current_app.logger.warning(f'Form validation error in Parameter {i+1} - {field_name}: {error}')

        if not flash_messages_exist: 
            flash('El formulario contiene errores. Por favor, revisa los campos e intenta de nuevo.', 'danger')
            current_app.logger.warning(f"Form validation failed for edit_quality_control with no specific field errors flashed. Full errors: {form.errors}")

    return render_template('edit_quality_control.html', title='Editar Control de Calidad', form=form, control_id=control_id, qc=qc)


@quality_control_bp.route('/delete/<int:control_id>', methods=['POST'])
@login_required
@role_required(['admin', 'superuser']) # <-- MODIFICADO: Solo 'admin' y 'superuser' pueden eliminar
def delete_quality_control(control_id):
    qc = db.session.scalar(select(QualityControl).where(QualityControl.id == control_id))

    if not qc:
        flash('Control de calidad no encontrado.', 'danger')
        return redirect(url_for('quality_control.list_quality_controls'))
    
    # Restricción adicional para eliminación (similar a edición)
    if current_user.role == 'admin' and qc.company_id != current_user.company_id:
        flash('No tienes permiso para eliminar este control de otra compañía.', 'danger')
        return redirect(url_for('quality_control.list_quality_controls'))
    
    # Si el usuario no es admin/superuser Y el registro no le pertenece
    if not (current_user.role in ['admin', 'superuser'] or qc.user_id == current_user.id):
        flash('No tienes permiso para eliminar este control.', 'danger')
        return redirect(url_for('quality_control.list_quality_controls'))


    try:
        if qc.file_path and os.path.exists(qc.file_path):
            try:
                os.remove(qc.file_path)
            except OSError as e:
                current_app.logger.warning(f"Error deleting associated file {qc.file_path}: {e}")

        db.session.delete(qc)
        db.session.commit()
        flash('Control de calidad eliminado exitosamente.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al eliminar el control de calidad: {str(e)}', 'danger')
        current_app.logger.error(f"Error deleting quality control {control_id}: {e}", exc_info=True)
    
    return redirect(url_for('quality_control.list_quality_controls'))


@quality_control_bp.route('/download_file/<int:control_id>')
@login_required
@role_required(['admin', 'superuser', 'viewer']) # <-- CORRECTO: 'viewer' puede descargar archivos
def download_quality_control_file(control_id):
    qc = db.session.scalar(select(QualityControl).where(QualityControl.id == control_id))

    if not qc: # Si qc es None, no hay necesidad de verificar qc.file_path
        flash('Archivo no encontrado para este control de calidad.', 'danger')
        return redirect(url_for('quality_control.list_quality_controls'))
    
    # Verificación de permisos para descarga (más estricta)
    # Un admin/superuser puede descargar cualquiera. Un viewer/user solo el suyo.
    if current_user.role == 'admin' and qc.company_id != current_user.company_id:
        flash('No tienes permiso para descargar este archivo de otra compañía.', 'danger')
        return redirect(url_for('quality_control.list_quality_controls'))
    
    if current_user.role == 'viewer' and qc.user_id != current_user.id:
        flash('No tienes permiso para descargar este archivo (solo tus propios archivos).', 'danger')
        return redirect(url_for('quality_control.list_quality_controls'))
        
    # Aquí es donde verificamos si el archivo existe antes de intentar enviar
    if not qc.file_path:
        flash('Archivo adjunto no disponible para este control de calidad.', 'danger')
        return redirect(url_for('quality_control.list_quality_controls'))


    directory = current_app.config['UPLOAD_FOLDER']
    filename = os.path.basename(qc.file_path) # Asegúrate de que qc.file_path contenga el nombre del archivo

    try:
        full_file_path = os.path.join(directory, filename)
        if not os.path.exists(full_file_path):
            flash('El archivo físico no se encontró en el servidor.', 'danger')
            current_app.logger.warning(f"File not found on disk: {qc.file_path} (expected at {full_file_path}) for QC ID: {control_id}")
            return redirect(url_for('quality_control.list_quality_controls'))

        return send_from_directory(directory, filename, as_attachment=True)
    except Exception as e:
        flash(f'Error al descargar el archivo: {str(e)}', 'danger')
        current_app.logger.error(f"Error downloading file {filename} for QC ID {control_id}: {e}", exc_info=True)
        return redirect(url_for('quality_control.list_quality_controls')
        )