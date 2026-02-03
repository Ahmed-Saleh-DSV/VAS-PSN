
"""
One-time script to update all jobs to Complete status
"""
from vaspsn import db, create_app
from vaspsn.models import Job

app = create_app()

with app.app_context():
    # Update all jobs to Complete status
    jobs = Job.query.all()
    count = 0
    
    for job in jobs:
        job.job_status = 'Complete'
        count += 1
    
    db.session.commit()
    print(f"Successfully updated {count} jobs to Complete status")
