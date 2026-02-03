
from vaspsn import create_app, db

app = create_app()

with app.app_context():
    # Create indexes
    with db.engine.connect() as conn:
        conn.execute(db.text('CREATE INDEX IF NOT EXISTS idx_job_date ON jobs(date)'))
        conn.execute(db.text('CREATE INDEX IF NOT EXISTS idx_job_code ON jobs(job_code)'))
        conn.execute(db.text('CREATE INDEX IF NOT EXISTS idx_client ON jobs(client)'))
        conn.execute(db.text('CREATE INDEX IF NOT EXISTS idx_approved_by ON jobs(approved_by)'))
        conn.execute(db.text('CREATE INDEX IF NOT EXISTS idx_requester ON jobs(requester)'))
        conn.execute(db.text('CREATE INDEX IF NOT EXISTS idx_reference_number ON jobs(reference_number)'))
        conn.execute(db.text('CREATE INDEX IF NOT EXISTS idx_job_status ON jobs(job_status)'))
        conn.execute(db.text('CREATE INDEX IF NOT EXISTS idx_month_bucket ON jobs(month_bucket)'))
        conn.commit()
    
    print('✅ Successfully added database indexes for performance optimization')
