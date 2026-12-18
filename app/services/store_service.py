"""Store signup, store codes, and the per-store settings (currency, time zone).

Signup choices live here so the signup page, the store settings page and the
validation always offer the same lists.
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import g
from passlib.context import CryptContext
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import ROLE_OWNER, Business, Category, User
from app.models.business import STORE_CODE_ALPHABET, STORE_CODE_LENGTH
from app.tenancy import tenant_scope

_passwords = CryptContext(schemes=["bcrypt"], deprecated="auto")

BUSINESS_TYPES = [
    "Grocery / Supermarket", "Clothing & Fashion", "Electronics", "Mobile & Accessories",
    "Pharmacy", "Hardware & Tools", "Stationery & Books", "Cosmetics & Beauty",
    "Bakery & Sweets", "Toys & Gifts", "Furniture & Home", "Sports & Outdoors",
    "General Store", "Other",
]

# Starter categories offered for each business type; owners can add or rename later.
STARTER_CATEGORIES = {
    "Grocery / Supermarket": ["Rice & Grains", "Cooking Oil", "Dairy", "Beverages", "Snacks", "Spices", "Household", "Personal Care"],
    "Clothing & Fashion": ["Men", "Women", "Kids", "Footwear", "Accessories"],
    "Electronics": ["Appliances", "Audio", "Computers", "Cables & Chargers", "Lighting"],
    "Mobile & Accessories": ["Phones", "Chargers", "Covers & Cases", "Earphones", "Screen Protectors"],
    "Pharmacy": ["Prescription", "Over the Counter", "Baby Care", "Personal Care", "Supplements"],
    "Hardware & Tools": ["Hand Tools", "Power Tools", "Electrical", "Plumbing", "Paint", "Fasteners"],
    "Stationery & Books": ["Books", "Notebooks", "Pens & Pencils", "Art Supplies", "Office Supplies"],
    "Cosmetics & Beauty": ["Skin Care", "Makeup", "Hair Care", "Fragrance", "Tools"],
    "Bakery & Sweets": ["Bread", "Cakes", "Sweets", "Biscuits", "Beverages"],
    "Toys & Gifts": ["Toys", "Games", "Gifts", "Cards & Wrapping"],
    "Furniture & Home": ["Furniture", "Kitchen", "Decor", "Bedding", "Storage"],
    "Sports & Outdoors": ["Equipment", "Clothing", "Footwear", "Fitness", "Outdoor"],
    "General Store": ["Groceries", "Household", "Personal Care", "Stationery", "Snacks & Drinks"],
    "Other": ["General"],
}

# code: (name, symbol)
CURRENCIES = {
    "PKR": ("Pakistani Rupee", "Rs"), "INR": ("Indian Rupee", "₹"), "BDT": ("Bangladeshi Taka", "৳"),
    "AED": ("UAE Dirham", "AED"), "SAR": ("Saudi Riyal", "SAR"), "QAR": ("Qatari Riyal", "QAR"),
    "USD": ("US Dollar", "$"), "EUR": ("Euro", "€"), "GBP": ("British Pound", "£"),
    "CAD": ("Canadian Dollar", "C$"), "AUD": ("Australian Dollar", "A$"), "TRY": ("Turkish Lira", "₺"),
    "MYR": ("Malaysian Ringgit", "RM"), "NGN": ("Nigerian Naira", "₦"), "KES": ("Kenyan Shilling", "KSh"),
}

# code: (name, default currency, default time zone)
COUNTRIES = {
    "PK": ("Pakistan", "PKR", "Asia/Karachi"), "IN": ("India", "INR", "Asia/Kolkata"),
    "BD": ("Bangladesh", "BDT", "Asia/Dhaka"), "AE": ("United Arab Emirates", "AED", "Asia/Dubai"),
    "SA": ("Saudi Arabia", "SAR", "Asia/Riyadh"), "QA": ("Qatar", "QAR", "Asia/Qatar"),
    "GB": ("United Kingdom", "GBP", "Europe/London"), "US": ("United States", "USD", "America/New_York"),
    "CA": ("Canada", "CAD", "America/Toronto"), "AU": ("Australia", "AUD", "Australia/Sydney"),
    "DE": ("Germany", "EUR", "Europe/Berlin"), "FR": ("France", "EUR", "Europe/Paris"),
    "TR": ("Turkey", "TRY", "Europe/Istanbul"), "MY": ("Malaysia", "MYR", "Asia/Kuala_Lumpur"),
    "NG": ("Nigeria", "NGN", "Africa/Lagos"), "KE": ("Kenya", "KES", "Africa/Nairobi"),
}

TIMEZONES = sorted({
    "Asia/Karachi", "Asia/Kolkata", "Asia/Dhaka", "Asia/Dubai", "Asia/Riyadh", "Asia/Qatar",
    "Asia/Kuala_Lumpur", "Asia/Singapore", "Europe/London", "Europe/Berlin", "Europe/Paris",
    "Europe/Istanbul", "America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles",
    "America/Toronto", "Australia/Sydney", "Africa/Lagos", "Africa/Nairobi", "UTC",
})

DEFAULT_TIMEZONE = "Asia/Karachi"


class SignupError(ValueError):
    """A message safe to show on the signup or settings form."""


@dataclass
class StoreDetails:
    name: str
    business_type: str
    country: str
    city: str | None
    currency: str
    timezone: str
    phone: str | None


def validate_store_details(form) -> StoreDetails:
    details = StoreDetails(
        name=(form.get("store_name") or "").strip(),
        business_type=form.get("business_type") or "",
        country=form.get("country") or "",
        city=(form.get("city") or "").strip() or None,
        currency=form.get("currency") or "",
        timezone=form.get("timezone") or "",
        phone=(form.get("phone") or "").strip() or None,
    )
    if not details.name or len(details.name) > 120:
        raise SignupError("Enter the store name (up to 120 characters).")
    if details.business_type not in BUSINESS_TYPES:
        raise SignupError("Choose what kind of store this is.")
    if details.country not in COUNTRIES:
        raise SignupError("Choose a country.")
    if details.currency not in CURRENCIES:
        raise SignupError("Choose a currency.")
    if details.timezone not in TIMEZONES:
        raise SignupError("Choose a time zone.")
    if details.city and len(details.city) > 80:
        raise SignupError("City must be at most 80 characters.")
    if details.phone and (len(details.phone) > 30 or not all(c.isdigit() or c in "+-() " for c in details.phone)):
        raise SignupError("Enter a phone number using digits, spaces, +, - or brackets.")
    return details


def validate_owner(form) -> tuple[str, str, str]:
    full_name = (form.get("full_name") or "").strip()
    username = (form.get("username") or "").strip()
    password = form.get("password") or ""
    if not full_name or len(full_name) > 100:
        raise SignupError("Enter your full name (up to 100 characters).")
    if not username or len(username) > 50 or any(c.isspace() for c in username):
        raise SignupError("Choose a username of up to 50 characters without spaces.")
    if len(password) < 8:
        raise SignupError("The password must have at least 8 characters.")
    if password != (form.get("password_confirm") or ""):
        raise SignupError("The two passwords do not match.")
    return full_name, username, password


def new_store_code(db_session) -> str:
    for _ in range(20):
        code = "".join(secrets.choice(STORE_CODE_ALPHABET) for _ in range(STORE_CODE_LENGTH))
        if db_session.execute(select(Business.id).where(Business.code == code)).first() is None:
            return code
    raise RuntimeError("Could not find a free store code.")


def normalise_code(code: str | None) -> str:
    return "".join((code or "").split()).upper()


def find_store(db_session, code: str | None) -> Business | None:
    code = normalise_code(code)
    if not code:
        return None
    return db_session.execute(select(Business).where(Business.code == code)).scalar_one_or_none()


def register_store(db_session, details: StoreDetails, owner: tuple[str, str, str],
                   starter_categories: bool) -> Business:
    """Create the store, its owner account and (optionally) starter categories in one transaction."""
    full_name, username, password = owner
    for attempt in range(3):
        store = Business(code=new_store_code(db_session), name=details.name, business_type=details.business_type,
                         country=details.country, city=details.city, currency=details.currency,
                         timezone=details.timezone, phone=details.phone)
        db_session.add(store)
        try:
            db_session.flush()
        except IntegrityError:  # two signups drew the same code at the same moment
            db_session.rollback()
            continue
        with tenant_scope(store.id):
            db_session.add(User(username=username, full_name=full_name, role=ROLE_OWNER,
                                hashed_password=_passwords.hash(password)))
            if starter_categories:
                for name in STARTER_CATEGORIES.get(details.business_type, []):
                    db_session.add(Category(name=name))
            db_session.commit()
        return store
    raise RuntimeError("Could not register the store. Please try again.")


@dataclass
class StoreSettings:
    """Till and stock settings that only the store settings page edits (signup uses the defaults)."""
    address: str | None
    receipt_footer: str | None
    prices_include_tax: bool
    default_tax_rate: Decimal
    lead_time_days: int


def validate_store_settings(form) -> StoreSettings:
    address = (form.get("address") or "").strip() or None
    footer = (form.get("receipt_footer") or "").strip().replace("\r\n", "\n") or None
    if address and len(address) > 200:
        raise SignupError("Address must be at most 200 characters.")
    if footer and len(footer) > 300:
        raise SignupError("The receipt message must be at most 300 characters.")
    try:
        rate = Decimal((form.get("default_tax_rate") or "0").strip() or "0")
    except InvalidOperation:
        raise SignupError("Enter the default tax rate as a number, for example 17.") from None
    if not rate.is_finite() or rate < 0 or rate > 100:
        raise SignupError("The default tax rate must be between 0 and 100.")
    try:
        lead = int((form.get("lead_time_days") or "7").strip())
    except ValueError:
        raise SignupError("Enter the supplier lead time as a whole number of days.") from None
    if lead < 1 or lead > 120:
        raise SignupError("The supplier lead time must be between 1 and 120 days.")
    return StoreSettings(address=address, receipt_footer=footer,
                         prices_include_tax=form.get("prices_include_tax") == "1",
                         default_tax_rate=rate.quantize(Decimal("0.01")), lead_time_days=lead)


def update_store(db_session, store: Business, details: StoreDetails, settings: StoreSettings | None = None) -> None:
    for field in ("name", "business_type", "country", "city", "currency", "timezone", "phone"):
        setattr(store, field, getattr(details, field))
    if settings is not None:
        for field in ("address", "receipt_footer", "prices_include_tax", "default_tax_rate", "lead_time_days"):
            setattr(store, field, getattr(settings, field))
    db_session.commit()


def list_stores(db_session):
    """Every store with its user and product counts (for the list-stores command)."""
    from app.models import Product
    from app.tenancy import all_stores
    with all_stores():
        users = dict(db_session.execute(select(User.business_id, func.count()).group_by(User.business_id)).all())
        products = dict(db_session.execute(select(Product.business_id, func.count()).group_by(Product.business_id)).all())
        stores = db_session.execute(select(Business).order_by(Business.id)).scalars().all()
    return [(s, users.get(s.id, 0), products.get(s.id, 0)) for s in stores]


# ---------------------------------------------------------------- per request

def store_dict(store: Business) -> dict:
    return {"id": store.id, "code": store.code, "name": store.name, "currency": store.currency,
            "timezone": store.timezone, "business_type": store.business_type}


def current_store() -> dict | None:
    return g.get("store")


def currency_code() -> str:
    store = current_store()
    return store["currency"] if store else "PKR"


def currency_symbol(code: str | None = None) -> str:
    code = code or currency_code()
    return CURRENCIES.get(code, (code, code))[1]


def store_timezone(store: Business | dict | None = None) -> str:
    store = store if store is not None else current_store()
    name = (store.get("timezone") if isinstance(store, dict) else getattr(store, "timezone", None)) or DEFAULT_TIMEZONE
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return DEFAULT_TIMEZONE
    return name
