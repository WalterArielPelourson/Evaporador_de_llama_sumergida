# D:\Documents\Desktop\App_Trat_residuos\routes\users.py

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from extensions import db
from models import User, Company
from forms import UserForm, ChangePasswordForm
from .companies import admin_required, superuser_required # Importamos ambos decoradores
from werkzeug.security import generate_password_hash


users = Blueprint('users', __name__)

@users.route('/')
@login_required
@admin_required # Este decorador ahora permite tanto 'admin' como 'superuser'
def list_users():
    query = db.session.query(User).options(db.joinedload(User.company))
    
    # MODIFICACIÓN: Filtrar usuarios por company_id si no es superuser
    if current_user.role != 'superuser':
        query = query.filter(User.company_id == current_user.company_id)
        
    users_list = query.order_by(User.first_name, User.last_name).all()
    return render_template('users/list.html', title='Gestión de Usuarios', users=users_list)

@users.route('/new', methods=['GET', 'POST'])
@login_required
@admin_required # Permite a 'admin' y 'superuser' crear usuarios
def new_user():
    form = UserForm()
    
    # MODIFICACIÓN: Cargar opciones de empresa basadas en el rol
    companies_query = db.session.query(Company).order_by(Company.social_reason)
    if current_user.role != 'superuser':
        # Un admin solo puede crear usuarios en su propia empresa
        companies_query = companies_query.filter(Company.id == current_user.company_id)
        
    companies_choices = [(c.id, c.social_reason) for c in companies_query.all()]
    if not companies_choices:
        companies_choices = [(0, 'No hay empresas registradas')]
    form.company_id.choices = companies_choices

    # LÓGICA DE MODIFICACIÓN: Restringir la asignación del rol 'superuser'
    # Si el usuario actual NO es 'superuser', no puede asignar ese rol.
    if current_user.role != 'superuser':
        form.role.choices = [choice for choice in form.role.choices if choice[0] != 'superuser']
    
    form.user_id.data = None # Para que la validación de email no falle al crear un nuevo usuario

    if form.validate_on_submit():
        # Validar si un no-superuser intenta asignar el rol 'superuser'
        if form.role.data == 'superuser' and current_user.role != 'superuser':
            flash('No tienes permiso para asignar el rol de Super Usuario.', 'danger')
            return render_template('users/form.html', title='Nuevo Usuario', form=form, is_edit=False)

        # MODIFICACIÓN: Si el usuario actual es 'admin', el company_id del nuevo usuario debe ser el suyo
        if current_user.role == 'admin' and form.company_id.data != current_user.company_id:
            flash('No tienes permiso para crear usuarios en otras empresas.', 'danger')
            return render_template('users/form.html', title='Nuevo Usuario', form=form, is_edit=False)

        initial_password = "password123" # ¡CAMBIAR ESTO POR UNA GENERACIÓN SEGURA O UN PROCESO DE RESTABLECIMIENTO!
        user = User(first_name=form.first_name.data,
                    last_name=form.last_name.data,
                    email=form.email.data,
                    role=form.role.data,
                    company_id=form.company_id.data,
                    is_active=form.is_active.data,
                    must_change_password=True)
        user.set_password(initial_password)
        db.session.add(user)
        db.session.commit()
        flash(f'Usuario "{user.email}" creado exitosamente. La contraseña inicial es: {initial_password}. El usuario deberá cambiarla en el primer ingreso.', 'success')
        return redirect(url_for('users.list_users'))
    return render_template('users/form.html', title='Nuevo Usuario', form=form, is_edit=False)

@users.route('/edit/<int:user_id>', methods=['GET', 'POST'])
@login_required
@admin_required # Permite a 'admin' y 'superuser' editar usuarios
def edit_user(user_id):
    user = db.session.query(User).get_or_404(user_id)

    # MODIFICACIÓN: Restringir edición de usuarios de otras empresas para 'admin'
    if current_user.role == 'admin' and user.company_id != current_user.company_id:
        flash('No tienes permiso para editar usuarios de otras empresas.', 'danger')
        return redirect(url_for('users.list_users'))

    # LÓGICA DE MODIFICACIÓN: Restringir la edición de un 'superuser' por un 'admin'
    if user.role == 'superuser' and current_user.role != 'superuser':
        flash('No tienes permiso para editar un Super Usuario.', 'danger')
        return redirect(url_for('users.list_users'))

    form = UserForm(obj=user)
    
    # MODIFICACIÓN: Cargar opciones de empresa basadas en el rol
    companies_query = db.session.query(Company).order_by(Company.social_reason)
    if current_user.role != 'superuser':
        companies_query = companies_query.filter(Company.id == current_user.company_id)
        
    companies_choices = [(c.id, c.social_reason) for c in companies_query.all()]
    if not companies_choices:
        companies_choices = [(0, 'No hay empresas registradas')]
    form.company_id.choices = companies_choices

    # LÓGICA DE MODIFICACIÓN: Restringir la asignación/cambio del rol 'superuser'
    # Si el usuario actual NO es 'superuser', no puede cambiar roles a 'superuser'.
    if current_user.role != 'superuser':
        form.role.choices = [choice for choice in form.role.choices if choice[0] != 'superuser']
        
    form.user_id.data = user_id

    if form.validate_on_submit():
        # Validar si un no-superuser intenta asignar el rol 'superuser'
        if form.role.data == 'superuser' and current_user.role != 'superuser':
            flash('No tienes permiso para asignar el rol de Super Usuario.', 'danger')
            return render_template('users/form.html', title='Editar Usuario', form=form, is_edit=True, user=user)

        # MODIFICACIÓN: Un admin no puede cambiar la empresa de un usuario
        if current_user.role == 'admin' and form.company_id.data != user.company_id:
            flash('No tienes permiso para cambiar la empresa de un usuario.', 'danger')
            # Forzar el company_id de vuelta al original si se intentó cambiar
            form.company_id.data = user.company_id
            return render_template('users/form.html', title='Editar Usuario', form=form, is_edit=True, user=user)

        # Si se intenta desactivar a un superusuario por un no-superuser
        if user.role == 'superuser' and current_user.role != 'superuser' and not form.is_active.data:
             flash('Un administrador no puede desactivar a un Super Usuario.', 'danger')
             return render_template('users/form.html', title='Editar Usuario', form=form, is_edit=True, user=user)

        if form.password.data:
            user.set_password(form.password.data)
            user.must_change_password = True
        else:
            pass 
            
        user.first_name = form.first_name.data
        user.last_name = form.last_name.data
        user.email = form.email.data
        user.role = form.role.data
        user.company_id = form.company_id.data # Esta línea se ejecuta después de las validaciones de company_id
        user.is_active = form.is_active.data
        user.must_change_password = form.must_change_password.data
        
        db.session.commit()
        flash(f'Usuario "{user.first_name} {user.last_name}" actualizado exitosamente!', 'success')
        return redirect(url_for('users.list_users'))
        
    return render_template('users/form.html', title='Editar Usuario', form=form, is_edit=True, user=user)

@users.route('/toggle_status/<int:user_id>')
@login_required
@admin_required # Permite a 'admin' y 'superuser' cambiar estado de usuarios
def toggle_user_status(user_id):
    user = db.session.query(User).get_or_404(user_id)

    # MODIFICACIÓN: Restringir toggle de usuarios de otras empresas para 'admin'
    if current_user.role == 'admin' and user.company_id != current_user.company_id:
        flash('No tienes permiso para cambiar el estado de usuarios de otras empresas.', 'danger')
        return redirect(url_for('users.list_users'))

    # LÓGICA DE MODIFICACIÓN: Un admin no puede activar/desactivar un superuser
    if user.role == 'superuser' and current_user.role != 'superuser':
        flash('No tienes permiso para cambiar el estado de un Super Usuario.', 'danger')
        return redirect(url_for('users.list_users'))
    
    # Prevenir que un usuario se desactive a sí mismo
    if current_user.id == user.id:
        flash('No puedes cambiar el estado de tu propia cuenta.', 'danger')
        return redirect(url_for('users.list_users'))

    user.is_active = not user.is_active
    db.session.commit()
    status = "activado" if user.is_active else "inactivado"
    flash(f'Usuario "{user.email}" ha sido {status}.', 'info')
    return redirect(url_for('users.list_users'))

@users.route('/delete/<int:user_id>', methods=['POST'])
@login_required
@admin_required # Permite a 'admin' y 'superuser' eliminar usuarios
def delete_user(user_id):
    user = db.session.query(User).get_or_404(user_id)

    # MODIFICACIÓN: Restringir eliminación de usuarios de otras empresas para 'admin'
    if current_user.role == 'admin' and user.company_id != current_user.company_id:
        flash('No tienes permiso para eliminar usuarios de otras empresas.', 'danger')
        return redirect(url_for('users.list_users'))

    # LÓGICA DE MODIFICACIÓN: Un admin no puede eliminar un superuser
    if user.role == 'superuser' and current_user.role != 'superuser':
        flash('No tienes permiso para eliminar un Super Usuario.', 'danger')
        return redirect(url_for('users.list_users'))

    if user.id == current_user.id:
        flash('No puedes eliminar tu propia cuenta.', 'danger')
        return redirect(url_for('users.list_users'))

    db.session.delete(user)
    db.session.commit()
    flash(f'Usuario "{user.email}" eliminado exitosamente.', 'success')
    return redirect(url_for('users.list_users'))

# La ruta para cambiar la contraseña personal del usuario logueado.
# Se asume que está en el Blueprint 'auth' como 'auth.change_password'.