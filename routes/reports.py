# D:\Documents\Desktop\App_Trat_residuos\routes\reports.py

import os 
import subprocess 
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, send_file, g 
from flask_login import login_required, current_user
from functools import wraps
from extensions import db
from models import GasPriceHistory, Company, User, DailyProductionData, RemanentConfig, SertecPriceHistory, Plant, QualityControl, SolidWasteData, AtmosphericCondition 
from forms import KilosPerHourReportForm, EvaporatedRemanentReportForm, TreatmentSummaryReportForm, GasPriceTrendReportForm, DatabaseBackupForm, SolidWasteSertecReportForm, AtmosphericOperabilityReportForm
from sqlalchemy.orm import joinedload
from sqlalchemy import func, case, and_, select as sa_select, literal_column # Importar literal_column para el valor por defecto
from datetime import datetime, date, timedelta

import calendar

from utils.decorators import role_required 

reports_bp = Blueprint('reports', __name__)

def viewer_or_admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or (current_user.role not in ['admin', 'viewer', 'superuser']):
            flash('No tienes permiso para acceder a esta página.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function


@reports_bp.route('/dashboard')
@login_required
@role_required(['admin', 'superuser', 'viewer']) 
def dashboard():
    today = date.today()
    g.current_time = datetime.utcnow()

    filter_date_str = request.args.get('filter_date')
    filter_month_str = request.args.get('filter_month')
    filter_week_str = request.args.get('filter_week')
    filter_year_str = request.args.get('filter_year')

    period_filter_clause_production = [DailyProductionData.company_id == current_user.company_id]
    period_filter_clause_quality_control = [QualityControl.company_id == current_user.company_id]
    
    kilos_summary_title = "Kilos Tratados Hoy"
    
    filters_applied = False

    if filter_date_str:
        try:
            filter_date_obj = datetime.strptime(filter_date_str, '%Y-%m-%d').date()
            period_filter_clause_production.append(DailyProductionData.date == filter_date_obj)
            period_filter_clause_quality_control.append(QualityControl.date == filter_date_obj)
            kilos_summary_title = f"Kilos Tratados el {filter_date_obj.strftime('%d/%m/%Y')}"
            filters_applied = True
        except ValueError:
            flash("Formato de fecha inválido.", "warning")
            filter_date_str = None
    
    elif filter_month_str and filter_year_str:
        try:
            filter_month_int = int(filter_month_str)
            filter_year_int = int(filter_year_str)
            if 1 <= filter_month_int <= 12 and 1900 <= filter_year_int <= 2100:
                period_filter_clause_production.append(func.strftime('%m', DailyProductionData.date) == f"{filter_month_int:02d}")
                period_filter_clause_production.append(func.strftime('%Y', DailyProductionData.date) == str(filter_year_int))
                period_filter_clause_quality_control.append(func.strftime('%m', QualityControl.date) == f"{filter_month_int:02d}")
                period_filter_clause_quality_control.append(func.strftime('%Y', QualityControl.date) == str(filter_year_int))
                kilos_summary_title = f"Kilos Tratados en {calendar.month_name[filter_month_int]} {filter_year_int}"
                filters_applied = True
            else:
                flash("Mes o año inválido.", "warning")
        except ValueError:
            flash("Mes o año inválida.", "warning")
            
    elif filter_week_str and filter_year_str:
        try:
            filter_week_int = int(filter_week_str)
            filter_year_int = int(filter_year_str)
            period_filter_clause_production.append(func.strftime('%W', DailyProductionData.date) == f"{filter_week_int:02d}")
            period_filter_clause_production.append(func.strftime('%Y', DailyProductionData.date) == str(filter_year_int))
            period_filter_clause_quality_control.append(func.strftime('%W', QualityControl.date) == f"{filter_week_int:02d}")
            period_filter_clause_quality_control.append(func.strftime('%Y', QualityControl.date) == str(filter_year_int))
            kilos_summary_title = f"Kilos Tratados en Semana {filter_week_int} de {filter_year_int}"
            filters_applied = True
        except ValueError:
            flash("Semana o año inválido.", "warning")

    elif filter_year_str:
        try:
            filter_year_int = int(filter_year_str)
            if 1900 <= filter_year_int <= 2100:
                period_filter_clause_production.append(func.strftime('%Y', DailyProductionData.date) == str(filter_year_int))
                period_filter_clause_quality_control.append(func.strftime('%Y', QualityControl.date) == str(filter_year_int))
                kilos_summary_title = f"Kilos Tratados en {filter_year_int}"
                filters_applied = True
            else:
                flash("Año inválido.", "warning")
        except ValueError:
            flash("Año inválido.", "warning")
    
    total_production_entries = db.session.query(DailyProductionData).filter(and_(*period_filter_clause_production)).count()
    
    kilos_summary_query = db.session.query(func.sum(DailyProductionData.total_weight_kg))
    if filters_applied:
        kilos_summary_query = kilos_summary_query.filter(and_(*period_filter_clause_production))
    else:
        kilos_summary_query = kilos_summary_query.filter(and_(*period_filter_clause_production, DailyProductionData.date == today))
        
    kilos_summary_result = kilos_summary_query.scalar()
    kilos_summary_value = float(kilos_summary_result) if kilos_summary_result else 0.0

    latest_production_query = db.session.query(DailyProductionData).options(
        joinedload(DailyProductionData.material_rel),
        joinedload(DailyProductionData.plant_rel), 
        joinedload(DailyProductionData.user_rel)
    ).filter(
        and_(*period_filter_clause_production)
    ).order_by(DailyProductionData.date.desc(), DailyProductionData.created_at.desc()).limit(5)
    latest_production = latest_production_query.all()

    latest_quality_controls_query = db.session.query(QualityControl).options(
        joinedload(QualityControl.user)
    ).filter(
        and_(*period_filter_clause_quality_control)
    ).order_by(QualityControl.date.desc(), QualityControl.created_at.desc()).limit(5)
    latest_quality_controls = latest_quality_controls_query.all()

    chart_labels = []
    chart_values = []
    group_by_columns = []
    order_by_columns = []
    chart_period_type = 'day'

    final_chart_query = db.session.query(
        DailyProductionData.date, 
        func.sum(DailyProductionData.total_weight_kg).label('total_kilos')
    ).filter(
        and_(*period_filter_clause_production)
    )

    if not filters_applied:
        week_ago = today - timedelta(days=7)
        final_chart_query = final_chart_query.filter(
            DailyProductionData.date >= week_ago,
            DailyProductionData.date <= today
        )
        group_by_columns = [DailyProductionData.date]
        order_by_columns = [DailyProductionData.date]
        chart_period_type = 'day'
    elif filter_date_str:
        group_by_columns = [DailyProductionData.date]
        order_by_columns = [DailyProductionData.date]
        chart_period_type = 'day'
    elif filter_month_str and filter_year_str:
        group_by_columns = [DailyProductionData.date]
        order_by_columns = [DailyProductionData.date]
        chart_period_type = 'day_of_month'
    elif filter_week_str and filter_year_str:
        group_by_columns = [DailyProductionData.date]
        order_by_columns = [DailyProductionData.date]
        chart_period_type = 'day_of_week'
    elif filter_year_str:
        final_chart_query = db.session.query(
            func.strftime('%m', DailyProductionData.date).label('month_num_str'), 
            func.sum(DailyProductionData.total_weight_kg).label('total_kilos')
        ).filter(
            and_(*period_filter_clause_production)
        )
        group_by_columns = [func.strftime('%m', DailyProductionData.date)]
        order_by_columns = [func.strftime('%m', DailyProductionData.date)]
        chart_period_type = 'month_of_year'

    chart_results = final_chart_query.group_by(*group_by_columns).order_by(*order_by_columns).all()

    if chart_period_type == 'day':
        chart_labels = [d.strftime('%d/%m/%Y') for d, k in chart_results]
        chart_values = [float(k) if k is not None else 0.0 for d, k in chart_results]
    
    elif chart_period_type == 'day_of_month':
        if filter_month_str and filter_year_str:
            filter_month_int = int(filter_month_str)
            filter_year_int = int(filter_year_str)
            num_days = calendar.monthrange(filter_year_int, filter_month_int)[1]
            
            data_map = {entry.strftime('%Y-%m-%d'): (float(k) if k is not None else 0.0) for entry, k in chart_results}
            
            for day in range(1, num_days + 1):
                current_date = date(filter_year_int, filter_month_int, day)
                label = current_date.strftime('%d/%m')
                value = data_map.get(current_date.strftime('%Y-%m-%d'), 0.0)
                chart_labels.append(label)
                chart_values.append(value)
    
    elif chart_period_type == 'day_of_week':
        chart_labels = [d.strftime('%a %d/%m') for d, k in chart_results]
        chart_values = [float(k) if k is not None else 0.0 for d, k in chart_results]

    elif chart_period_type == 'month_of_year':
        if filter_year_str:
            data_map = {int(month_str): (float(k) if k is not None else 0.0) for month_str, k in chart_results}
            
            for month_num in range(1, 13):
                label = calendar.month_abbr[month_num]
                value = data_map.get(month_num, 0.0)
                chart_labels.append(label)
                chart_values.append(value)

    months_dict = {
        1: 'Enero', 2: 'Febrero', 3: 'Marzo', 4: 'Abril',
        5: 'Mayo', 6: 'Junio', 7: 'Julio', 8: 'Agosto',
        9: 'Septiembre', 10: 'Octubre', 11: 'Noviembre', 12: 'Diciembre'
    }

    current_year_for_dropdown = date.today().year
    min_year_query = db.session.query(func.min(func.strftime('%Y', DailyProductionData.date))).filter(
        DailyProductionData.company_id == current_user.company_id,
        DailyProductionData.date.isnot(None)
    ).scalar()
    
    start_year_for_dropdown = int(min_year_query) if min_year_query else current_year_for_dropdown - 5 
    years_list = list(range(start_year_for_dropdown, current_year_for_dropdown + 1))
    years_list.sort(reverse=True)

    return render_template('reports/dashboard.html',
                           title='Dashboard Principal',
                           total_entries=total_production_entries,
                           kilos_today=kilos_summary_value,
                           kilos_today_title=kilos_summary_title,
                           latest_production=latest_production,
                           latest_quality_controls=latest_quality_controls,
                           chart_labels=chart_labels,
                           chart_values=chart_values,
                           months=months_dict,
                           years=years_list)


@reports_bp.route('/', endpoint='reports_root') 
@reports_bp.route('/overview', methods=['GET', 'POST'], endpoint='overview_report') 
@login_required
@viewer_or_admin_required 
def overview_report():
    if request.path == url_for('reports.reports_root'): 
        return redirect(url_for('reports.overview_report'))

    # Obtener el último precio de gas efectivo (para el display de "precio actual")
    current_gas_price_query = sa_select(GasPriceHistory).options(joinedload(GasPriceHistory.user)) 
    
    if current_user.role != 'superuser':
        current_gas_price_query = current_gas_price_query.join(User).filter(User.company_id == current_user.company_id)
    
    current_gas_price_obj = db.session.execute(
        current_gas_price_query
        .order_by(GasPriceHistory.effective_date.desc(), GasPriceHistory.id.desc()) 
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
    
    latest_gas_price_value = float(current_gas_price_obj.value_usd_per_m3) if current_gas_price_obj and current_gas_price_obj.value_usd_per_m3 is not None else 0.0

    gas_price_form = GasPriceTrendReportForm(request.args) 
    
    chart_data = []
    
    if gas_price_form.validate():
        
        gas_prices_by_period = {}
        query_gas_base = db.session.query(
            func.strftime('%Y-%m', GasPriceHistory.effective_date).label('period'),
            func.avg(GasPriceHistory.value_usd_per_m3).label('avg_price')
        ).filter(GasPriceHistory.effective_date.isnot(None))

        query_gas = query_gas_base
        if current_user.role != 'superuser':
            query_gas = query_gas.join(User).filter(User.company_id == current_user.company_id)


        if gas_price_form.start_date.data:
            query_gas = query_gas.filter(GasPriceHistory.effective_date >= gas_price_form.start_date.data)
        if gas_price_form.end_date.data:
            query_gas = query_gas.filter(GasPriceHistory.effective_date <= gas_price_form.end_date.data)

        if gas_price_form.group_by.data == 'month':
            query_gas = query_gas.group_by('period').order_by('period').all()
            for entry in query_gas:
                gas_prices_by_period[entry.period] = float(entry.avg_price) if entry.avg_price is not None else 0.0
        elif gas_price_form.group_by.data == 'year':
            query_gas = db.session.query(
                func.strftime('%Y', GasPriceHistory.effective_date).label('period'),
                func.avg(GasPriceHistory.value_usd_per_m3).label('avg_price')
            ).filter(GasPriceHistory.effective_date.isnot(None))

            if current_user.role != 'superuser':
                query_gas = query_gas.join(User).filter(User.company_id == current_user.company_id)


            if gas_price_form.start_date.data:
                query_gas = query_gas.filter(GasPriceHistory.effective_date >= gas_price_form.start_date.data)
            if gas_price_form.end_date.data:
                query_gas = query_gas.filter(GasPriceHistory.effective_date <= gas_price_form.end_date.data)

            query_gas = query_gas.group_by('period').order_by('period').all()
            for entry in query_gas:
                gas_prices_by_period[entry.period] = float(entry.avg_price) if entry.avg_price is not None else 0.0
        
        gas_consumption_by_period = {}
        if gas_price_form.show_consumption.data:
            query_consumption = db.session.query(
                func.strftime('%Y-%m', DailyProductionData.date).label('period'),
                func.sum(DailyProductionData.meter_difference_m3).label('total_consumption')
            ).filter(DailyProductionData.company_id == current_user.company_id, DailyProductionData.date.isnot(None))

            if gas_price_form.start_date.data:
                query_consumption = query_consumption.filter(DailyProductionData.date >= gas_price_form.start_date.data)
            if gas_price_form.end_date.data:
                query_consumption = query_consumption.filter(DailyProductionData.date <= gas_price_form.end_date.data)

            if gas_price_form.group_by.data == 'month':
                query_consumption = query_consumption.group_by('period').order_by('period').all()
            elif gas_price_form.group_by.data == 'year':
                query_consumption = query_consumption.group_by(func.strftime('%Y', DailyProductionData.date)).order_by(func.strftime('%Y', DailyProductionData.date)).all()
                
            for entry in query_consumption:
                gas_consumption_by_period[entry.period] = float(entry.total_consumption) if entry.total_consumption is not None else 0.0

        all_periods = sorted(list(set(list(gas_prices_by_period.keys()) + list(gas_consumption_by_period.keys()))))
        
        for period_key in all_periods:
            label = period_key

            if gas_price_form.group_by.data == 'month':
                try:
                    label = datetime.strptime(period_key, '%Y-%m').strftime('%B %Y')
                except ValueError:
                    pass
            
            chart_data.append({
                'label': label,
                'avg_price': gas_prices_by_period.get(period_key, 0.0),
                'total_consumption': gas_consumption_by_period.get(period_key, 0.0) if gas_price_form.show_consumption.data else None
            })

    user_company_data = None
    if current_user.is_authenticated and current_user.company:
        user_company_data = {
            'social_reason': current_user.company.social_reason,
            'address': current_user.company.address,
            'city': current_user.company.city,
            'province': current_user.company.province,
            'country': current_user.company.country,
        }

    backup_form = DatabaseBackupForm()

    return render_template('reports/overview.html', 
                           title='Reporte General', 
                           current_gas_price=current_gas_price,
                           user_company=user_company_data,
                           gas_price_form=gas_price_form,
                           gas_price_chart_data=chart_data,
                           backup_form=backup_form) 


@reports_bp.route('/backup_database', methods=['POST'])
@login_required
@role_required(['superuser']) 
def backup_database():
    form = DatabaseBackupForm()
    if form.validate_on_submit():
        try:
            db_uri = current_app.config['SQLALCHEMY_DATABASE_URI']
            if not db_uri.startswith('sqlite:///'):
                flash("Error: Esta función de backup solo soporta SQLite directamente en este momento.", 'danger')
                current_app.logger.error(f"Backup Error: Unsupported database URI for direct file copy: {db_uri}")
                return redirect(url_for('reports.overview_report'))

            db_relative_path = os.path.join('instance', 'site.db') 
            db_path = os.path.join(current_app.root_path, db_relative_path)

            if not os.path.exists(db_path):
                db_path_from_uri = db_uri.replace('sqlite:///', '')
                if os.path.isabs(db_path_from_uri) and os.path.exists(db_path_from_uri):
                    db_path = db_path_from_uri
                else:
                    flash(f"Error: El archivo de la base de datos no se encontró en {db_path} ni en {db_path_from_uri}", 'danger')
                    current_app.logger.error(f"Backup Error: Database file not found at {db_path} nor {db_path_from_uri}")
                    return redirect(url_for('reports.overview_report'))

            backup_folder = os.path.join(current_app.root_path, 'backups')
            os.makedirs(backup_folder, exist_ok=True) 

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_filename = f"site_db_backup_{timestamp}.sqlite"
            backup_filepath = os.path.join(backup_folder, backup_filename)

            subprocess.run(['cp', db_path, backup_filepath], check=True)

            flash(f"Backup de la base de datos generado exitosamente: {backup_filename}", 'success')
            current_app.logger.info(f"Database backup created: {backup_filepath} by user {current_user.id}")

            return send_file(backup_filepath, as_attachment=True, download_name=backup_filename)

        except subprocess.CalledProcessError as e:
            flash(f"Error al ejecutar el comando de backup: {e}", 'danger')
            current_app.logger.error(f"Backup subprocess error: {e}", exc_info=True)
        except Exception as e:
            flash(f"Ocurrió un error inesperado al generar el backup: {str(e)}", 'danger')
            current_app.logger.error(f"Unexpected error during database backup: {e}", exc_info=True)

    flash("Error al procesar la solicitud de backup. Inténtalo de nuevo.", 'danger')
    return redirect(url_for('reports.overview_report'))

# ----------------------------------------------------
# REPORTE: Kilos Tratados por Hora
# ----------------------------------------------------
@reports_bp.route('/kilos_per_hour', methods=['GET', 'POST'])
@login_required
@viewer_or_admin_required
def kilos_per_hour_report():
    form = KilosPerHourReportForm(request.args)

    report_data = []
    chart_labels = []
    chart_net_kilos = [] 
    chart_hours = []
    
    summary_net_kilos = 0.0      
    summary_applied_remanent = 0.0 
    summary_total_kilos_con_remanente = 0.0 
    summary_total_hours = 0.0
    summary_kilos_per_hour = 0.0

    # Definir la subconsulta para obtener el remanente efectivo
    effective_remanent_sq = sa_select(RemanentConfig.default_remanent_weight_kg).filter(
        RemanentConfig.effective_date <= DailyProductionData.date 
    ).order_by(RemanentConfig.effective_date.desc(), RemanentConfig.id.desc()).limit(1).scalar_subquery() 


    if form.validate():
        query = db.session.query(
            func.sum(DailyProductionData.net_weight_ibc_kg).label('sum_net_kilos'),
            func.sum(case(
                (DailyProductionData.apply_remanent == True, effective_remanent_sq),
                else_=0
            )).label('sum_applied_remanent'),
            func.sum(DailyProductionData.working_hours).label('total_hours')
        ).filter(DailyProductionData.company_id == current_user.company_id)

        if form.start_date.data:
            query = query.filter(DailyProductionData.date >= form.start_date.data)
        if form.end_date.data:
            query = query.filter(DailyProductionData.date <= form.end_date.data)
        
        if form.year.data:
            query = query.filter(func.strftime('%Y', DailyProductionData.date) == str(form.year.data))
        if form.week_number.data:
            query = query.filter(func.strftime('%W', DailyProductionData.date) == f"{form.week_number.data:02d}")
        
        if form.user_id.data and form.user_id.data != 0:
            query = query.filter(DailyProductionData.user_id == form.user_id.data)
        
        group_by_criteria = []
        
        if form.group_by.data == 'day':
            group_by_criteria = [DailyProductionData.date]
            query = query.add_columns(DailyProductionData.date.label('group_label_day'))
        elif form.group_by.data == 'week':
            group_by_criteria = [func.strftime('%Y', DailyProductionData.date), func.strftime('%W', DailyProductionData.date)]
            query = query.add_columns(
                func.strftime('%Y', DailyProductionData.date).label('group_year'),
                func.strftime('%W', DailyProductionData.date).label('group_week')
            )
        elif form.group_by.data == 'month':
            group_by_criteria = [func.strftime('%Y', DailyProductionData.date), func.strftime('%m', DailyProductionData.date)]
            query = query.add_columns(
                func.strftime('%Y', DailyProductionData.date).label('group_year'),
                func.strftime('%m', DailyProductionData.date).label('group_month')
            )
        elif form.group_by.data == 'year':
            group_by_criteria = [func.strftime('%Y', DailyProductionData.date)]
            query = query.add_columns(func.strftime('%Y', DailyProductionData.date).label('group_year'))

        query = query.group_by(*group_by_criteria).order_by(*group_by_criteria)

        results = query.all()

        for res in results:
            net_kilos_val = float(res.sum_net_kilos) if res.sum_net_kilos is not None else 0.0
            applied_remanent_val = float(res.sum_applied_remanent) if res.sum_applied_remanent is not None else 0.0
            total_hours_val = float(res.total_hours) if res.total_hours is not None else 0.0

            label = ""
            if form.group_by.data == 'day':
                date_obj = res.group_label_day
                if isinstance(date_obj, str):
                    date_obj = datetime.strptime(date_obj, '%Y-%m-%d').date()
                label = date_obj.strftime('%d/%m/%Y') if date_obj else 'N/A'
            elif form.group_by.data == 'week':
                year = int(res.group_year)
                week_num = int(res.group_week)
                label = f"Semana {week_num:02d} - {year}"
            elif form.group_by.data == 'month':
                year = int(res.group_year)
                month = int(res.group_month)
                label = datetime(year, month, 1).strftime('%B %Y')
            elif form.group_by.data == 'year':
                year = int(res.group_year)
                label = str(year)
            
            chart_labels.append(label)
            chart_net_kilos.append(net_kilos_val) 
            chart_hours.append(total_hours_val)

            summary_net_kilos += net_kilos_val
            summary_applied_remanent += applied_remanent_val
            summary_total_hours += total_hours_val
        
        summary_total_kilos_con_remanente = summary_net_kilos + summary_applied_remanent

        if summary_total_hours > 0:
            summary_kilos_per_hour = summary_net_kilos / summary_total_hours 
        else:
            summary_kilos_per_hour = 0.0

        report_data = []
        for res in results:
            net_kilos_val = float(res.sum_net_kilos) if res.sum_net_kilos is not None else 0.0
            applied_remanent_val = float(res.sum_applied_remanent) if res.sum_applied_remanent is not None else 0.0
            total_hours_val = float(res.total_hours) if res.total_hours is not None else 0.0
            total_kilos_con_remanente_val = net_kilos_val + applied_remanent_val

            label = ""
            if form.group_by.data == 'day':
                date_obj = res.group_label_day
                if isinstance(date_obj, str):
                    date_obj = datetime.strptime(date_obj, '%Y-%m-%d').date()
                label = date_obj.strftime('%d/%m/%Y') if date_obj else 'N/A'
            elif form.group_by.data == 'week':
                year = int(res.group_year)
                week_num = int(res.group_week)
                label = f"Semana {week_num:02d} - {year}"
            elif form.group_by.data == 'month':
                year = int(res.group_year)
                month = int(res.group_month)
                label = datetime(year, month, 1).strftime('%B %Y')
            elif form.group_by.data == 'year':
                year = int(res.group_year)
                label = str(year)
            
            report_data.append({
                'label': label, 
                'net_kilos': net_kilos_val, 
                'remanent_kilos': applied_remanent_val,
                'total_kilos_con_remanente': total_kilos_con_remanente_val,
                'total_hours': total_hours_val, 
                'kilos_per_hour': (net_kilos_val / total_hours_val if total_hours_val > 0 else 0)
            })


    return render_template('reports/kilos_per_hour.html',
                           title='Reporte: Kilos Tratados por Hora',
                           form=form,
                           report_data=report_data,
                           chart_labels=chart_labels,
                           chart_net_kilos=chart_net_kilos, 
                           chart_hours=chart_hours,
                           summary_net_kilos=summary_net_kilos, 
                           summary_applied_remanent=summary_applied_remanent, 
                           summary_total_kilos_con_remanente=summary_total_kilos_con_remanente,
                           summary_total_hours=summary_total_hours,
                           summary_kilos_per_hour=summary_kilos_per_hour)


# ----------------------------------------------------
# REPORTE: Porcentaje de Evaporado y Remanente
# ----------------------------------------------------
@reports_bp.route('/evaporated_remanent_percentage', methods=['GET', 'POST'])
@login_required
@viewer_or_admin_required
def evaporated_remanent_percentage_report():
    form = EvaporatedRemanentReportForm(request.args)
    
    total_net_ibc_kg = 0.0
    total_remanent_kg = 0.0
    percentage_net_ibc = 0.0
    percentage_remanent = 0.0

    # NEW: Subconsulta para obtener el default_remanent_weight_kg efectivo para cada fecha
    effective_remanent_sq = sa_select(RemanentConfig.default_remanent_weight_kg).filter(
        RemanentConfig.effective_date <= DailyProductionData.date
    ).order_by(RemanentConfig.effective_date.desc(), RemanentConfig.id.desc()).limit(1).scalar_subquery() 

    if form.validate():
        query = db.session.query(
            func.sum(DailyProductionData.net_weight_ibc_kg).label('sum_net_ibc'),
            func.sum(case(
                (DailyProductionData.apply_remanent == True, effective_remanent_sq),
                else_=0
            )).label('sum_remanent_from_entries')
        ).filter(DailyProductionData.company_id == current_user.company_id)

        if form.start_date.data:
            query = query.filter(DailyProductionData.date >= form.start_date.data)
        if form.end_date.data:
            query = query.filter(DailyProductionData.date <= form.end_date.data)
        
        if form.year.data:
            query = query.filter(func.strftime('%Y', DailyProductionData.date) == str(form.year.data))
        if form.week_number.data:
            query = query.filter(func.strftime('%W', DailyProductionData.date) == f"{form.week_number.data:02d}")
        
        if form.user_id.data and form.user_id.data != 0:
            query = query.filter(DailyProductionData.user_id == form.user_id.data)
        
        result = query.first()

        if result:
            total_net_ibc_kg = float(result.sum_net_ibc) if result.sum_net_ibc is not None else 0.0
            total_remanent_kg = float(result.sum_remanent_from_entries) if result.sum_remanent_from_entries is not None else 0.0
            
            total_weight_sum = total_net_ibc_kg + total_remanent_kg
            
            if total_weight_sum > 0:
                percentage_net_ibc = (total_net_ibc_kg / total_weight_sum) * 100
                percentage_remanent = (total_remanent_kg / total_weight_sum) * 100

    return render_template('reports/evaporated_remanent_percentage.html',
                           title='Reporte: % Evaporado y Remanente',
                           form=form,
                           total_net_ibc_kg=total_net_ibc_kg,
                           total_remanent_kg=total_remanent_kg,
                           percentage_net_ibc=percentage_net_ibc,
                           percentage_remanent=percentage_remanent)


# ----------------------------------------------------
# REPORTE: Resumen de Tratamiento (MODIFICADO para Plant)
# ----------------------------------------------------
@reports_bp.route('/treatment_summary', methods=['GET', 'POST'])
@login_required
@viewer_or_admin_required
def treatment_summary_report():
    form = TreatmentSummaryReportForm(request.args)

    summary_data = {
        'total_working_hours': 0.0,
        'sum_net_weight_ibc_kg': 0.0,
        'sum_meter_difference_m3': 0.0,
        'kilos_per_hour': 0.0,
        'm3_gas_per_kilo_treated': 0.0,
        'costo_gas_consumido_usd': 0.0,
        'usd_per_kilo_treated': 0.0 
    }
    
    current_gas_price_query = sa_select(GasPriceHistory).options(joinedload(GasPriceHistory.user)) 
    
    if current_user.role != 'superuser':
        current_gas_price_query = current_gas_price_query.join(User).filter(User.company_id == current_user.company_id)
    
    current_gas_price_obj = db.session.execute(
        current_gas_price_query
        .order_by(GasPriceHistory.effective_date.desc(), GasPriceHistory.id.desc()) 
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
    
    latest_gas_price_value = float(current_gas_price_obj.value_usd_per_m3) if current_gas_price_obj and current_gas_price_obj.value_usd_per_m3 is not None else 0.0

    gas_price_form = GasPriceTrendReportForm(request.args) 

    # NEW: Subconsulta para obtener el precio de gas efectivo para cada fecha de DailyProductionData
    effective_gas_price_sq_base = sa_select(GasPriceHistory.value_usd_per_m3).join(User)
    
    if current_user.role != 'superuser':
        effective_gas_price_sq_base = effective_gas_price_sq_base.filter(User.company_id == current_user.company_id)
    
    effective_gas_price_sq = effective_gas_price_sq_base.filter(
        GasPriceHistory.effective_date <= DailyProductionData.date 
    ).order_by(GasPriceHistory.effective_date.desc(), GasPriceHistory.id.desc()).limit(1).scalar_subquery()

    # NEW: Subconsulta para obtener el precio de Sertec efectivo para cada fecha de DailyProductionData
    effective_sertec_price_sq_base = sa_select(SertecPriceHistory.value_usd_per_kg).join(User)
    
    if current_user.role != 'superuser':
        effective_sertec_price_sq_base = effective_sertec_price_sq_base.filter(User.company_id == current_user.company_id)
    
    effective_sertec_price_sq = effective_sertec_price_sq_base.filter( 
        SertecPriceHistory.effective_date <= DailyProductionData.date 
    ).order_by(SertecPriceHistory.effective_date.desc(), SertecPriceHistory.id.desc()).limit(1).scalar_subquery()

    if form.validate():
        query = db.session.query(
            func.sum(DailyProductionData.working_hours).label('total_working_hours'),
            func.sum(DailyProductionData.net_weight_ibc_kg).label('sum_net_weight_ibc_kg'),
            func.sum(DailyProductionData.meter_difference_m3).label('sum_meter_difference_m3'),
            # NEW: Calcular el costo de gas consumido usando el precio efectivo por cada día
            func.sum(DailyProductionData.meter_difference_m3 * effective_gas_price_sq).label('costo_gas_consumido_usd_hist')
            # Si quisieras costo Sertec, añadirías:
            #func.sum(DailyProductionData.total_weight_kg * effective_sertec_price_sq).label('costo_sertec_hist')
        ).filter(DailyProductionData.company_id == current_user.company_id)

        if form.start_date.data:
            query = query.filter(DailyProductionData.date >= form.start_date.data)
        if form.end_date.data:
            query = query.filter(DailyProductionData.date <= form.end_date.data)
        
        if form.year.data:
            query = query.filter(func.strftime('%Y', DailyProductionData.date) == str(form.year.data))
        if form.week_number.data:
            query = query.filter(func.strftime('%W', DailyProductionData.date) == f"{form.week_number.data:02d}")
        
        if form.plant_id.data and form.plant_id.data != 0:
            query = query.filter(DailyProductionData.plant_id == form.plant_id.data)
        
        result = query.first()

        if result:
            summary_data['total_working_hours'] = float(result.total_working_hours) if result.total_working_hours is not None else 0.0
            summary_data['sum_net_weight_ibc_kg'] = float(result.sum_net_weight_ibc_kg) if result.sum_net_weight_ibc_kg is not None else 0.0
            summary_data['sum_meter_difference_m3'] = float(result.sum_meter_difference_m3) if result.sum_meter_difference_m3 is not None else 0.0
            # NEW: Asignar el costo de gas histórico
            summary_data['costo_gas_consumido_usd'] = float(result.costo_gas_consumido_usd_hist) if result.costo_gas_consumido_usd_hist is not None else 0.0

            if summary_data['total_working_hours'] > 0:
                summary_data['kilos_per_hour'] = summary_data['sum_net_weight_ibc_kg'] / summary_data['total_working_hours']
            
            if summary_data['sum_net_weight_ibc_kg'] > 0:
                summary_data['m3_gas_per_kilo_treated'] = summary_data['sum_meter_difference_m3'] / summary_data['sum_net_weight_ibc_kg']

            # El cálculo de costo_gas_consumido_usd ya se hizo en la query
            
            if summary_data['costo_gas_consumido_usd'] > 0 and summary_data['sum_net_weight_ibc_kg'] > 0:
                summary_data['usd_per_kilo_treated'] = summary_data['costo_gas_consumido_usd'] / summary_data['sum_net_weight_ibc_kg']


    return render_template('reports/treatment_summary.html',
                           title='Reporte: Resumen de Tratamiento',
                           form=form,
                           summary_data=summary_data,
                           latest_gas_price_value=latest_gas_price_value)

# ----------------------------------------------------
# NUEVO REPORTE: Kilos de Residuo Sólido por Valor SERTEC
# ----------------------------------------------------
@reports_bp.route('/solid_waste_sertec_report', methods=['GET', 'POST'])
@login_required
@viewer_or_admin_required
def solid_waste_sertec_report():
    form = SolidWasteSertecReportForm(request.args)
    report_data = []
    chart_labels = []
    chart_kilos_solido = []
    chart_valor_usd = []
    
    summary_total_kilos_solido = 0.0
    summary_total_valor_usd = 0.0

    # Subconsulta para obtener el precio de Sertec efectivo para cada fecha de SolidWasteData
    # NEW: Aseguramos que si no hay precio, la subconsulta retorne 0.0
    effective_sertec_price_sq_base = sa_select(SertecPriceHistory.value_usd_per_kg).join(User).filter(
        User.company_id == current_user.company_id # Filtro por compañía del usuario actual
    ).order_by(SertecPriceHistory.effective_date.desc(), SertecPriceHistory.id.desc()).limit(1)

    # Correlacionamos la subconsulta con la fecha de SolidWasteData
    effective_sertec_price_sq = sa_select(
        func.coalesce(effective_sertec_price_sq_base.filter(
            SertecPriceHistory.effective_date <= SolidWasteData.date
        ).scalar_subquery(), 0.0) # Si la subconsulta correlacionada no encuentra nada, usa 0.0
    ).scalar_subquery()
    
    if form.validate():
        query_columns = [
            SolidWasteData.date, 
            func.sum(SolidWasteData.solid_waste_kg).label('total_kilos_solido'),
            func.sum(SolidWasteData.solid_waste_kg * effective_sertec_price_sq).label('total_valor_usd')
        ]
        
        group_by_criteria_select = [] 
        chart_period_type = form.group_by.data 

        if form.group_by.data == 'day':
            group_by_criteria_select = [SolidWasteData.date]
            query_columns.append(SolidWasteData.date.label('group_label_date'))
        elif form.group_by.data == 'week':
            group_by_criteria_select = [func.strftime('%Y', SolidWasteData.date), func.strftime('%W', SolidWasteData.date)]
            query_columns.append(func.strftime('%Y', SolidWasteData.date).label('group_year'))
            query_columns.append(func.strftime('%W', SolidWasteData.date).label('group_week'))
        elif form.group_by.data == 'month':
            group_by_criteria_select = [func.strftime('%Y', SolidWasteData.date), func.strftime('%m', SolidWasteData.date)]
            query_columns.append(func.strftime('%Y', SolidWasteData.date).label('group_year'))
            query_columns.append(func.strftime('%m', SolidWasteData.date).label('group_month'))
        elif form.group_by.data == 'year':
            group_by_criteria_select = [func.strftime('%Y', SolidWasteData.date)]
            query_columns.append(func.strftime('%Y', SolidWasteData.date).label('group_year'))
        
        base_query = sa_select(*query_columns).filter(SolidWasteData.company_id == current_user.company_id)

        if form.start_date.data:
            base_query = base_query.filter(SolidWasteData.date >= form.start_date.data)
        if form.end_date.data:
            base_query = base_query.filter(SolidWasteData.date <= form.end_date.data)
        
        base_query = base_query.group_by(*group_by_criteria_select).order_by(*group_by_criteria_select)

        results = db.session.execute(base_query).all() 

        for res in results:
            kilos_solido_val = float(res.total_kilos_solido) if res.total_kilos_solido is not None else 0.0
            valor_usd_val = float(res.total_valor_usd) if res.total_valor_usd is not None else 0.0

            label = ""
            if chart_period_type == 'day':
                date_obj = res.group_label_date
                if isinstance(date_obj, str): # A veces SQLite devuelve Date como string, lo convertimos.
                    date_obj = datetime.strptime(date_obj, '%Y-%m-%d').date()
                label = date_obj.strftime('%d/%m/%Y') if date_obj else 'N/A'
            elif chart_period_type == 'week':
                year = int(res.group_year)
                week_num = int(res.group_week)
                label = f"Semana {week_num:02d} - {year}"
            elif chart_period_type == 'month':
                year = int(res.group_year)
                month = int(res.group_month)
                label = datetime(year, month, 1).strftime('%B %Y')
            elif chart_period_type == 'year':
                year = int(res.group_year)
                label = str(year)
            
            report_data.append({
                'label': label,
                'kilos_solido': kilos_solido_val,
                'valor_usd': valor_usd_val
            })
            chart_labels.append(label)
            chart_kilos_solido.append(kilos_solido_val)
            chart_valor_usd.append(valor_usd_val)

            summary_total_kilos_solido += kilos_solido_val
            summary_total_valor_usd += valor_usd_val
    
    return render_template('reports/solid_waste_sertec_report.html',
                           title='Reporte: Residuos Sólidos y Valor SERTEC',
                           form=form,
                           report_data=report_data,
                           chart_labels=chart_labels,
                           chart_kilos_solido=chart_kilos_solido,
                           chart_valor_usd=chart_valor_usd,
                           summary_total_kilos_solido=summary_total_kilos_solido,
                           summary_total_valor_usd=summary_total_valor_usd)
    
    
    
    
# Datos atmosfericos

@reports_bp.route('/atmospheric-operability', methods=['GET', 'POST'])
@login_required
def atmospheric_operability_report():
    form = AtmosphericOperabilityReportForm(request.form if request.method == 'POST' else None)
    results = []
    summary = {"operable": 0, "non_operable": 0}

    if request.method == 'POST' and form.validate():
        query = AtmosphericCondition.query.filter_by(company_id=current_user.company_id)
        
        if form.start_date.data:
            query = query.filter(AtmosphericCondition.date >= form.start_date.data)
        if form.end_date.data:
            query = query.filter(AtmosphericCondition.date <= form.end_date.data)
        
        records = query.order_by(AtmosphericCondition.date.desc()).all()

        for r in records:
            # Lógica de validación de operatividad
            issues = []
            if r.temperature > form.max_temp.data: issues.append(f"Temp Alta ({r.temperature}°C)")
            if r.temperature < form.min_temp.data: issues.append(f"Temp Baja ({r.temperature}°C)")
            if r.wind_speed > form.max_wind.data: issues.append(f"Viento Fuerte ({r.wind_speed}km/h)")
            if r.humidity > form.max_humidity.data: issues.append(f"Humedad Alta ({r.humidity}%)")
            if r.precipitation > form.max_precip.data: issues.append(f"Lluvia Excesiva ({r.precipitation}mm)")

            is_operable = len(issues) == 0
            if is_operable: summary["operable"] += 1
            else: summary["non_operable"] += 1

            results.append({
                'record': r,
                'is_operable': is_operable,
                'issues': ", ".join(issues)
            })

    return render_template('reports/atmospheric_operability.html', 
                           form=form, 
                           results=results, 
                           summary=summary,
                           title="Reporte de Operatividad Climática")