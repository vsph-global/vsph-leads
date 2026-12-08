from alembic import context

config = context.config
connection = config.attributes.get('connection')
if connection is None:
    raise RuntimeError('Use vsph-leads init to migrate the configured local database')
context.configure(connection=connection)
with context.begin_transaction():
    context.run_migrations()
