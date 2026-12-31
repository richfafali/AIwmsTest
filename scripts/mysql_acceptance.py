"""Exercise only the disposable MySQL service in the GitHub Actions job."""
import os
import re
import secrets
import subprocess
import time
import unittest

from alembic import command
from cryptography.fernet import Fernet
from sqlalchemy import URL, create_engine, inspect, text
from sqlalchemy.exc import DBAPIError

from app.core.crypto import SecretCipher
from app.core.schema_version import require_schema_head
from app.services.password_migration import migrate_batch, rollback_batch
from migrate_db import migration_config


def service(*args, data=b''):
    container = os.environ.get('MYSQL_SERVICE_ID', '')
    if os.environ.get('GITHUB_ACTIONS') != 'true' or not re.fullmatch('[0-9a-f]{64}', container):
        raise RuntimeError('requires the GitHub Actions MySQL service')
    return subprocess.run(
        ['docker', 'exec', '-i', container, 'sh', '-c',
         'export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; exec "$@"', 'sh', *args],
        input=data, stdout=subprocess.PIPE, check=True, timeout=120,
    ).stdout


def admin(sql):
    service('mysql', '-uroot', data=sql.encode())


class MySQLAcceptance(unittest.TestCase):
    def database(self, user, password, schema):
        url = URL.create('mysql+pymysql', username=user, password=password,
                         host='127.0.0.1', port=13306, database=schema)
        engine = create_engine(url, hide_parameters=True, connect_args={'connect_timeout': 10})
        self.addCleanup(engine.dispose)
        return engine

    def test_migration_permissions_and_recovery(self):
        migration_key = secrets.token_hex(24)
        runtime_key = secrets.token_hex(24)
        admin(f"""
            CREATE DATABASE wmsci;
            CREATE DATABASE recovered;
            CREATE USER 'migrator'@'%' IDENTIFIED BY '{migration_key}';
            CREATE USER 'runtime'@'%' IDENTIFIED BY '{runtime_key}';
            GRANT ALL ON wmsci.* TO 'migrator'@'%';
            GRANT SELECT ON recovered.* TO 'migrator'@'%';
        """)
        source = self.database('migrator', migration_key, 'wmsci')
        config = migration_config()
        marker = secrets.token_hex(16)
        cipher = SecretCipher({'ci': Fernet.generate_key().decode()}, 'ci')
        tables = ('env_configs', 'env_db_configs')
        with source.begin() as connection:
            config.attributes['connection'] = connection
            command.upgrade(config, '0001_baseline')
            connection.execute(text("""INSERT INTO env_configs
                (id,name,category,env_type,db_type,db_host,db_port,db_name,db_user,db_password,status)
                VALUES (123,'fixture','WMS','STG','mysql','stub.invalid',3306,'ci','ci',:value,'enabled')
            """), {'value': marker})
            connection.execute(text("""INSERT INTO env_db_configs
                (id,env_config_id,name,db_type,db_password) VALUES (1,123,'fixture','mysql',:value)
            """), {'value': marker})
        with source.begin() as connection:
            config.attributes['connection'] = connection
            command.upgrade(config, 'head')
            command.upgrade(config, 'head')
            for table in tables:
                result = migrate_batch(connection, cipher, 'ci', table_name=table,
                                       allow_plaintext=True, dry_run=False)
                self.assertEqual(result['changed'], 1)
        require_schema_head(source)
        admin("""
            GRANT SELECT ON wmsci.alembic_version TO 'runtime'@'%';
            GRANT SELECT, INSERT, UPDATE, DELETE ON wmsci.env_db_configs TO 'runtime'@'%';
            GRANT SELECT, INSERT ON wmsci.audit_events TO 'runtime'@'%';
        """)
        runtime = self.database('runtime', runtime_key, 'wmsci')
        require_schema_head(runtime)
        with runtime.begin() as connection:
            connection.execute(text("INSERT INTO env_db_configs (id,env_config_id,name,db_type) VALUES (2,123,'ci','mysql')"))
            connection.execute(text("UPDATE env_db_configs SET name='changed' WHERE id=2"))
            self.assertEqual(connection.scalar(text('SELECT name FROM env_db_configs WHERE id=2')), 'changed')
            self.assertEqual(connection.execute(text('DELETE FROM env_db_configs WHERE id=2')).rowcount, 1)
            connection.execute(text("INSERT INTO audit_events (action,result,trace_id) VALUES ('ci.permission','success','synthetic')"))
            self.assertEqual(connection.scalar(text('SELECT COUNT(*) FROM audit_events')), 1)
        with runtime.connect() as connection:
            for statement in (
                'CREATE TABLE forbidden (id INT)',
                "GRANT SELECT ON wmsci.* TO 'runtime'@'%'",
                'UPDATE password_rewrap_journal SET row_id=0 WHERE FALSE',
                'UPDATE alembic_version SET version_num=NULL WHERE FALSE',
                'UPDATE audit_events SET result=\'forged\' WHERE FALSE',
                'DELETE FROM audit_events WHERE FALSE',
            ):
                with self.assertRaises(DBAPIError) as denied:
                    connection.execute(text(statement))
                self.assertIn(denied.exception.orig.args[0], (1044, 1142, 1143))
        print('Migration, encrypted writes and runtime permission checks passed')
        started = time.monotonic()
        dump = service('mysqldump', '-uroot', '--single-transaction', '--no-tablespaces',
                       '--set-gtid-purged=OFF', 'wmsci')
        self.assertNotIn(marker.encode(), dump)
        service('mysql', '-uroot', 'recovered', data=dump)
        print(f'Dump and restore: {time.monotonic() - started:.2f}s')
        recovered = self.database('migrator', migration_key, 'recovered')
        require_schema_head(recovered)
        self.assertEqual(inspect(source).get_table_names(), inspect(recovered).get_table_names())
        with runtime.connect() as connection, self.assertRaises(DBAPIError) as denied:
            connection.execute(text('SELECT id FROM recovered.env_configs'))
        self.assertIn(denied.exception.orig.args[0], (1044, 1142))
        with recovered.connect() as connection:
            row = connection.execute(text('''SELECT parent.db_password, child.db_password
                FROM env_configs parent JOIN env_db_configs child ON child.env_config_id=parent.id
                WHERE parent.id=123 AND child.id=1''')).one()
            for value in row:
                self.assertTrue(cipher.decrypt(value) == marker)
            self.assertEqual(connection.scalar(text('SELECT COUNT(*) FROM password_rewrap_journal')), 2)
            self.assertEqual(connection.scalar(text('SELECT COUNT(*) FROM audit_events')), 1)
        with source.begin() as connection:
            for table in tables:
                result = rollback_batch(connection, cipher, 'ci', table_name=table, dry_run=False)
                self.assertEqual(result['changed'], 1)
                self.assertTrue(connection.execute(text(f'SELECT db_password FROM {table}')).scalar_one() == marker)


if __name__ == '__main__':
    unittest.main(verbosity=2)
