"""Fresh start: delete every account EXCEPT the owner admin and co-admins,
together with everything that belongs to them, directly from the database.

KEPT      : owner admin(s) and co-admins (anyone for whom has_unlimited_access() is true)
DELETED   : every other user (learners, school principals ...) plus their study
            sessions, exam results, progress, certificates, payments, school
            memberships, schools they registered, push subscriptions, etc.

Usage (run from the project folder, on the SAME environment as the live app,
e.g. the Render Shell, so DATABASE_URL points at the live database):

    python backup_database.py                # 1. take a backup first
    python reset_accounts.py                 # 2. DRY RUN: shows what would go, changes nothing
    python reset_accounts.py --yes           # 3. really delete (asks you to type DELETE)

Add --everyone to delete ALL accounts, admins and co-admins included (nobody remains):

    python reset_accounts.py --everyone          # dry run
    python reset_accounts.py --everyone --yes    # really delete (asks you to type DELETE EVERYONE)

This cannot be undone.
"""
import sys

import app as appmod
from sqlalchemy import delete, select, update

app, db, User = appmod.app, appmod.db, appmod.User
has_unlimited_access = appmod.has_unlimited_access


def purge(conn, table, cond, report, seen):
    """Delete rows of `table` matching `cond`, children first."""
    pk = list(table.primary_key.columns)[0]
    ids = select(pk).where(cond)
    for child in db.metadata.sorted_tables:
        for fk in child.foreign_keys:
            if fk.column.table is not table or fk.parent.table is table:
                continue
            key = (child.name, fk.parent.name, table.name)
            if fk.parent.nullable:
                # a nullable pointer (e.g. "reviewed by") is just cleared
                conn.execute(update(child).where(fk.parent.in_(ids)).values({fk.parent.name: None}))
            else:
                purge(conn, child, fk.parent.in_(ids), report, seen)
    result = conn.execute(delete(table).where(cond))
    report[table.name] = report.get(table.name, 0) + (result.rowcount or 0)


def main():
    really = '--yes' in sys.argv
    everyone = '--everyone' in sys.argv
    with app.app_context():
        users = User.query.all()
        keep = [] if everyone else [u for u in users if has_unlimited_access(u)]
        doomed = users if everyone else [u for u in users if not has_unlimited_access(u)]
        db_url = str(db.engine.url.render_as_string(hide_password=True))
        print(f"\nDatabase : {db_url}")
        print("Mode     : EVERYONE (admins and co-admins are deleted too)" if everyone else "Mode     : everyone except admins and co-admins")
        print(f"Keeping  : {len(keep)} account(s)")
        for u in keep:
            print(f"   + {u.email}")
        print(f"Deleting : {len(doomed)} account(s)\n")

        if not keep and not everyone:
            sys.exit("STOPPED: no admin or co-admin account was found, so this would delete everyone. "
                     "Check ADMIN_EMAILS / CO_ADMIN_EMAILS in the environment, or use --everyone on purpose.")
        if not doomed:
            print("Nothing to delete.")
            return

        doomed_ids = [u.id for u in doomed]
        user_table = User.__table__
        report, seen = {}, set()
        conn = db.session.connection()
        try:
            # kept accounts that were referred by a deleted account just lose the link
            for col in user_table.columns:
                if col.foreign_keys and any(fk.column.table is user_table for fk in col.foreign_keys):
                    conn.execute(update(user_table).where(col.in_(doomed_ids), ~user_table.c.id.in_(doomed_ids)).values({col.name: None}))
            # schools registered by deleted accounts go too
            school_table = appmod.School.__table__
            purge(conn, school_table, school_table.c.admin_user_id.in_(doomed_ids), report, seen)
            purge(conn, user_table, user_table.c.id.in_(doomed_ids), report, seen)

            print("Rows removed per table:")
            for name, count in sorted(report.items(), key=lambda kv: -kv[1]):
                if count:
                    print(f"   {name:<28} {count}")

            if not really:
                db.session.rollback()
                print("\nDRY RUN: nothing was changed. Run again with --yes to delete for real.")
                return
            word = 'DELETE EVERYONE' if everyone else 'DELETE'
            answer = input(f"\nType {word} to permanently remove these accounts: ").strip()
            if answer != word:
                db.session.rollback()
                print("Cancelled. Nothing was changed.")
                return
            db.session.commit()
            print(f"\nDone. {len(doomed)} account(s) deleted. " + ("No accounts remain." if everyone else "Only admins and co-admins remain."))
        except Exception:
            db.session.rollback()
            raise


if __name__ == '__main__':
    main()
