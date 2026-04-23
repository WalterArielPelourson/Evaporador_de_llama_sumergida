# D:\Documents\Desktop\App_Trat_residuos\config.py

import os
from dotenv import load_dotenv # Importar load_dotenv

# Cargar variables de entorno desde .env si existe (solo para desarrollo local)
# En producción, las variables de entorno se configurarán directamente en el servidor.
load_dotenv() 

basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'una_clave_secreta_muy_dificil_de_adivinar'
    
    # MODIFICACIÓN: Usar DATABASE_URL del entorno. Si no está, usa SQLite local.
    # En producción, DATABASE_URL debe apuntar a tu DB real (PostgreSQL, MySQL, etc.)
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
                              'sqlite:///' + os.path.join(basedir, 'instance', 'site.db') 
    
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Configuración para la subida de archivos
    UPLOAD_FOLDER = os.path.join(basedir, 'uploads') # Carpeta donde se guardarán los archivos
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 Megabytes máximo para archivos
    # Extensiones de archivo permitidas (puedes ajustar esta lista)
    ALLOWED_EXTENSIONS = {'txt', 'pdf', 'png', 'jpg', 'jpeg', 'gif', 'doc', 'docx', 'xls', 'xlsx'}

    # =========================================================================
    # NUEVAS CONFIGURACIONES PARA FLASK-MAIL (para alertas y notificaciones)
    # =========================================================================
    MAIL_SERVER = os.environ.get('MAIL_SERVER') or 'smtp.googlemail.com'
    MAIL_PORT = int(os.environ.get('MAIL_PORT') or '587')
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS') is not None
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    ADMINS = ['tu-email-admin@example.com'] # Lista de emails a los que se enviarán las alertas

    # =========================================================================
    # NUEVAS CONFIGURACIONES PARA FLASK-BABEL y Zonas Horarias
    # =========================================================================
    LANGUAGES = ['en', 'es'] # Idiomas soportados
    BABEL_DEFAULT_LOCALE = 'es' # Idioma por defecto
    BABEL_DEFAULT_TIMEZONE = 'America/Argentina/Buenos_Aires' # Zona horaria por defecto para mostrar
    # Puedes obtener la lista de zonas horarias de pytz.all_timezones
    # Por ejemplo, para Argentina: 'America/Argentina/Buenos_Aires'
    # o 'America/Santiago' para Chile, 'America/Mexico_City' para México

    # =========================================================================
    # NUEVA CONFIGURACIÓN PARA EL MODELO PLANT (si se implementa)
    # =========================================================================
    # Esta variable se usará en el script create_admin si es necesario
    DEFAULT_PLANT_NAME = 'Planta Principal'