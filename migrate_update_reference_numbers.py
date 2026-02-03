
from vaspsn import create_app, db
from vaspsn.models import Job

app = create_app()

with app.app_context():
    jobs = Job.query.all()
    
    prefix_map = {
        'Delivery': 'DEL',
        'Storage': 'STO',
        'Relocation': 'REL'
    }
    
    for job in jobs:
        prefix = prefix_map.get(job.job_type, 'JOB')
        job.reference_number = f'{prefix}-{str(job.id).zfill(5)}'
    
    db.session.commit()
    print("✅ Reference numbers updated successfully!")
