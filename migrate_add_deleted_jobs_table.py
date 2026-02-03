
"""
Migration to add deleted_jobs table for tracking deleted jobs
"""
from vaspsn import create_app, db
from vaspsn.models import Job
from sqlalchemy import text

def migrate():
    app = create_app()
    
    with app.app_context():
        # Check if table already exists
        inspector = db.inspect(db.engine)
        if 'deleted_jobs' in inspector.get_table_names():
            print("Table 'deleted_jobs' already exists. Skipping creation.")
            return
        
        # Create deleted_jobs table
        print("Creating deleted_jobs table...")
        db.session.execute(text("""
            CREATE TABLE IF NOT EXISTS deleted_jobs (
                id SERIAL PRIMARY KEY,
                original_job_id INTEGER,
                date DATE,
                job_code VARCHAR(50),
                job_type VARCHAR(50),
                manpower_qty INTEGER,
                manpower_type VARCHAR(50),
                is_public_holiday BOOLEAN,
                fte_unit_cost NUMERIC(10,2),
                fte_unit_selling NUMERIC(10,2),
                fte_total_cost NUMERIC(10,2),
                fte_total_selling NUMERIC(10,2),
                truck_qty INTEGER,
                truck_type VARCHAR(50),
                truck_unit_cost NUMERIC(10,2),
                truck_unit_selling NUMERIC(10,2),
                truck_total_cost NUMERIC(10,2),
                truck_total_selling NUMERIC(10,2),
                other_cost NUMERIC(10,2),
                other_revenue NUMERIC(10,2),
                detention_charges NUMERIC(10,2),
                entry_charges NUMERIC(10,2),
                cost_total NUMERIC(10,2),
                selling_total NUMERIC(10,2),
                gross_margin NUMERIC(10,2),
                gross_margin_percentage NUMERIC(10,2),
                requester VARCHAR(100),
                approved_by VARCHAR(100),
                client VARCHAR(100),
                kpi_approval VARCHAR(50),
                pi_approval VARCHAR(50),
                pi_no VARCHAR(50),
                invoice_no VARCHAR(50),
                month_bucket VARCHAR(20),
                job_status VARCHAR(50),
                reference_number VARCHAR(50),
                detention_hours NUMERIC(10,2),
                return_of_job_id INTEGER,
                technician_qty INTEGER,
                technician_unit_cost NUMERIC(10,2),
                technician_unit_selling NUMERIC(10,2),
                technician_is_public_holiday BOOLEAN,
                deleted_by VARCHAR(100),
                deleted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        
        db.session.commit()
        print("✅ Table 'deleted_jobs' created successfully")

if __name__ == '__main__':
    migrate()
