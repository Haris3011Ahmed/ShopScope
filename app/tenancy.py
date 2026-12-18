"""Keeps every store's data separate.

Two layers, so one bug cannot leak another store's data:

1. In the app: every ORM query on a store-owned table (anything with TenantMixin)
   is filtered to the current store automatically, and new rows are stamped with
   the current store's id. With no store selected, queries match nothing.
2. In PostgreSQL: row-level security (see `rls_statements`) rejects rows of other
   stores even for hand-written SQL. The app tells the database which store is
   current with `set_config('app.business_id', ...)` at the start of each
   transaction.

Request code never calls these helpers directly: app/routes/web.py selects the
signed-in user's store at the start of each request. Jobs that work on every
store (cron, CLI) use `tenant_scope(business_id)` or `all_stores()`.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar

from sqlalchemy import event, text
from sqlalchemy.orm import Session, with_loader_criteria

from app.models.business import TenantMixin

_current: ContextVar[int | None] = ContextVar("shopscope_business_id", default=None)
_bypass: ContextVar[bool] = ContextVar("shopscope_all_stores", default=False)

# Tables that carry business_id, in the order data is deleted (children first).
TENANT_TABLES = (
    "product_metrics", "product_images", "stock_adjustments", "return_items", "returns",
    "sale_items", "sales", "cash_movements", "shifts", "purchases", "purchase_order_items",
    "purchase_orders", "expenses", "products", "suppliers", "customers", "categories", "users",
)


class TenantError(RuntimeError):
    """Raised when code tries to write store data without a store, or into another store."""


def current_business_id() -> int | None:
    return _current.get()


def set_current_business(business_id: int | None) -> None:
    """Select the store for the rest of this request (or until changed)."""
    _current.set(business_id)
    _bypass.set(False)


@contextmanager
def tenant_scope(business_id: int):
    """Work inside one store for the duration of the block."""
    token, bypass_token = _current.set(business_id), _bypass.set(False)
    try:
        yield
    finally:
        _current.reset(token)
        _bypass.reset(bypass_token)


@contextmanager
def all_stores():
    """Turn the store filter off. Only for maintenance jobs that must see every store."""
    token = _bypass.set(True)
    try:
        yield
    finally:
        _bypass.reset(token)


# ---------------------------------------------------------------- ORM filtering

@event.listens_for(Session, "do_orm_execute")
def _filter_to_current_store(state):
    _sync_database_setting(state.session)
    if _bypass.get():
        return
    if not (state.is_select or state.is_update or state.is_delete):
        return
    if state.is_column_load or state.is_relationship_load:
        return  # the parent row was already filtered
    business_id = _current.get()
    state.statement = state.statement.options(
        with_loader_criteria(TenantMixin, lambda cls: cls.business_id == business_id, include_aliases=True)
    )


@event.listens_for(Session, "before_flush")
def _stamp_new_rows(session, flush_context, instances):
    _sync_database_setting(session)
    business_id, bypass = _current.get(), _bypass.get()
    for obj in session.new:
        if not isinstance(obj, TenantMixin):
            continue
        if obj.business_id is None:
            if business_id is None:
                raise TenantError(f"No store selected while saving a {type(obj).__name__}.")
            obj.business_id = business_id
        elif not bypass and obj.business_id != business_id:
            raise TenantError(f"A {type(obj).__name__} cannot be saved into another store.")
    if bypass:
        return
    for obj in session.dirty:
        if isinstance(obj, TenantMixin) and obj.business_id != business_id:
            raise TenantError(f"A {type(obj).__name__} of another store cannot be changed.")


# ---------------------------------------------------------- PostgreSQL settings

_SETTING_KEY = "shopscope_tenant_setting"


def _wanted() -> tuple[str, str]:
    business_id = _current.get()
    return ("" if business_id is None else str(business_id)), ("on" if _bypass.get() else "off")


def _apply(connection) -> None:
    if connection.dialect.name != "postgresql":
        return
    wanted = _wanted()
    if connection.info.get(_SETTING_KEY) == wanted:
        return
    # is_local=true: the setting ends with the transaction, so a pooled connection
    # never carries one store's id into another request.
    connection.execute(text("SELECT set_config('app.business_id', :b, true), set_config('app.rls_bypass', :x, true)"),
                       {"b": wanted[0], "x": wanted[1]})
    connection.info[_SETTING_KEY] = wanted


@event.listens_for(Session, "after_begin")
def _after_begin(session, transaction, connection):
    connection.info.pop(_SETTING_KEY, None)  # a new transaction starts with no setting
    _apply(connection)


def _sync_database_setting(session) -> None:
    """Re-apply the setting if the store changed in the middle of a transaction."""
    if not session.in_transaction():
        return
    _apply(session.connection())  # the app has a single database, so one connection


# ------------------------------------------------------------ row-level security

RLS_POLICY = "store_isolation"
_RLS_CONDITION = ("current_setting('app.rls_bypass', true) = 'on' OR "
                  "business_id = NULLIF(current_setting('app.business_id', true), '')::integer")


def rls_statements(table: str) -> list[str]:
    """SQL that turns on row-level security for one store-owned table (PostgreSQL only).

    FORCE makes the policy apply to the table's owner as well. Roles that are
    superusers or have BYPASSRLS still skip it; the app-level filter covers them.
    """
    return [
        f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
        f"DROP POLICY IF EXISTS {RLS_POLICY} ON {table}",
        f"CREATE POLICY {RLS_POLICY} ON {table} USING ({_RLS_CONDITION}) WITH CHECK ({_RLS_CONDITION})",
    ]


def rls_off_statements(table: str) -> list[str]:
    return [
        f"DROP POLICY IF EXISTS {RLS_POLICY} ON {table}",
        f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY",
        f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY",
    ]


def rls_enforced(connection) -> bool:
    """True when the database role used here is actually held to the policies."""
    if connection.dialect.name != "postgresql":
        return False
    row = connection.execute(text(
        "SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = current_user")).first()
    return bool(row) and not row[0]
