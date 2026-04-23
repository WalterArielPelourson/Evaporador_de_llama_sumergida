# D:\Documents\Desktop\App_Trat_residuos\routes\companies.py

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from extensions import db
from models import Company # Importa el modelo Company desde models.py
from forms import CompanyForm
from functools import wraps 
# Los decoradores admin_required y superuser_required ya están definidos en este archivo.

companies = Blueprint('companies', __name__)

# Decorador para requerir rol de administrador o superusuario
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Permite 'superuser' Y 'admin'
        if not current_user.is_authenticated or (current_user.role != 'admin' and current_user.role != 'superuser'):
            flash('No tienes permiso de administrador para acceder a esta página.', 'danger')
            return redirect(url_for('auth.login')) # O a una página de error 403
        return f(*args, **kwargs)
    return decorated_function

# Decorador: Solo para Superusuarios
def superuser_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'superuser':
            flash('Solo los Super Usuarios tienen permiso para acceder a esta página.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function


@companies.route('/')
@login_required
@admin_required # admin_required ahora permite tanto admin como superuser
def list_companies():
    query = db.session.query(Company)
    
    # MODIFICACIÓN: Filtrar empresas por company_id si no es superuser
    if current_user.role != 'superuser':
        query = query.filter(Company.id == current_user.company_id)
        
    companies_list = query.order_by(Company.social_reason).all()
    return render_template('companies/list.html', title='Gestión de Empresas', companies=companies_list)

@companies.route('/new', methods=['GET', 'POST'])
@login_required
@superuser_required # Solo el superusuario puede crear nuevas empresas
def new_company():
    form = CompanyForm()
    if form.validate_on_submit():
        company = Company(social_reason=form.social_reason.data,
                          address=form.address.data,
                          city=form.city.data,
                          province=form.province.data,
                          country=form.country.data,
                          is_active=form.is_active.data)
        db.session.add(company)
        db.session.commit()
        flash(f'Empresa "{company.social_reason}" creada exitosamente!', 'success')
        return redirect(url_for('companies.list_companies'))
    return render_template('companies/form.html', title='Nueva Empresa', form=form, is_edit=False)

@companies.route('/edit/<int:company_id>', methods=['GET', 'POST'])
@login_required
@admin_required # admin_required ahora permite tanto admin como superuser
def edit_company(company_id):
    company = db.session.query(Company).get_or_404(company_id)

    # MODIFICACIÓN: Restringir edición de empresas a la propia empresa si no es superuser
    if current_user.role != 'superuser' and current_user.company_id != company.id:
        flash('No tienes permiso para editar esta empresa.', 'danger')
        return redirect(url_for('companies.list_companies'))

    form = CompanyForm(obj=company)
    if form.validate_on_submit():
        company.social_reason = form.social_reason.data
        company.address = form.address.data
        company.city = form.city.data
        company.province = form.province.data
        company.country = form.country.data
        company.is_active = form.is_active.data
        db.session.commit()
        flash(f'Empresa "{company.social_reason}" actualizada exitosamente!', 'success')
        return redirect(url_for('companies.list_companies'))
    return render_template('companies/form.html', title='Editar Empresa', form=form, is_edit=True)

@companies.route('/toggle_status/<int:company_id>')
@login_required
@admin_required # admin_required ahora permite tanto admin como superuser
def toggle_company_status(company_id):
    company = db.session.query(Company).get_or_404(company_id)

    # MODIFICACIÓN: Restringir toggle de estado a la propia empresa si no es superuser
    if current_user.role != 'superuser' and current_user.company_id != company.id:
        flash('No tienes permiso para cambiar el estado de esta empresa.', 'danger')
        return redirect(url_for('companies.list_companies'))

    company.is_active = not company.is_active
    db.session.commit()
    status = "activada" if company.is_active else "inactivada"
    flash(f'Empresa "{company.social_reason}" ha sido {status}.', 'info')
    return redirect(url_for('companies.list_companies'))

@companies.route('/delete/<int:company_id>', methods=['POST']) # Usar POST para eliminar por seguridad
@login_required
@superuser_required # Solo el superusuario puede eliminar empresas
def delete_company(company_id):
    company = db.session.query(Company).get_or_404(company_id)
    # Aquí puedes añadir lógica para verificar si hay usuarios asociados
    # Si hay usuarios, podrías pedir confirmación extra o inactivarla en lugar de borrarla
    db.session.delete(company)
    db.session.commit()
    flash(f'Empresa "{company.social_reason}" eliminada exitosamente.', 'success')
    return redirect(url_for('companies.list_companies'))