# D:\Documents\Desktop\App_Trat_residuos\app.py

import os
from flask import Flask, render_template, redirect, url_for, request, g, flash
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, time
from sqlalchemy import event, select 
from sqlalchemy.orm import joinedload
from sqlalchemy.orm import Session as SASession 
from flask_login import current_user
import json
import logging 
import pytz 

from config import Config
from flask_migrate import Migrate
from extensions import db, login_manager, mail, babel, moment 


# Configuración de logging para toda la aplicación
logging.basicConfig(level=logging.INFO) 
app_logger = logging.getLogger(__name__) 


# Configuración básica de login_manager
login_manager.login_view = 'auth.login'
login_manager.login_message_category = 'info'
login_manager.login_message = 'Por favor, inicia sesión para acceder a esta página.'

# Función auxiliar para obtener el ID del usuario actual de forma segura
def _get_current_user_id():
    if hasattr(g, 'user_id') and g.user_id is not None:
        return g.user_id
    if current_user and current_user.is_authenticated:
        return current_user.id
    return None

# Función para convertir un objeto de modelo a un diccionario de sus atributos
def _model_to_dict(obj):
    if not obj:
        return {}
    data = {}
    for column in obj.__table__.columns:
        if column.name == 'password_hash':
            continue
        value = getattr(obj, column.name)
        if isinstance(value, (datetime, date, time)):
            if isinstance(value, datetime) and value.tzinfo is None:
                value = pytz.utc.localize(value) 
            data[column.name] = value.isoformat()
        else:
            data[column.name] = value
    return data

# Función para calcular las diferencias entre dos diccionarios (old_values y new_values)
def _diff_dicts(old_dict, new_dict):
    diff = {'changed': {}, 'added': {}, 'removed': {}}

    for key, old_value in old_dict.items():
        if key not in new_dict:
            diff['removed'][key] = old_value
        elif old_value != new_dict[key]:
            diff['changed'][key] = {'old': old_value, 'new': new_dict[key]}
    
    for key, new_value in new_dict.items():
        if key not in old_dict:
            diff['added'][key] = new_value
    
    return diff

# ================================================================
# NUEVA FUNCIÓN: get_locale para Flask-Babel
# (AHORA NO USA DECORADOR, SE REGISTRA DESPUÉS)
# ================================================================
def get_locale(): # Ya no es un decorador
    return request.accept_languages.best_match(current_app.config['LANGUAGES'])


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    app.jinja_env.add_extension('jinja2.ext.do') 

    # Asocia las instancias de las extensiones con la aplicación Flask
    db.init_app(app)
    migrate = Migrate(app, db) 
    login_manager.init_app(app)
    mail.init_app(app) 
    # MODIFICACIÓN CLAVE: Inicializar Babel sin el decorador y asignar la función
    babel.init_app(app) 
    babel.locale_selector_func = get_locale # <-- MODIFICADO: Asignar la función después de init_app
    moment.init_app(app) 

    
    # Context processor para asegurar que g.user_id esté disponible en el contexto de request
    @app.before_request
    def set_g_user_id():
        g.user_id = _get_current_user_id()

    # ----------------------------------------------------------------
    # Filtro personalizado para formatear fechas en Jinja2 (MODIFICADO)
    # ----------------------------------------------------------------
    @app.template_filter('format_datetime')
    def format_datetime_filter(value, fmt='%d/%m/%Y %H:%M', timezone=None):
        if value is None:
            return ""
        
        # Si el valor es una cadena, intenta convertirlo a datetime
        if isinstance(value, str):
            try:
                if '.' in value:
                    value = datetime.fromisoformat(value)
                else:
                    value = datetime.strptime(value, '%Y-%m-%dT%H:%M:%S')
            except ValueError:
                return str(value) 

        # Para objetos datetime, aplicar la zona horaria
        if isinstance(value, datetime):
            if value.tzinfo is None:
                value = pytz.utc.localize(value)
            
            if timezone:
                target_timezone = pytz.timezone(timezone)
            else:
                target_timezone = pytz.timezone(app.config['BABEL_DEFAULT_TIMEZONE'])
            
            local_dt = value.astimezone(target_timezone)
            return local_dt.strftime(fmt)
        
        elif isinstance(value, date): 
            return value.strftime('%d/%m/%Y')
        
        elif isinstance(value, time): 
            return value.strftime('%H:%M')

        return str(value) 
    # ----------------------------------------------------------------

    # Importa TODOS los modelos *después* de que 'db' se ha inicializado con la app.
    # MODIFICACIÓN: Se agrega SolidWasteData, QualityControl, QualityControlParameter a las importaciones
    # MODIFICACIÓN: Se agrega Plant
    from models import User, Company, GasPriceHistory, Material, Substance, RemanentConfig, SertecPriceHistory, DailyProductionData, AuditLog, SolidWasteData, QualityControl, QualityControlParameter, Plant, AtmosphericCondition

    # Define el user_loader para Flask-Login
    @login_manager.user_loader
    def load_user(user_id):
        with app.app_context(): 
            stmt = select(User).options(joinedload(User.company)).where(User.id == int(user_id))
            return db.session.scalar(stmt) 


    # ----------------------------------------------------
    # Configuración de Event Listeners para Auditoría
    # ----------------------------------------------------

    # Listener para antes de la descarga (flush) de la sesión de SQLAlchemy
    @event.listens_for(db.session, 'before_flush')
    def receive_before_flush(session, flush_context, instances):
        user_id = _get_current_user_id()

        # Auditoría de objetos nuevos (CREATE)
        for obj in session.new:
            if isinstance(obj, db.Model) and obj.__class__.__name__ != 'AuditLog':
                audit_entry = AuditLog(
                    user_id=user_id,
                    action_type='CREATE',
                    model_name=obj.__class__.__name__,
                    new_values=json.dumps(_model_to_dict(obj), default=str)
                )
                session.add(audit_entry)

        # Auditoría de objetos modificados (UPDATE)
        for obj in session.dirty:
            if isinstance(obj, db.Model) and obj.__class__.__name__ != 'AuditLog':
                try:
                    original_obj_copy = session.query(obj.__class__).filter_by(id=obj.id).first()
                    old_values_dict = _model_to_dict(original_obj_copy) if original_obj_copy else {}
                    
                    new_values_dict = _model_to_dict(obj)

                    has_significant_changes = False
                    for key, new_val in new_values_dict.items():
                        if key not in old_values_dict or old_values_dict[key] != new_val:
                            if key not in ['updated_at', 'last_updated_at', 'created_at', 'timestamp']: 
                                has_significant_changes = True
                                break
                    
                    if has_significant_changes:
                        audit_entry = AuditLog(
                            user_id=user_id,
                            action_type='UPDATE',
                            model_name=obj.__class__.__name__,
                            record_id=obj.id,
                            old_values=json.dumps(old_values_dict, default=str),
                            new_values=json.dumps(new_values_dict, default=str)
                        )
                        session.add(audit_entry)
                except Exception as e:
                    app_logger.error(f"Error auditing update for {obj.__class__.__name__} id {getattr(obj, 'id', 'N/A')}: {e}", exc_info=True)
                    pass


        # Auditoría de objetos eliminados (DELETE)
        for obj in session.deleted:
            if isinstance(obj, db.Model) and obj.__class__.__name__ != 'AuditLog':
                audit_entry = AuditLog(
                    user_id=user_id,
                    action_type='DELETE',
                    model_name=obj.__class__.__name__,
                    record_id=obj.id,
                    old_values=json.dumps(_model_to_dict(obj), default=str) 
                )
                session.add(audit_entry)
                
    # ----------------------------------------------------
    # Importa y registra los Blueprints
    # ----------------------------------------------------
    from routes.auth import auth as auth_bp 
    app.register_blueprint(auth_bp, url_prefix='/auth')

    from routes.companies import companies as companies_bp 
    app.register_blueprint(companies_bp, url_prefix='/companies')

    from routes.users import users as users_bp 
    app.register_blueprint(users_bp, url_prefix='/users')

    from routes.config import config_bp 
    app.register_blueprint(config_bp, url_prefix='/config')

    from routes.reports import reports_bp 
    app.register_blueprint(reports_bp, url_prefix='/reports')
    
    from routes.production import production_bp 
    app.register_blueprint(production_bp, url_prefix='/production')

    from routes.audit import audit_bp 
    app.register_blueprint(audit_bp, url_prefix='/audit')

    from routes.solid_waste import solid_waste_bp 
    app.register_blueprint(solid_waste_bp, url_prefix='/solid_waste')

    from routes.quality_control import quality_control_bp
    app.register_blueprint(quality_control_bp, url_prefix='/quality_control')
    
    from routes.plants import plants_bp 
    app.register_blueprint(plants_bp, url_prefix='/plants')

   
    from routes.weather import weather_bp
    app.register_blueprint(weather_bp, url_prefix='/weather')

    @app.route('/')
    def index():
        from flask_login import current_user
        if current_user.is_authenticated:
            if current_user.role == 'admin' or current_user.role == 'superuser':
                return redirect(url_for('reports.dashboard')) 
            else: 
                return redirect(url_for('reports.overview_report'))
        return redirect(url_for('auth.login')) 

    @app.errorhandler(404)
    def not_found_error(error):
        return render_template('errors/404.html'), 404

    @app.errorhandler(403) 
    def forbidden_error(error):
        flash('No tienes permiso para acceder a esta página.', 'danger') 
        return render_template('errors/403.html'), 403

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback() 
        app_logger.error(f"Internal Server Error: {error}", exc_info=True) 
        flash('Ocurrió un error inesperado en el servidor. Hemos sido notificados. Por favor, inténtalo de nuevo más tarde.', 'danger') 
        return render_template('errors/500.html'), 500

    return app

if __name__ == '__main__':
    if 'SECRET_KEY' not in os.environ:
        os.environ['SECRET_KEY'] = 'una_clave_secreta_muy_fuerte_para_desarrollo_local_12345'
        print("Advertencia: SECRET_KEY no definida en el entorno. Usando una clave por defecto para desarrollo.")

    app = create_app()
    app.run(debug=True)