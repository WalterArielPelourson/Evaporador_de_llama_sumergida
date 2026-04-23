# D:\Documents\Desktop\App_Trat_residuos\create_db.py
import os
from app import create_app, db # Importa create_app y db desde tu archivo app.py

# Crea una instancia de tu aplicación Flask
app = create_app()

# Asegúrate de que el contexto de la aplicación esté activo para que SQLAlchemy funcione
with app.app_context():
    print("Intentando crear todas las tablas de la base de datos...")
    db.create_all()
    print("¡Operación completada! Todas las tablas han sido creadas (o verificadas).")
    print("Ahora puedes iniciar tu aplicación Flask.")
    
    # Opcional: Si también quieres crear un usuario administrador si no existe
    # from models import User, Company
    # if not db.session.query(User).filter_by(email='admin@example.com').first():
    #     company = db.session.query(Company).first()
    #     if not company:
    #         print("No hay empresas, creando una de ejemplo...")
    #         company = Company(social_reason='Empresa Demo', address='Calle Falsa 123', city='Ciudad Demo', province='Provincia Demo', country='País Demo')
    #         db.session.add(company)
    #         db.session.commit()
    #     
    #     admin_user = User(
    #         company_id=company.id,
    #         email='admin@example.com',
    #         first_name='Admin',
    #         last_name='User',
    #         role='admin',
    #         must_change_password=False,
    #         is_active=True
    #     )
    #     admin_user.set_password('tu_contraseña_segura') # CAMBIA ESTO EN PRODUCCIÓN
    #     db.session.add(admin_user)
    #     db.session.commit()
    #     print("Usuario administrador 'admin@example.com' creado.")