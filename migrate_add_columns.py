
from vaspsn import create_app, db
from sqlalchemy import text

app = create_app()

with app.app_context():
    try:
        # Add manpower_type column
        db.session.execute(text("""
            ALTER TABLE jobs 
            ADD COLUMN IF NOT EXISTS manpower_type VARCHAR(20) DEFAULT 'Helper'
        """))
        
        # Add is_public_holiday column
        db.session.execute(text("""
            ALTER TABLE jobs 
            ADD COLUMN IF NOT EXISTS is_public_holiday BOOLEAN DEFAULT false
        """))
        
        # Update existing rows to have default values
        db.session.execute(text("""
            UPDATE jobs 
            SET manpower_type = 'Helper' 
            WHERE manpower_type IS NULL
        """))
        
        db.session.execute(text("""
            UPDATE jobs 
            SET is_public_holiday = false 
            WHERE is_public_holiday IS NULL
        """))
        
        db.session.commit()
        print("✅ Migration completed successfully!")
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ Migration failed: {e}")
