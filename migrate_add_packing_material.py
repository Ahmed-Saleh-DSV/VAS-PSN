
from vaspsn import create_app, db
from sqlalchemy import text

app = create_app()

with app.app_context():
    try:
        print("Adding packing material columns...")
        
        # Add packing material columns
        db.session.execute(text('''
            ALTER TABLE jobs ADD COLUMN packing_qty INTEGER DEFAULT 0
        '''))
        db.session.execute(text('''
            ALTER TABLE jobs ADD COLUMN packing_unit_cost NUMERIC(10, 2) DEFAULT 0
        '''))
        db.session.execute(text('''
            ALTER TABLE jobs ADD COLUMN packing_unit_selling NUMERIC(10, 2) DEFAULT 0
        '''))
        db.session.execute(text('''
            ALTER TABLE jobs ADD COLUMN packing_total_cost NUMERIC(10, 2) DEFAULT 0
        '''))
        db.session.execute(text('''
            ALTER TABLE jobs ADD COLUMN packing_total_selling NUMERIC(10, 2) DEFAULT 0
        '''))
        
        db.session.commit()
        print("✅ Migration completed successfully!")
    except Exception as e:
        print(f"Migration error (may already exist): {e}")
        db.session.rollback()
