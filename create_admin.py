# D:\Documents\Desktop\App_Trat_residuos\create_admin.py

import os
from app import create_app # Importamos create_app inicialmente.
from werkzeug.security import generate_password_hash
from extensions import db # Importamos la instancia 'db' global de extensions.

# ------------------------------------------------------------------------
# Asegúrate de que la SECRET_KEY esté definida para que create_app funcione.
# Es crucial que Flask pueda crear la aplicación para el contexto.
# ------------------------------------------------------------------------
if 'SECRET_KEY' not in os.environ:
    os.environ['SECRET_KEY'] = 'una_clave_secreta_para_el_script_temporal_123'
    print("Advertencia: SECRET_KEY no definida en el entorno. Usando una clave temporal para create_admin.py.")

# ------------------------------------------------------------------------
# Crea la instancia de la aplicación. Esto llama a db.init_app(app) dentro de create_app.
# ------------------------------------------------------------------------
app = create_app()

# ------------------------------------------------------------------------
# TODAS las operaciones de base de datos DEBEN ocurrir dentro de un contexto de aplicación.
# ------------------------------------------------------------------------
with app.app_context():
    # Importa los modelos AHORA que el contexto de la aplicación está activo
    # y db.init_app(app) ya ha sido llamado (dentro de create_app).
    from models import User, Company # Importa los modelos que usarán esta instancia 'db'.

    # ----------------------------------------------------------------
    # ¡¡¡CORRECCIÓN!!!
    # Asegurarse de que el directorio 'instance' exista antes de crear la DB.
    # ----------------------------------------------------------------
    instance_path = os.path.join(app.root_path, 'instance')
    if not os.path.exists(instance_path):
        os.makedirs(instance_path, exist_ok=True)
        print(f"Directorio 'instance' creado en: {instance_path}")
    # ----------------------------------------------------------------

    print("Verificando y creando la base de datos si no existe...")
    db.create_all() # Esto creará las tablas si no existen.
    print("Base de datos verificada/creada.")

    # ----------------------------------------------------------------
    # Lógica para crear la empresa y los usuarios (COMPLETADO)
    # ----------------------------------------------------------------

    # 1. Crear una empresa por defecto si no existe
    print("Buscando o creando 'Admin Company'...")
    # Usar db.session.query() explícitamente para asegurar el contexto
    default_company = db.session.query(Company).filter_by(social_reason='Admin Company').first()
    if not default_company:
        default_company = Company(social_reason='Admin Company', address='N/A', city='N/A', province='N/A', country='N/A', is_active=True)
        db.session.add(default_company)
        db.session.commit()
        print(f"Empresa por defecto 'Admin Company' creada con ID: {default_company.id}")
    else:
        print(f"Empresa 'Admin Company' ya existe con ID: {default_company.id}")

    # 2. Crear un usuario administrador si no existe
    admin_email = 'superadmin@tudominio.com' # ¡CAMBIAR ESTE EMAIL A UNO REAL DE TU PROPIEDAD EN PRODUCCIÓN!
    admin_password = 'SuperAdminPassword123!' # ¡CAMBIAR ESTA CONTRASEÑA POR UNA SEGURA Y ÚNICA EN PRODUCCIÓN!

    print(f"Buscando o creando usuario administrador: {admin_email}...")
    # Usar db.session.query() explícitamente
    admin_user = db.session.query(User).filter_by(email=admin_email).first()
    if not admin_user:
        admin_user = User(
            first_name='Super',
            last_name='Admin',
            email=admin_email,
            password_hash=generate_password_hash(admin_password),
            role='admin',
            company_id=default_company.id, # Asocia al admin con la empresa por defecto
            must_change_password=False, # Como es un admin inicial, no forzamos el cambio
            is_active=True
        )
        db.session.add(admin_user)
        db.session.commit()
        print(f"¡Usuario administrador '{admin_email}' creado exitosamente!")
        print(f"Contraseña inicial: {admin_password}")
        print("POR FAVOR, CAMBIA ESTA CONTRASEÑA EN UN ENTORNO DE PRODUCCIÓN.")
    else:
        print(f"El usuario administrador '{admin_email}' ya existe.")
        
    # 3. Ejemplo de creación de un usuario visualizador
    viewer_email = 'viewer@tudominio.com' # Puedes cambiar este email
    viewer_password = 'ViewerPassword123' # Puedes cambiar esta contraseña

    print(f"Buscando o creando usuario visualizador: {viewer_email}...")
    # Usar db.session.query() explícitamente
    viewer_user = db.session.query(User).filter_by(email=viewer_email).first()
    if not viewer_user:
        viewer_user = User(
            first_name='Juan',
            last_name='Perez',
            email=viewer_email,
            password_hash=generate_password_hash(viewer_password),
            role='viewer',
            company_id=default_company.id,
            must_change_password=True, # Los visualizadores siempre deben cambiar la primera contraseña
            is_active=True
        )
        db.session.add(viewer_user)
        db.session.commit()
        print(f"¡Usuario visualizador '{viewer_email}' creado exitosamente!")
        print(f"Contraseña inicial: {viewer_password}. Este usuario deberá cambiarla en el primer ingreso.")
    else:
        print(f"El usuario visualizador '{viewer_email}' ya existe.")

    print("\nScript de inicialización completado.")