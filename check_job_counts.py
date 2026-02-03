
from vaspsn import create_app, db
from vaspsn.models import Job
from sqlalchemy import func

app = create_app()

with app.app_context():
    total_jobs = Job.query.count()
    print(f"📊 Total jobs in database: {total_jobs}")
    
    # Check for duplicate job codes
    duplicates = db.session.query(
        Job.job_code, 
        func.count(Job.id).label('count')
    ).group_by(Job.job_code).having(func.count(Job.id) > 1).all()
    
    if duplicates:
        print(f"\n⚠️  Found {len(duplicates)} duplicate job codes:")
        for job_code, count in duplicates[:10]:  # Show first 10
            print(f"  - {job_code}: {count} occurrences")
    else:
        print("\n✅ No duplicate job codes found")
    
    # Check jobs by status
    status_counts = db.session.query(
        Job.job_status,
        func.count(Job.id).label('count')
    ).group_by(Job.job_status).all()
    
    print("\n📋 Jobs by status:")
    for status, count in status_counts:
        print(f"  - {status or 'None'}: {count} jobs")
    
    # Check jobs by type
    type_counts = db.session.query(
        Job.job_type,
        func.count(Job.id).label('count')
    ).group_by(Job.job_type).all()
    
    print("\n🚚 Jobs by type:")
    for job_type, count in type_counts:
        print(f"  - {job_type or 'None'}: {count} jobs")
