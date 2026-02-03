from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required
from vaspsn.models import Job, Manpower, Truck, Location, db
from datetime import datetime
import json

map_bp = Blueprint('map', __name__, template_folder='../templates')

@map_bp.route('/live-map')
@login_required
def live_map():
    # Get all active jobs with assigned resources
    active_jobs = Job.query.filter(
        Job.job_status.in_(['Planned', 'In Progress'])
    ).order_by(Job.date.desc()).all()

    # Get all manpower, trucks, and locations for the UI
    manpower_list = Manpower.query.all()
    trucks_list = Truck.query.all()
    locations_list = Location.query.all()

    return render_template('map/live_map.html', 
                         active_jobs=active_jobs,
                         manpower_list=manpower_list,
                         trucks_list=trucks_list,
                         locations_list=locations_list)

@map_bp.route('/api/job-locations/<int:job_id>')
@login_required
def get_job_locations(job_id):
    job = Job.query.get_or_404(job_id)
    # Return job location data as JSON
    return jsonify({
        'job_code': job.job_code,
        'status': job.job_status,
        'manpower': job.manpower_qty,
        'trucks': job.truck_qty,
        'truck_type': job.truck_type
    })

@map_bp.route('/api/manpower', methods=['POST'])
@login_required
def save_manpower():
    """Save or update manpower"""
    from werkzeug.utils import secure_filename
    import os

    try:
        manpower_id = request.form.get('id')
        name = request.form.get('name')
        status = request.form.get('status', 'available')
        photo = request.files.get('photo')

        if manpower_id and manpower_id.strip() and manpower_id != 'undefined':
            # Update existing
            manpower = Manpower.query.get(int(manpower_id))
            if not manpower:
                return jsonify({'success': False, 'error': 'Manpower not found'}), 404

            # Only check for duplicates if name is actually changing
            if manpower.name != name:
                existing_manpower = Manpower.query.filter(
                    Manpower.name == name,
                    Manpower.id != int(manpower_id)
                ).first()
                if existing_manpower:
                    return jsonify({'success': False, 'error': f'Manpower with name "{name}" already exists'}), 400

            print(f"DEBUG: Updating manpower {int(manpower_id)} with name '{name}'")
            manpower.name = name
            manpower.status = status
        else:
            # Create new - check if manpower with this name already exists
            existing_manpower = Manpower.query.filter_by(name=name).first()
            if existing_manpower:
                return jsonify({'success': False, 'error': f'Manpower with name "{name}" already exists'}), 400

            manpower = Manpower(
                name=name,
                status=status
            )
            db.session.add(manpower)

        # Handle photo upload
        if photo and photo.filename:
            filename = secure_filename(photo.filename)
            upload_folder = os.path.join('static', 'uploads', 'manpower')
            os.makedirs(upload_folder, exist_ok=True)

            # Create unique filename
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            unique_filename = f"{timestamp}_{filename}"
            file_path = os.path.join(upload_folder, unique_filename)

            photo.save(file_path)
            manpower.photo_path = f'/static/uploads/manpower/{unique_filename}'

        db.session.commit()
        return jsonify({'success': True, 'id': manpower.id})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

@map_bp.route('/api/manpower/<int:manpower_id>', methods=['GET'])
@login_required
def get_manpower(manpower_id):
    """Get manpower details"""
    manpower = Manpower.query.get_or_404(manpower_id)
    return jsonify({
        'id': manpower.id,
        'name': manpower.name,
        'status': manpower.status
    })

@map_bp.route('/api/manpower/<int:manpower_id>', methods=['DELETE'])
@login_required
def delete_manpower(manpower_id):
    """Delete manpower"""
    try:
        manpower = Manpower.query.get_or_404(manpower_id)
        db.session.delete(manpower)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

@map_bp.route('/api/trucks', methods=['POST'])
@login_required
def save_truck():
    """Save or update truck"""
    from werkzeug.utils import secure_filename
    import os

    from sqlalchemy.exc import IntegrityError
    
    try:
        truck_id = request.form.get('id')
        number = request.form.get('number')
        truck_type = request.form.get('type', '3 Ton')
        status = request.form.get('status', 'available')
        photo = request.files.get('photo')

        if truck_id and truck_id.strip() and truck_id != 'undefined':
            # Update existing
            truck = Truck.query.get(int(truck_id))
            if not truck:
                return jsonify({'success': False, 'error': 'Truck not found'}), 404

            # When editing, only check for duplicates if name is actually changing
            current_name = (truck.name or '').strip()
            new_name = number.strip()
            
            if current_name != new_name:
                # Name is changing - check if another truck has this name
                duplicate = Truck.query.filter(
                    Truck.id != int(truck_id),
                    db.or_(
                        Truck.name == new_name,
                        Truck.truck_number == new_name
                    )
                ).first()
                
                if duplicate:
                    return jsonify({'success': False, 'error': f'Truck with name "{number}" already exists. Please choose a different truck number.'}), 400
            
            # Update all fields
            truck.name = number
            truck.truck_number = number
            truck.truck_type = truck_type
            truck.status = status
            
            print(f"DEBUG: Updated truck fields in memory")
        else:
            # Create new - check if truck with this name or number already exists
            existing_truck = Truck.query.filter(
                db.or_(Truck.name == number, Truck.truck_number == number)
            ).first()
            if existing_truck:
                return jsonify({'success': False, 'error': f'Truck with name "{number}" already exists'}), 400

            truck = Truck(
                name=number,
                truck_number=number,
                truck_type=truck_type,
                status=status
            )
            db.session.add(truck)

        # Handle photo upload
        if photo and photo.filename:
            filename = secure_filename(photo.filename)
            upload_folder = os.path.join('static', 'uploads', 'trucks')
            os.makedirs(upload_folder, exist_ok=True)

            # Create unique filename
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            unique_filename = f"{timestamp}_{filename}"
            file_path = os.path.join(upload_folder, unique_filename)

            photo.save(file_path)
            truck.photo_path = f'/static/uploads/trucks/{unique_filename}'

        db.session.commit()
        return jsonify({'success': True, 'id': truck.id})
    except IntegrityError as e:
        db.session.rollback()
        # Handle unique constraint violation
        if 'UNIQUE constraint failed' in str(e):
            return jsonify({'success': False, 'error': f'Truck with name "{number}" already exists. Please choose a different truck number.'}), 400
        return jsonify({'success': False, 'error': 'Database integrity error'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

@map_bp.route('/api/trucks/<int:truck_id>', methods=['GET'])
@login_required
def get_truck(truck_id):
    """Get truck details"""
    truck = Truck.query.get_or_404(truck_id)
    return jsonify({
        'id': truck.id,
        'name': truck.name,
        'truck_number': truck.truck_number,
        'truck_type': truck.truck_type,
        'status': truck.status
    })

@map_bp.route('/api/trucks/<int:truck_id>', methods=['DELETE'])
@login_required
def delete_truck(truck_id):
    """Delete truck"""
    try:
        truck = Truck.query.get_or_404(truck_id)
        db.session.delete(truck)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

@map_bp.route('/api/locations', methods=['POST'])
@login_required
def save_location():
    """Save or update location"""
    data = request.get_json()

    try:
        if data.get('id'):
            # Update existing
            location = Location.query.get(data['id'])
            if location:
                location.name = data['name']
                location.latitude = data.get('lat')
                location.longitude = data.get('lng')
        else:
            # Create new
            location = Location(
                name=data['name'],
                latitude=data.get('lat'),
                longitude=data.get('lng')
            )
            db.session.add(location)

        db.session.commit()
        return jsonify({'success': True, 'id': location.id})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

@map_bp.route('/api/locations/<int:location_id>', methods=['DELETE'])
@login_required
def delete_location(location_id):
    """Delete location"""
    try:
        location = Location.query.get_or_404(location_id)
        db.session.delete(location)
        db.session.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

@map_bp.route('/api/locations', methods=['GET'])
@login_required
def get_all_locations():
    """Get all locations"""
    locations = Location.query.all()
    return jsonify([{
        'id': loc.id,
        'name': loc.name,
        'latitude': loc.latitude,
        'longitude': loc.longitude
    } for loc in locations])

@map_bp.route('/api/active-jobs')
@login_required
def get_active_jobs():
    """Get all active jobs (Planned, Ongoing, In Progress) with route information"""
    active_jobs = Job.query.filter(
        Job.job_status.in_(['Planned', 'In Progress', 'Ongoing'])
    ).all()

    print(f"DEBUG: Found {len(active_jobs)} active jobs")
    for job in active_jobs:
        print(f"  - {job.job_code}: status={job.job_status}, from={job.route_from}, to={job.route_to}")

    jobs_data = []
    for job in active_jobs:
        # Get coordinates from route_from and route_to locations (case-insensitive matching with trimmed whitespace)
        route_from_location = None
        route_to_location = None

        if job.route_from:
            route_from_trimmed = job.route_from.strip()
            # Try exact match first
            route_from_location = Location.query.filter_by(name=route_from_trimmed).first()
            # If not found, try case-insensitive match with trimmed names
            if not route_from_location:
                route_from_location = Location.query.filter(
                    db.func.lower(db.func.trim(Location.name)) == route_from_trimmed.lower()
                ).first()
            # If still not found, try partial match (location name contains the search term or vice versa)
            if not route_from_location:
                all_locations = Location.query.all()
                for loc in all_locations:
                    loc_name_clean = loc.name.strip().lower()
                    search_clean = route_from_trimmed.lower()
                    if loc_name_clean in search_clean or search_clean in loc_name_clean:
                        route_from_location = loc
                        print(f"INFO: Partial match found for '{job.route_from}' -> '{loc.name}'")
                        break

        if job.route_to:
            route_to_trimmed = job.route_to.strip()
            # Try exact match first
            route_to_location = Location.query.filter_by(name=route_to_trimmed).first()
            # If not found, try case-insensitive match with trimmed names
            if not route_to_location:
                route_to_location = Location.query.filter(
                    db.func.lower(db.func.trim(Location.name)) == route_to_trimmed.lower()
                ).first()
            # If still not found, try partial match (location name contains the search term or vice versa)
            if not route_to_location:
                all_locations = Location.query.all()
                for loc in all_locations:
                    loc_name_clean = loc.name.strip().lower()
                    search_clean = route_to_trimmed.lower()
                    if loc_name_clean in search_clean or search_clean in loc_name_clean:
                        route_to_location = loc
                        print(f"INFO: Partial match found for '{job.route_to}' -> '{loc.name}'")
                        break

        # Log missing locations for debugging
        if job.route_from and not route_from_location:
            print(f"WARNING: Location '{job.route_from}' not found for job {job.job_code}")
        if job.route_to and not route_to_location:
            print(f"WARNING: Location '{job.route_to}' not found for job {job.job_code}")

        if route_from_location and route_to_location:
            if route_from_location.latitude and route_from_location.longitude and route_to_location.latitude and route_to_location.longitude:
                jobs_data.append({
                    'id': job.id,
                    'job_code': job.job_code,
                    'job_status': job.job_status,
                    'route_from': job.route_from,
                    'route_to': job.route_to,
                    'route_from_lat': route_from_location.latitude,
                    'route_from_lng': route_from_location.longitude,
                    'route_to_lat': route_to_location.latitude,
                    'route_to_lng': route_to_location.longitude
                })
            else:
                print(f"WARNING: Missing coordinates for job {job.job_code} route")

    return jsonify(jobs_data)



@map_bp.route('/api/debug/locations')
@login_required
def debug_locations():
    """Debug endpoint to see all locations in the database"""
    locations = Location.query.all()
    jobs_with_routes = Job.query.filter(
        Job.job_status.in_(['Planned', 'In Progress', 'Ongoing']),
        Job.route_from.isnot(None),
        Job.route_to.isnot(None)
    ).all()

    return jsonify({
        'locations': [{
            'id': loc.id,
            'name': loc.name,
            'name_repr': repr(loc.name),  # Shows hidden characters
            'lat': loc.latitude,
            'lng': loc.longitude
        } for loc in locations],
        'jobs_needing_routes': [{
            'job_code': job.job_code,
            'route_from': job.route_from,
            'route_from_repr': repr(job.route_from),  # Shows hidden characters
            'route_to': job.route_to,
            'route_to_repr': repr(job.route_to),  # Shows hidden characters
            'status': job.job_status
        } for job in jobs_with_routes]
    })