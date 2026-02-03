
from vaspsn import create_app, db
from sqlalchemy import text

app = create_app()

with app.app_context():
    try:
        # Add po_no column
        db.session.execute(text('''
            ALTER TABLE jobs ADD COLUMN IF NOT EXISTS po_no VARCHAR(100)
        '''))
        
        db.session.commit()
        print("✅ Migration completed successfully! Added po_no column.")
    except Exception as e:
        print(f"Migration error: {e}")
        db.session.rollback()
