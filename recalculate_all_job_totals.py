
from vaspsn import create_app, db
from vaspsn.models import Job
from vaspsn.services.calculators import calculate_totals

app = create_app()

with app.app_context():
    print("Recalculating totals for all jobs...")
    
    jobs = Job.query.all()
    total_jobs = len(jobs)
    
    for i, job in enumerate(jobs, 1):
        # Prepare job data dictionary
        job_data = {
            'helper_qty': job.helper_qty or 0,
            'helper_unit_cost': job.helper_unit_cost or 100,
            'helper_unit_selling': job.helper_unit_selling or 250,
            'helper_is_public_holiday': job.helper_is_public_holiday or False,
            'technician_qty': job.technician_qty or 0,
            'technician_unit_cost': job.technician_unit_cost or 300,
            'technician_unit_selling': job.technician_unit_selling or 500,
            'technician_is_public_holiday': job.technician_is_public_holiday or False,
            'truck_qty': job.truck_qty or 0,
            'truck_unit_cost': job.truck_unit_cost or 0,
            'truck_unit_selling': job.truck_unit_selling or 0,
            'packing_qty': job.packing_qty or 0,
            'packing_unit_cost': job.packing_unit_cost or 0,
            'packing_unit_selling': job.packing_unit_selling or 0,
            'other_cost': job.other_cost or 0,
            'other_revenue': job.other_revenue or 0,
            'detention_charges': job.detention_charges or 0,
            'entry_charges': job.entry_charges or 0,
        }
        
        # Calculate totals
        totals = calculate_totals(job_data)
        
        # Update job
        job.fte_total_cost = totals['fte_total_cost']
        job.fte_total_selling = totals['fte_total_selling']
        job.truck_total_cost = totals['truck_total_cost']
        job.truck_total_selling = totals['truck_total_selling']
        job.packing_total_cost = totals['packing_total_cost']
        job.packing_total_selling = totals['packing_total_selling']
        job.cost_total = totals['cost_total']
        job.selling_total = totals['selling_total']
        job.gross_margin = totals['gross_margin']
        job.margin_pct = totals['margin_pct']
        
        if i % 100 == 0:
            print(f"Progress: {i}/{total_jobs} jobs processed...")
            db.session.commit()
    
    db.session.commit()
    print(f"\n✅ Successfully recalculated totals for {total_jobs} jobs!")
    
    # Verify totals
    from sqlalchemy import func
    manpower_revenue = db.session.query(func.sum(Job.fte_total_selling)).scalar() or 0
    truck_revenue = db.session.query(func.sum(Job.truck_total_selling)).scalar() or 0
    manpower_cost = db.session.query(func.sum(Job.fte_total_cost)).scalar() or 0
    truck_cost = db.session.query(func.sum(Job.truck_total_cost)).scalar() or 0
    
    print(f"\nVerification:")
    print(f"Total Manpower Revenue: {manpower_revenue:,.2f}")
    print(f"Total Manpower Cost: {manpower_cost:,.2f}")
    print(f"Total Transport Revenue: {truck_revenue:,.2f}")
    print(f"Total Transport Cost: {truck_cost:,.2f}")
