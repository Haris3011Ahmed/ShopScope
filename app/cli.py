"""Command-line tasks. Run them with: flask --app api.index <command>"""
import click
from flask import Flask

from app.extensions import db


def register_cli(app: Flask) -> None:
    @app.cli.command("create-owner")
    @click.option("--store-code", prompt=True, help="Store code of the store this owner belongs to (see list-stores).")
    @click.option("--username", prompt=True, help="Login name for the owner account.")
    @click.option("--full-name", prompt=True, help="Name shown in the app.")
    @click.password_option(help="At least 8 characters. Prompted for (hidden) if not given.")
    def create_owner(store_code, username, full_name, password):
        """Add an owner account to an existing store (for example if every owner was locked out).

        New stores are created on the /signup page, which also creates their first owner."""
        from app.services.store_service import find_store
        from app.services.user_service import UsernameTakenError, create_user
        from app.tenancy import set_current_business

        store = find_store(db.session, store_code)
        if store is None:
            raise click.BadParameter("no store has this code (run list-stores)", param_hint="--store-code")
        set_current_business(store.id)

        username, full_name = username.strip(), full_name.strip()
        if not username or len(username) > 50:
            raise click.BadParameter("must be 1 to 50 characters", param_hint="--username")
        if not full_name or len(full_name) > 100:
            raise click.BadParameter("must be 1 to 100 characters", param_hint="--full-name")
        if len(password) < 8:
            raise click.BadParameter("must be at least 8 characters", param_hint="--password")
        try:
            create_user(db.session, {"username": username, "full_name": full_name,
                                     "password": password, "role": "owner"})
        except UsernameTakenError:
            raise click.ClickException(f"The username {username!r} is already taken in this store.") from None
        click.echo(f"Owner account {username!r} created in {store.name} ({store.code}). You can sign in now.")

    @app.cli.command("engine-run")
    def engine_run():
        """Run the C++ engine's costing module for every store and save stock-age results."""
        from app.services.stock_age_service import run_costing_all_stores

        for code, count in run_costing_all_stores(db.session).items():
            click.echo(f"{code}: stock age calculated for {count} products.")

    @app.cli.command("list-stores")
    def list_stores():
        """Show every store with its store code, staff and product counts."""
        from app.services.store_service import list_stores as all_stores_with_counts
        from app.tenancy import rls_enforced

        rows = all_stores_with_counts(db.session)
        if not rows:
            click.echo("No stores yet. Register one on the /signup page.")
        for store, users, products in rows:
            click.echo(f"{store.code}  {store.name}  ({store.business_type}, {store.currency}, {store.timezone})"
                       f"  users={users} products={products}")
        connection = db.session.connection()
        if connection.dialect.name == "postgresql":
            state = "enforced" if rls_enforced(connection) else (
                "NOT enforced for this database role (it is a superuser or has BYPASSRLS); "
                "the app's own per-store filter still applies")
            click.echo(f"Row-level security: {state}.")
