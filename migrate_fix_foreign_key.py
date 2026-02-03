
from vaspsn import create_app, db
from sqlalchemy import text

app = create_app()

with app.app_context():
    try:
        # Drop the existing foreign key constraint
        db.session.execute(text("""
            ALTER TABLE jobs 
            DROP CONSTRAINT IF EXISTS jobs_return_of_job_id_fkey
        """))
        
        # Add it back with CASCADE on delete
        db.session.execute(text("""
            ALTER TABLE jobs 
            ADD CONSTRAINT jobs_return_of_job_id_fkey 
            FOREIGN KEY (return_of_job_id) 
            REFERENCES jobs(id) 
            ON DELETE CASCADE
        """))
        
        db.session.commit()
        print("✅ Foreign key constraint updated successfully with CASCADE")
    except Exception as e:
        db.session.rollback()
        print(f"❌ Error: {e}")
