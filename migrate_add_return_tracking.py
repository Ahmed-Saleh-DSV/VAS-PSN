
from vaspsn import create_app, db
from sqlalchemy import text

app = create_app()

with app.app_context():
    try:
        # Add new columns
        db.session.execute(text('''
            ALTER TABLE jobs ADD COLUMN IF NOT EXISTS reference_number VARCHAR(50)
        '''))
        db.session.execute(text('''
            ALTER TABLE jobs ADD COLUMN IF NOT EXISTS detention_hours NUMERIC(10, 2) DEFAULT 0
        '''))
        db.session.execute(text('''
            ALTER TABLE jobs ADD COLUMN IF NOT EXISTS return_of_job_id INTEGER REFERENCES jobs(id)
        '''))
        
        # Generate reference numbers for existing jobs
        db.session.execute(text('''
            UPDATE jobs SET reference_number = 'JOB-' || LPAD(id::TEXT, 5, '0')
            WHERE reference_number IS NULL
        '''))
        
        db.session.commit()
        print("✅ Migration completed successfully!")
    except Exception as e:
        print(f"Migration error: {e}")
        db.session.rollback()
