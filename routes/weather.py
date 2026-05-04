# D:\Documents\Desktop\App_Trat_residuos\routes\weather.py

from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from extensions import db
from models import AtmosphericCondition
from forms import AtmosphericConditionForm
from datetime import datetime

weather_bp = Blueprint('weather', __name__)

@weather_bp.route('/register', methods=['GET', 'POST'])
@login_required
def register_weather():
    form = AtmosphericConditionForm()
    if form.validate_on_submit():
        condition = AtmosphericCondition(
            date=form.date.data,
            shift=form.shift.data,
            temperature=form.temperature.data,
            wind_direction=form.wind_direction.data,
            wind_speed=form.wind_speed.data,
            humidity=form.humidity.data,
            pressure=form.pressure.data,
            precipitation=form.precipitation.data,
            weather_alerts=form.weather_alerts.data,
            user_id=current_user.id,
            company_id=current_user.company_id
        )
        db.session.add(condition)
        db.session.commit()
        flash('Condiciones atmosféricas registradas correctamente.', 'success')
        return redirect(url_for('weather.list_weather'))
    
    return render_template('weather/form.html', form=form, title="Registrar Clima")

@weather_bp.route('/list')
@login_required
def list_weather():
    # Lista los últimos registros
    records = AtmosphericCondition.query.filter_by(company_id=current_user.company_id).order_by(AtmosphericCondition.date.desc()).all()
    return render_template('weather/list.html', records=records)