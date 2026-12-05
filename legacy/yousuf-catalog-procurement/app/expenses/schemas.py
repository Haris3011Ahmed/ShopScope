import datetime as dt

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ExpenseCreate(BaseModel):
    category: str = Field(min_length=1, max_length=100)
    amount: float = Field(gt=0)
    description: str | None = Field(default=None, max_length=500)
    date: dt.date


class ExpenseUpdate(BaseModel):
    """Every field optional; only the fields sent are changed."""

    category: str | None = Field(default=None, min_length=1, max_length=100)
    amount: float | None = Field(default=None, gt=0)
    description: str | None = Field(default=None, max_length=500)
    date: dt.date | None = None

    @field_validator("category", "amount", "date")
    @classmethod
    def _not_null(cls, value):
        # Sending null would try to blank a required column.
        if value is None:
            raise ValueError("This field cannot be null")
        return value


class ExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category: str
    amount: float
    description: str | None
    date: dt.date
    created_by: int
    created_at: dt.datetime
