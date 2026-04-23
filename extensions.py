# D:\Documents\Desktop\App_Trat_residuos\extensions.py

from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_mail import Mail # <-- ESTO DEBE ESTAR
from flask_babel import Babel # <-- ESTO DEBE ESTAR
from flask_moment import Moment # <-- ESTO DEBE ESTAR

db = SQLAlchemy()
login_manager = LoginManager()
mail = Mail() # <-- ESTO DEBE ESTAR
babel = Babel() # <-- ESTO DEBE ESTAR
moment = Moment() # <-- ESTO DEBE ESTAR