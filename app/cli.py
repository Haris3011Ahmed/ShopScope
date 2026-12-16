"""Command-line tasks. Run them with: flask --app api.index <command>"""
import click
from flask import Flask

from app.extensions import db


def register_cli(app: Flask) -> None:
    @app.cli.command("create-owner")
    @click.option("--username", prompt=True, help="Login name for the owner account.")
    @click.option("--full-name", prompt=True, help="Name shown in the app.")
    @click.password_option(help="At least 8 characters. Prompted for (hidden) if not given.")
    def create_owner(username, full_name, password):
        """Create an owner account. Use this once on a fresh database to sign in for the first time."""
        from app.services.user_service import UsernameTakenError, create_user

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
            raise click.ClickException(f"The username {username!r} is already taken.") from None
        click.echo(f"Owner account {username!r} created. You can sign in now.")

    @app.cli.command("engine-run")
    def engine_run():
        """Run the C++ engine's costing module and store stock-age results."""
        from app.services.stock_age_service import run_costing

        count = run_costing(db.session)
        click.echo(f"Stock age calculated for {count} products.")
