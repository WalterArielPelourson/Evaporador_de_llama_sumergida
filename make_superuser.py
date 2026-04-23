# D:\Documents\Desktop\App_Trat_residuos\make_superuser.py

import os
from app import create_app, db # Importa create_app y db desde tu archivo app.py
from models import User # Importa el modelo User

# Crea una instancia de tu aplicación Flask
app = create_app()

# Asegúrate de que el contexto de la aplicación esté activo
# Esto es necesario para que SQLAlchemy pueda interactuar con la base de datos
with app.app_context():
    print("--- Iniciando proceso para convertir un usuario en Superusuario ---")

    # 1. Busca al usuario que quieres convertir.
    #    Puedes buscarlo por email. REEMPLAZA 'admin@tudominio.com' con el email REAL del usuario
    #    que quieres hacer Superusuario.
    user_email_to_promote = input("Introduce el email del usuario que quieres convertir a Superusuario: ")
    user_to_promote = db.session.query(User).filter_by(email=user_email_to_promote).first()

    if user_to_promote:
        print(f"Usuario encontrado: {user_to_promote.first_name} {user_to_promote.last_name} (ID: {user_to_promote.id}, Rol actual: {user_to_promote.role})")
        
        # 2. Confirma la acción
        confirmation = input(f"¿Estás seguro de que quieres cambiar el rol de '{user_email_to_promote}' a 'superuser'? (s/N): ").lower()
        
        if confirmation == 's':
            # 3. Cambia el rol del usuario
            user_to_promote.role = 'superuser'
            db.session.commit() # Guarda los cambios en la base de datos
            print(f"¡Éxito! El rol del usuario '{user_email_to_promote}' ha sido actualizado a 'superuser'.")
        else:
            print("Operación cancelada por el usuario.")
    else:
        print(f"Error: No se encontró ningún usuario con el email '{user_email_to_promote}'.")

    print("--- Proceso de Superusuario finalizado ---")