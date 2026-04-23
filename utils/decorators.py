# D:\Documents\Desktop\App_Trat_residuos\utils\decorators.py

from functools import wraps
from flask import flash, redirect, url_for, abort
from flask_login import current_user

def role_required(roles):
    """
    Decorador que restringe el acceso a una ruta solo a usuarios con los roles especificados.
    Redirige al login si no está autenticado, o muestra un error 403 si no tiene el rol.
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                flash('Por favor, inicia sesión para acceder a esta página.', 'info')
                return redirect(url_for('auth.login'))
            if current_user.role not in roles:
                # Si el usuario no tiene el rol requerido, abortar con un error 403 (Acceso Denegado)
                # También puedes redirigir a una página de error personalizada
                abort(403) 
            return f(*args, **kwargs)
        return decorated_function
    return decorator