"""Offline synthetic/approved migration; default is dry-run. See secret-storage.md."""
import argparse
import json
import os
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--create-journal", action="store_true")
    parser.add_argument("--rollback", action="store_true")
    parser.add_argument("--allow-plaintext", action="store_true")
    parser.add_argument("--after-id", type=int, default=0)
    parser.add_argument("--batch-size", type=int, default=100)
    parser.add_argument("--target", choices=("variables", "env_configs", "env_db_configs"), default="variables")
    args = parser.parse_args()
    try:
        from app.core.crypto import configured_cipher
        from app.secret_source import mounted_secrets
        from app.services.secret_migration import journal, migrate_batch, rollback_batch, validate_run
        from app.services import password_migration
        from sqlalchemy import create_engine
        validate_run(args.run_id, args.batch_size)
        if args.after_id < 0 or (args.create_journal and (not args.apply or args.rollback)):
            raise ValueError()
        if args.target != "variables" and args.create_journal:
            raise ValueError()  # Password journal must be provisioned by the schema migration.
        cipher = configured_cipher()
        values = mounted_secrets({"DB_URL": os.environ.get("MIGRATION_DB_URL", ""),
                                  "DB_URL_FILE": os.environ.get("MIGRATION_DB_URL_FILE", "")})
        if not values.get("DB_URL"):
            raise ValueError()
        engine = create_engine(values["DB_URL"], hide_parameters=True)
        try:
            with engine.begin() as connection:
                if args.create_journal:
                    journal.create(connection, checkfirst=True)
                    print(json.dumps({"event": "secret_journal_provisioned"}))
                    return 0
                operation = rollback_batch if args.rollback else migrate_batch
                options = {} if args.rollback else {"allow_plaintext": args.allow_plaintext}
                if args.target != "variables":
                    operation = password_migration.rollback_batch if args.rollback else password_migration.migrate_batch
                    options["table_name"] = args.target
                result = operation(connection, cipher, args.run_id, after_id=args.after_id,
                                   batch_size=args.batch_size, dry_run=not args.apply, **options)
            print(json.dumps({"event": "secret_rollback" if args.rollback else "secret_rewrap",
                              "run_id": args.run_id, "target": args.target, **result}))
            return 0
        finally:
            engine.dispose()
    except Exception:
        # SQL/connection/config exceptions may contain credentials or data.
        print(json.dumps({"event": "secret_migration_failed", "result": "failed"}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
