
from vaspsn import create_app, db
from sqlalchemy import text

app = create_app()

with app.app_context():
    try:
        # Change supporting_document column from VARCHAR(255) to TEXT
        db.session.execute(text('''
            ALTER TABLE jobs ALTER COLUMN supporting_document TYPE TEXT
        '''))
        db.session.commit()
        print("✅ Migration completed successfully! Changed supporting_document to TEXT type.")
    except Exception as e:
        print(f"Migration error: {e}")
        db.session.rollback()
