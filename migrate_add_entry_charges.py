
from vaspsn import db, create_app
from sqlalchemy import text

app = create_app()

with app.app_context():
    try:
        # Add entry_qty column
        db.session.execute(text('''
            ALTER TABLE jobs ADD COLUMN IF NOT EXISTS entry_qty INTEGER DEFAULT 0
        '''))
        
        # Add entry_charges column
        db.session.execute(text('''
            ALTER TABLE jobs ADD COLUMN IF NOT EXISTS entry_charges NUMERIC(10, 2) DEFAULT 0
        '''))
        
        db.session.commit()
        print("✅ Successfully added entry_qty and entry_charges columns")
    except Exception as e:
        print(f"❌ Error: {e}")
        db.session.rollback()
