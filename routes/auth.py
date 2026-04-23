# D:\Documents\Desktop\App_Trat_residuos\routes\auth.py

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from extensions import db
from models import User # Asegúrate de que User esté importado
from forms import LoginForm, ChangePasswordForm
import logging

auth = Blueprint('auth', __name__)

logger = logging.getLogger(__name__) # Este logger podría ser app.logger o configurarse de otra forma globalmente

@auth.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        if current_user.role == 'admin' or current_user.role == 'superuser':
            return redirect(url_for('production.list_daily_data'))
        else:
            return redirect(url_for('reports.overview_report'))
            
    form = LoginForm()
    if form.validate_on_submit():
        user = db.session.query(User).filter_by(email=form.email.data).first()
        
        if user:
            if user.check_password(form.password.data) and user.is_active:
                login_user(user)
                next_page = request.args.get('next')

                if user.must_change_password:
                    flash('Debes cambiar tu contraseña en el primer ingreso.', 'warning')
                    return redirect(url_for('auth.change_password', next=next_page)) # Pasar next_page aquí también
                
                if next_page:
                    return redirect(next_page)
                elif current_user.role == 'admin' or current_user.role == 'superuser':
                    return redirect(url_for('production.list_daily_data'))
                else:
                    return redirect(url_for('reports.overview_report'))
            else:
                flash('Login fallido. Por favor, revisa tu email y contraseña.', 'danger')
        else:
            flash('Login fallido. Por favor, revisa tu email y contraseña.', 'danger')
    return render_template('auth/login.html', title='Login', form=form)

@auth.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Has cerrado sesión.', 'info')
    return redirect(url_for('auth.login'))

@auth.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    form = ChangePasswordForm()
    # Guardamos el ID del usuario ANTES de cualquier posible logout o problema con current_user
    user_id_to_process = current_user.id 
    
    if form.validate_on_submit():
        # Recargar el usuario fresco de la base de datos para esta operación
        # Esto asegura que estamos trabajando con una instancia persistente y ligada a la sesión
        # MODIFICACIÓN: Usar db.session.get()
        user_to_update = db.session.get(User, user_id_to_process)
        
        # Si el usuario no existe o la contraseña actual es incorrecta
        if not user_to_update or not user_to_update.check_password(form.old_password.data):
            flash('La contraseña actual es incorrecta.', 'danger')
            return render_template('auth/change_password.html', title='Cambiar Contraseña', form=form)
        
        try:
            user_to_update.set_password(form.new_password.data)
            user_to_update.must_change_password = False
            db.session.commit()
            
            # --- SOLUCIÓN PRINCIPAL APLICADA AQUÍ ---
            # Después del commit exitoso, volvemos a iniciar sesión con la instancia actualizada del usuario.
            # No es necesario logout_user() si vamos a login_user con la misma instancia,
            # pero Flask-Login maneja bien si ya hay un usuario logueado.
            # Simplemente recargamos el usuario desde la DB y lo volvemos a loguear para refrescar la sesión.
            
            # Recargar la instancia del usuario de la DB para asegurar que Flask-Login tenga la versión más reciente
            # MODIFICACIÓN: Usar db.session.get()
            user_reloaded = db.session.get(User, user_id_to_process) 
            if user_reloaded:
                login_user(user_reloaded) # Volver a iniciar sesión con la instancia actualizada
                flash('Tu contraseña ha sido actualizada.', 'success')

                # Redirigir a la página siguiente o por rol
                next_page = request.args.get('next')
                if next_page:
                    return redirect(next_page)
                elif user_reloaded.role == 'admin' or user_reloaded.role == 'superuser':
                    return redirect(url_for('production.list_daily_data'))
                else:
                    return redirect(url_for('reports.overview_report'))
            else:
                flash('Tu sesión expiró o hubo un problema. Por favor, inicia sesión nuevamente.', 'info')
                return redirect(url_for('auth.login'))
                
        except Exception as e:
            db.session.rollback()
            # Usar app.logger para registrar el error
            app.logger.error(f"Error al intentar guardar la nueva contraseña para el usuario {user_id_to_process}: {e}", exc_info=True)
            flash('Ocurrió un error al intentar guardar la nueva contraseña.', 'danger')
            return render_template('auth/change_password.html', title='Cambiar Contraseña', form=form)
            
    return render_template('auth/change_password.html', title='Cambiar Contraseña', form=form)