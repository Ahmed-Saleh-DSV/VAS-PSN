
from vaspsn import create_app, db
from sqlalchemy import text

app = create_app()

with app.app_context():
    try:
        # Add supporting_document column
        db.session.execute(text('''
            ALTER TABLE jobs ADD COLUMN supporting_document VARCHAR(255)
        '''))
        db.session.commit()
        print("✅ Migration completed successfully! Added supporting_document column.")
    except Exception as e:
        print(f"Migration error (may already exist): {e}")
        db.session.rollback()
