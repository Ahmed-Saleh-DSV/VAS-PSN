from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required
from vaspsn.models import Job, Manpower, Truck, Location
from vaspsn import db
from sqlalchemy import func
import json

live_bp = Blueprint('live', __name__, template_folder='../templates', url_prefix='/live')

@live_bp.route('/dashboard')
@login_required
def dashboard():
    from datetime import datetime, timedelta

    # Get page numbers from query parameters
    planned_page = request.args.get('planned_page', 1, type=int)
    ongoing_page = request.args.get('ongoing_page', 1, type=int)
    complete_page = request.args.get('complete_page', 1, type=int)

    # Get paginated jobs grouped by status
    planned_pagination = Job.query.filter_by(job_status='Planned').order_by(Job.date.desc()).paginate(
        page=planned_page, per_page=20, error_out=False
    )
    ongoing_pagination = Job.query.filter(Job.job_status.in_(['In Progress', 'Ongoing'])).order_by(Job.date.desc()).paginate(
        page=ongoing_page, per_page=20, error_out=False
    )
    # Define complete statuses (includes all payment-related statuses)
    complete_statuses = ['Complete', 'Done', 'Billed', 'Paid', 'Unpaid']
    
    # Show last 20 completed jobs (no pagination)
    complete_jobs = Job.query.filter(
        Job.job_status.in_(complete_statuses)
    ).order_by(Job.date.desc()).limit(20).all()

    # Use efficient count queries instead of loading all jobs
    planned_count = Job.query.filter_by(job_status='Planned').count()
    ongoing_count = Job.query.filter(Job.job_status.in_(['In Progress', 'Ongoing'])).count()
    complete_count = Job.query.filter(Job.job_status.in_(complete_statuses)).count()

    # Use efficient sum queries for resources
    planned_manpower = db.session.query(func.sum(Job.manpower_qty)).filter(Job.job_status == 'Planned').scalar() or 0
    planned_trucks = db.session.query(func.sum(Job.truck_qty)).filter(Job.job_status == 'Planned').scalar() or 0

    ongoing_manpower = db.session.query(func.sum(Job.manpower_qty)).filter(Job.job_status.in_(['In Progress', 'Ongoing'])).scalar() or 0
    ongoing_trucks = db.session.query(func.sum(Job.truck_qty)).filter(Job.job_status.in_(['In Progress', 'Ongoing'])).scalar() or 0

    # Calculate total resources for ALL completed jobs
    complete_manpower = db.session.query(func.sum(Job.manpower_qty)).filter(Job.job_status.in_(complete_statuses)).scalar() or 0
    complete_trucks = db.session.query(func.sum(Job.truck_qty)).filter(Job.job_status.in_(complete_statuses)).scalar() or 0

    return render_template('live/dashboard.html',
                         planned_jobs=planned_pagination.items,
                         ongoing_jobs=ongoing_pagination.items,
                         complete_jobs=complete_jobs,
                         planned_pagination=planned_pagination,
                         ongoing_pagination=ongoing_pagination,
                         planned_count=planned_count,
                         planned_manpower=planned_manpower,
                         planned_trucks=planned_trucks,
                         ongoing_count=ongoing_count,
                         ongoing_manpower=ongoing_manpower,
                         ongoing_trucks=ongoing_trucks,
                         complete_count=complete_count,
                         complete_manpower=complete_manpower,
                         complete_trucks=complete_trucks)

@live_bp.route('/api/assign-resources', methods=['POST'])
@login_required
def assign_resources():
    """Assign manpower and trucks to a job"""
    data = request.get_json()
    job_id = data.get('job_id')

    if not job_id:
        return jsonify({'success': False, 'error': 'Job ID is required'}), 400

    job = Job.query.get_or_404(job_id)

    # Update job with assignments - store as JSON arrays
    job.assigned_manpower = json.dumps(data.get('assigned_manpower', []))
    job.assigned_trucks = json.dumps(data.get('assigned_truck', []))
    job.route_from = data.get('route_from', '')
    job.route_to = data.get('route_to', '')

    db.session.commit()

    return jsonify({'success': True, 'message': 'Resources assigned successfully'})

@live_bp.route('/api/available-manpower')
@login_required
def get_available_manpower():
    """Get list of available manpower with assignment status"""
    # Get the job_id if we're editing a specific job
    current_job_id = request.args.get('job_id', type=int)

    manpower_list = Manpower.query.all()

    # Get all ongoing jobs to check assignments (exclude current job if editing)
    ongoing_jobs_query = Job.query.filter(Job.job_status.in_(['In Progress', 'Ongoing']))
    if current_job_id:
        ongoing_jobs_query = ongoing_jobs_query.filter(Job.id != current_job_id)
    ongoing_jobs = ongoing_jobs_query.all()

    manpower_assignments = {}  # Maps manpower name to list of destinations

    for job in ongoing_jobs:
        if job.assigned_manpower:
            try:
                manpower_names = json.loads(job.assigned_manpower) if job.assigned_manpower.startswith('[') else [job.assigned_manpower]
                destination = job.route_to or 'Unknown destination'
                for name in manpower_names:
                    if name not in manpower_assignments:
                        manpower_assignments[name] = []
                    manpower_assignments[name].append(destination)
            except:
                pass

    return jsonify([{
        'id': m.id,
        'name': m.name,
        'status': m.status,
        'is_assigned': m.name in manpower_assignments,
        'assigned_to_jobs': ', '.join(manpower_assignments.get(m.name, [])) if m.name in manpower_assignments else None
    } for m in manpower_list])

@live_bp.route('/api/available-trucks')
@login_required
def get_available_trucks():
    """Get list of available trucks with assignment status"""
    # Get the job_id if we're editing a specific job
    current_job_id = request.args.get('job_id', type=int)

    trucks_list = Truck.query.all()

    # Get all ongoing jobs to check assignments (exclude current job if editing)
    ongoing_jobs_query = Job.query.filter(Job.job_status.in_(['In Progress', 'Ongoing']))
    if current_job_id:
        ongoing_jobs_query = ongoing_jobs_query.filter(Job.id != current_job_id)
    ongoing_jobs = ongoing_jobs_query.all()

    truck_assignments = {}  # Maps truck name to list of destinations

    for job in ongoing_jobs:
        if job.assigned_trucks:
            try:
                truck_names = json.loads(job.assigned_trucks) if job.assigned_trucks.startswith('[') else [job.assigned_trucks]
                destination = job.route_to or 'Unknown destination'
                for name in truck_names:
                    if name not in truck_assignments:
                        truck_assignments[name] = []
                    truck_assignments[name].append(destination)
            except:
                pass

    return jsonify([{
        'id': t.id,
        'code': t.name,
        'type': t.truck_type or '',
        'status': t.status,
        'is_assigned': t.name in truck_assignments,
        'assigned_to_jobs': ', '.join(truck_assignments.get(t.name, [])) if t.name in truck_assignments else None,
        'photo_path': t.photo_path
    } for t in trucks_list])

@live_bp.route('/api/saved-locations')
@login_required
def get_saved_locations():
    """Get list of saved locations from the map"""
    locations_list = Location.query.all()
    return jsonify([{
        'id': loc.id,
        'name': loc.name,
        'lat': loc.latitude,
        'lng': loc.longitude
    } for loc in locations_list])

@live_bp.route('/api/quick-add-job', methods=['POST'])
@login_required
def quick_add_job():
    """Quick add a job with minimal information"""
    from datetime import datetime
    from vaspsn.services.calculators import calculate_totals

    data = request.get_json()

    try:
        job_date = datetime.strptime(data.get('date'), '%Y-%m-%d').date()

        # Create a minimal job with placeholder data
        job_data = {
            'date': job_date,
            'job_code': f"QUICK-{datetime.now().strftime('%Y%m%d%H%M%S')}",  # Temporary job code
            'job_status': data.get('job_status', 'Planned'),
            'route_from': data.get('route_from', ''),
            'route_to': data.get('route_to', ''),
            'client': 'PSN',
            'job_type': 'Delivery',  # Default to Delivery
            'helper_qty': 0,
            'helper_unit_cost': 100,
            'helper_unit_selling': 250,
            'technician_qty': 0,
            'technician_unit_cost': 300,
            'technician_unit_selling': 500,
            'manpower_qty': 0,
            'truck_qty': 0,
            'truck_unit_cost': 0,
            'truck_unit_selling': 0,
            'fte_unit_cost': 0,
            'fte_selling': 0,
            'other_cost': 0,
            'other_revenue': 0,
            'detention_hours': 0,
            'detention_charges': 0,
            'entry_qty': 0,
            'entry_charges': 0,
            'helper_is_public_holiday': False,
            'technician_is_public_holiday': False,
            'is_public_holiday': False,
            'pi_approval': 'Pending'
        }

        # Calculate totals
        totals = calculate_totals(job_data)
        job_data.update(totals)

        # Extract month bucket
        job_data['month_bucket'] = job_date.strftime('%Y-%m')

        job = Job(**job_data)
        db.session.add(job)
        db.session.flush()  # Get the ID

        # Generate reference number
        prefix = 'DEL'  # Default to Delivery
        job.reference_number = f'{prefix}-{str(job.id).zfill(5)}'

        db.session.commit()

        return jsonify({
            'success': True,
            'message': 'Job created successfully',
            'job_id': job.id
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400

@live_bp.route('/api/jobs/<int:job_id>')
@login_required
def get_job_details(job_id):
    """Get details of a specific job"""
    job = Job.query.get_or_404(job_id)

    # Parse assigned manpower (stored as JSON array)
    assigned_manpower = []
    if job.assigned_manpower:
        try:
            assigned_manpower = json.loads(job.assigned_manpower)
        except:
            # If it's not JSON, treat as single value
            assigned_manpower = [job.assigned_manpower] if job.assigned_manpower else []

    # Parse assigned trucks (stored as JSON array)
    assigned_trucks = []
    if job.assigned_trucks:
        try:
            assigned_trucks = json.loads(job.assigned_trucks)
        except:
            # If it's not JSON, treat as single value
            assigned_trucks = [job.assigned_trucks] if job.assigned_trucks else []

    return jsonify({
        'id': job.id,
        'job_code': job.job_code,
        'job_status': job.job_status,
        'assigned_manpower': assigned_manpower,
        'assigned_truck': assigned_trucks,
        'route_from': job.route_from or '',
        'route_to': job.route_to or '',
        'date': job.date.strftime('%Y-%m-%d') if job.date else ''
    })

@live_bp.route('/api/quick-update-job', methods=['POST'])
@login_required
def quick_update_job():
    """Quick update a job with minimal information"""
    from datetime import datetime

    data = request.get_json()
    job_id = data.get('job_id')

    if not job_id:
        return jsonify({
            'success': False,
            'error': 'Job ID is required'
        }), 400

    job = Job.query.get_or_404(job_id)

    try:
        # Update only the fields that can be changed in quick edit
        if data.get('date'):
            job.date = datetime.strptime(data.get('date'), '%Y-%m-%d').date()
            job.month_bucket = job.date.strftime('%Y-%m')

        if data.get('job_status'):
            job.job_status = data.get('job_status')

        if 'route_from' in data:
            job.route_from = data.get('route_from', '')

        if 'route_to' in data:
            job.route_to = data.get('route_to', '')

        db.session.commit()

        return jsonify({
            'success': True,
            'message': 'Job updated successfully',
            'job_id': job.id
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400

@live_bp.route('/api/edit-job', methods=['POST'])
@login_required
def edit_job():
    """Edit a job with minimal information"""
    from datetime import datetime

    data = request.get_json()
    job_id = data.get('job_id')

    if not job_id:
        return jsonify({
            'success': False,
            'error': 'Job ID is required'
        }), 400

    job = Job.query.get_or_404(job_id)

    try:
        # Update only the fields that can be changed in edit
        if data.get('date'):
            job.date = datetime.strptime(data.get('date'), '%Y-%m-%d').date()
            job.month_bucket = job.date.strftime('%Y-%m')

        if data.get('job_status'):
            job.job_status = data.get('job_status')

        if 'route_from' in data:
            job.route_from = data.get('route_from', '')

        if 'route_to' in data:
            job.route_to = data.get('route_to', '')
            
        if 'name' in data:
            job.name = data.get('name', '')
            
        if 'truck_type' in data:
            job.truck_type = data.get('truck_type', '')

        if 'status' in data:
            job.status = data.get('status', '')

        if 'photo_path' in data:
            job.photo_path = data.get('photo_path', '')


        db.session.commit()

        return jsonify({
            'success': True,
            'message': 'Job updated successfully',
            'job_id': job.id
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400