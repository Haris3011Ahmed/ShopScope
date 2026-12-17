from sqlalchemy import Numeric
from sqlalchemy.orm import DeclarativeBase

# Money is stored as exact NUMERIC in PostgreSQL (never binary floating point).
# asdecimal=False hands Python floats back, so existing arithmetic keeps working;
# values are rounded to these scales by the database on every write.
MONEY = Numeric(14, 2, asdecimal=False)       # prices, totals, expenses
UNIT_COST = Numeric(14, 4, asdecimal=False)   # unit and average costs


class Base(DeclarativeBase):
    """Every table class inherits from this."""
