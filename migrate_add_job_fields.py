
from vaspsn import create_app, db
from sqlalchemy import text

app = create_app()

with app.app_context():
    try:
        # Add job type fields
        db.session.execute(text("""
            ALTER TABLE jobs 
            ADD COLUMN IF NOT EXISTS job_type VARCHAR(20) DEFAULT 'Delivery'
        """))
        
        db.session.execute(text("""
            ALTER TABLE jobs 
            ADD COLUMN IF NOT EXISTS storage_description TEXT
        """))
        
        # Add helper manpower fields
        db.session.execute(text("""
            ALTER TABLE jobs 
            ADD COLUMN IF NOT EXISTS helper_qty INTEGER DEFAULT 0
        """))
        
        db.session.execute(text("""
            ALTER TABLE jobs 
            ADD COLUMN IF NOT EXISTS helper_unit_cost NUMERIC(10, 2) DEFAULT 100
        """))
        
        db.session.execute(text("""
            ALTER TABLE jobs 
            ADD COLUMN IF NOT EXISTS helper_unit_selling NUMERIC(10, 2) DEFAULT 250
        """))
        
        db.session.execute(text("""
            ALTER TABLE jobs 
            ADD COLUMN IF NOT EXISTS helper_is_public_holiday BOOLEAN DEFAULT false
        """))
        
        # Add technician manpower fields
        db.session.execute(text("""
            ALTER TABLE jobs 
            ADD COLUMN IF NOT EXISTS technician_qty INTEGER DEFAULT 0
        """))
        
        db.session.execute(text("""
            ALTER TABLE jobs 
            ADD COLUMN IF NOT EXISTS technician_unit_cost NUMERIC(10, 2) DEFAULT 300
        """))
        
        db.session.execute(text("""
            ALTER TABLE jobs 
            ADD COLUMN IF NOT EXISTS technician_unit_selling NUMERIC(10, 2) DEFAULT 500
        """))
        
        db.session.execute(text("""
            ALTER TABLE jobs 
            ADD COLUMN IF NOT EXISTS technician_is_public_holiday BOOLEAN DEFAULT false
        """))
        
        db.session.commit()
        print("✅ Migration completed successfully!")
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Migration failed: {e}")
