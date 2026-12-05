from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect

from app.models.base import Base

# Existing model classes inherit from this shared SQLAlchemy 2 DeclarativeBase.
db = SQLAlchemy(model_class=Base)
migrate = Migrate()
csrf = CSRFProtect()
