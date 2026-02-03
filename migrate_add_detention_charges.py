
from vaspsn import create_app, db
from sqlalchemy import text

app = create_app()

with app.app_context():
    try:
        # Add detention_charges column
        db.session.execute(text('''
            ALTER TABLE jobs ADD COLUMN detention_charges NUMERIC(10, 2) DEFAULT 0
        '''))
        db.session.commit()
        print("✅ Migration completed successfully!")
    except Exception as e:
        print(f"Migration error (may already exist): {e}")
        db.session.rollback()
