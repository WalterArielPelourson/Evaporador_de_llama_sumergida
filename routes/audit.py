# D:\Documents\Desktop\App_Trat_residuos\routes\audit.py

from flask import Blueprint, render_template, request, url_for
from flask_login import login_required, current_user
from extensions import db
from models import AuditLog, User # Importa AuditLog y User para las relaciones
from forms import AuditFilterForm # Importa el formulario de filtro
from .companies import admin_required # Importamos el decorador admin_required (que ya incluye superuser)
from datetime import datetime, time
from sqlalchemy import distinct # Necesario para obtener valores distintos

audit_bp = Blueprint('audit', __name__)

@audit_bp.route('/logs')
@login_required
@admin_required # Este decorador ahora permite tanto 'admin' como 'superuser'
def view_audit_logs():
    # Obtener todos los nombres de modelos únicos de los logs existentes
    # MODIFICACIÓN: Filtrar los nombres de modelos por empresa si no es superuser
    query_distinct_models = db.session.query(distinct(AuditLog.model_name))
    if current_user.role != 'superuser':
        query_distinct_models = query_distinct_models.filter(AuditLog.user_id.in_(
            db.session.query(User.id).filter(User.company_id == current_user.company_id)
        ))
    distinct_model_names = [r[0] for r in query_distinct_models.all()]

    # Instancia el formulario con los argumentos de la URL para rellenar los filtros
    # y pasa las opciones dinámicas para model_name
    form = AuditFilterForm(request.args, model_choices=distinct_model_names) 

    page = request.args.get('page', 1, type=int)
    per_page = 20 # Número de registros por página

    query = db.session.query(AuditLog).options(db.joinedload(AuditLog.user))

    # MODIFICACIÓN: Aplicar el filtro principal de company_id si no es superuser
    if current_user.role != 'superuser':
        query = query.filter(AuditLog.user_id.in_(
            db.session.query(User.id).filter(User.company_id == current_user.company_id)
        ))

    # Aplicar filtros adicionales
    if form.start_date.data:
        query = query.filter(AuditLog.timestamp >= datetime.combine(form.start_date.data, time.min))
    if form.end_date.data:
        query = query.filter(AuditLog.timestamp <= datetime.combine(form.end_date.data, time.max))
    if form.action_type.data:
        query = query.filter(AuditLog.action_type == form.action_type.data)
    
    if form.model_name.data:
        query = query.filter(AuditLog.model_name == form.model_name.data)

    # MODIFICACIÓN: Filtrar por user_id, pero solo si ese usuario pertenece a la misma empresa
    if form.user_id.data and form.user_id.data != 0:
        if current_user.role != 'superuser':
            # Si no es superuser, asegúrate de que el user_id filtrado sea de su empresa
            target_user = db.session.query(User).filter_by(id=form.user_id.data, company_id=current_user.company_id).first()
            if target_user:
                query = query.filter(AuditLog.user_id == form.user_id.data)
            else:
                # Si el admin intenta filtrar por un usuario de otra empresa, no muestra nada
                query = query.filter(db.false()) # Filtro que no devuelve resultados
                flash('No tienes permiso para filtrar por usuarios de otras empresas.', 'warning')
        else: # Si es superuser, puede filtrar por cualquier user_id
            query = query.filter(AuditLog.user_id == form.user_id.data)


    # Ordenar por fecha de forma descendente
    query = query.order_by(AuditLog.timestamp.desc())

    # Paginar resultados
    audit_logs = query.paginate(page=page, per_page=per_page, error_out=False)

    return render_template('audit/report.html', 
                           title='Reporte de Auditoría', 
                           audit_logs=audit_logs, 
                           form=form)