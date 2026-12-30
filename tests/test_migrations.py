from alembic import command
from alembic.config import Config


def test_models_match_migrations(migrated_database: None, alembic_config: Config) -> None:
    command.check(alembic_config)


def test_migrations_can_be_undone_and_reapplied(
    migrated_database: None, alembic_config: Config
) -> None:
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
