from flask import Blueprint, render_template, request, jsonify, redirect, url_for, send_file
from flask_login import login_required, current_user
from vaspsn import db
from vaspsn.models import Job
from vaspsn.services.calculators import calculate_totals
import os
from werkzeug.utils import secure_filename

jobs_bp = Blueprint('jobs', __name__)

UPLOAD_FOLDER = 'uploads/job_attachments'
ALLOWED_EXTENSIONS = {'pdf', 'xlsx', 'xls', 'doc', 'docx', 'jpg', 'jpeg', 'png', 'eml', 'msg'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@jobs_bp.route('/')
@login_required
def list_jobs():
    search = request.args.get('search', '')
    year = request.args.get('year', '')
    month = request.args.get('month', '')
    approved_by = request.args.get('approved_by', '')
    job_type = request.args.get('job_type', '')
    page = request.args.get('page', 1, type=int)
    per_page = 50  # Show 50 jobs per page

    query = Job.query

    if search:
        search_filter = f"%{search}%"
        query = query.filter(
            db.or_(
                Job.job_code.ilike(search_filter),
                Job.reference_number.ilike(search_filter),
                Job.requester.ilike(search_filter),
                Job.approved_by.ilike(search_filter),
                Job.pi_no.ilike(search_filter),
                Job.invoice_no.ilike(search_filter),
                Job.truck_type.ilike(search_filter)
            )
        )

    if approved_by:
        query = query.filter(Job.approved_by.ilike(f"%{approved_by}%"))

    if job_type:
        query = query.filter(Job.job_type == job_type)

    if year:
        query = query.filter(db.extract('year', Job.date) == int(year))

    if month:
        query = query.filter(db.extract('month', Job.date) == int(month))

    # Sort by date descending (newest first), then by ID descending
    query = query.order_by(Job.date.desc(), Job.id.desc())

    # Paginate results
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    jobs = pagination.items

    # Get total count without filters
    total_jobs_count = Job.query.count()

    # Get available years from database
    all_jobs = Job.query.with_entities(db.extract('year', Job.date)).distinct().all()
    available_years = sorted([int(y[0]) for y in all_jobs if y[0]], reverse=True)

    # Get unique approvers for the filter
    all_approvers = Job.query.with_entities(Job.approved_by).distinct().all()
    available_approvers = sorted([a[0] for a in all_approvers if a[0]])

    return render_template('jobs/list.html', jobs=jobs, search=search, selected_year=year, selected_month=month, available_years=available_years, available_approvers=available_approvers, selected_approver=approved_by, selected_job_type=job_type, pagination=pagination, total_jobs_count=total_jobs_count)

@jobs_bp.route('/new', methods=['GET', 'POST'])
@login_required
def new_job():
    if request.method == 'POST':
        from datetime import datetime
        job_data = request.form.to_dict()

        # Handle multiple file uploads
        import json
        supporting_documents = []
        if 'supporting_documents' in request.files:
            files = request.files.getlist('supporting_documents')
            upload_dir = os.path.join(os.getcwd(), UPLOAD_FOLDER)
            os.makedirs(upload_dir, exist_ok=True)

            for file in files:
                if file and file.filename and allowed_file(file.filename):
                    filename = secure_filename(file.filename)
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
                    filename = f"{timestamp}_{filename}"
                    filepath = os.path.join(upload_dir, filename)
                    file.save(filepath)
                    supporting_documents.append(filepath)

        # Convert date string to date object for SQLite
        if job_data.get('date'):
            job_data['date'] = datetime.strptime(job_data['date'], '%Y-%m-%d').date()

        # Convert boolean values properly
        job_data['helper_is_public_holiday'] = job_data.get('helper_is_public_holiday') == 'true'
        job_data['technician_is_public_holiday'] = job_data.get('technician_is_public_holiday') == 'true'
        job_data['is_public_holiday'] = job_data.get('is_public_holiday') == 'true'

        # Clean up empty string values to prevent database errors
        for field in ['truck_qty', 'helper_qty', 'technician_qty', 'entry_qty', 'packing_qty']:
            if job_data.get(field) == '' or job_data.get(field) is None:
                job_data[field] = 0
            else:
                job_data[field] = int(job_data[field])

        # Calculate manpower_qty as sum of helper and technician quantities
        job_data['manpower_qty'] = job_data.get('helper_qty', 0) + job_data.get('technician_qty', 0)

        # Initialize truck fields with defaults before processing
        if 'truck_type' not in job_data or job_data.get('truck_type') == '':
            job_data['truck_type'] = None
        if 'truck_unit_cost' not in job_data:
            job_data['truck_unit_cost'] = 0.0
        if 'truck_unit_selling' not in job_data:
            job_data['truck_unit_selling'] = 0.0
        if 'truck_total_cost' not in job_data:
            job_data['truck_total_cost'] = 0.0
        if 'truck_total_selling' not in job_data:
            job_data['truck_total_selling'] = 0.0

        # Initialize packing material fields with defaults before processing
        if 'packing_qty' not in job_data:
            job_data['packing_qty'] = 0
        if 'packing_unit_cost' not in job_data:
            job_data['packing_unit_cost'] = 0.0
        if 'packing_unit_selling' not in job_data:
            job_data['packing_unit_selling'] = 0.0

        for field in ['other_cost', 'other_revenue', 'detention_charges', 'detention_cost', 'packing_unit_cost', 'packing_unit_selling']:
            if job_data.get(field) == '' or job_data.get(field) is None:
                job_data[field] = 0.0
            else:
                job_data[field] = float(job_data[field])

        # Add detention charges for delivery jobs
        if job_data.get('job_type') == 'Delivery':
            detention_hours = float(job_data.get('detention_hours', 0) or 0)
            job_data['detention_hours'] = detention_hours
            job_data['detention_cost'] = detention_hours * 60
            job_data['detention_charges'] = detention_hours * 60

            # Get entry charges from form (use manual entry if provided)
            entry_qty = int(job_data.get('entry_qty', 0) or 0)
            entry_charges = float(job_data.get('entry_charges', 0) or 0)
            job_data['entry_qty'] = entry_qty
            job_data['entry_charges'] = entry_charges

            # Handle multiple trucks - sum up quantities and consolidate types
            truck_qtys = request.form.getlist('truck_qty[]')
            truck_types = request.form.getlist('truck_type[]')
            truck_sellings = request.form.getlist('truck_unit_selling[]')
            truck_costs = request.form.getlist('truck_unit_cost[]')

            total_truck_qty = 0
            truck_type_list = []
            total_truck_selling = 0
            total_truck_cost = 0

            for qty, ttype, selling, cost in zip(truck_qtys, truck_types, truck_sellings, truck_costs):
                qty_val = int(qty) if qty and qty.strip() else 0
                selling_val = float(selling) if selling and selling.strip() else 0
                cost_val = float(cost) if cost and cost.strip() else (selling_val * 0.75)

                if qty_val > 0 and ttype and ttype.strip():
                    total_truck_qty += qty_val
                    truck_type_list.append(f"{qty_val}x {ttype}")
                    total_truck_selling += qty_val * selling_val
                    total_truck_cost += qty_val * cost_val

            job_data['truck_qty'] = total_truck_qty
            job_data['truck_type'] = ', '.join(truck_type_list) if truck_type_list else None

            # Store total selling/cost values (not averaged)
            job_data['truck_total_selling'] = total_truck_selling
            job_data['truck_total_cost'] = total_truck_cost

            # Unit values are average per truck
            job_data['truck_unit_selling'] = total_truck_selling / total_truck_qty if total_truck_qty > 0 else 0
            job_data['truck_unit_cost'] = total_truck_cost / total_truck_qty if total_truck_qty > 0 else 0

            # Handle packing material for delivery jobs (single values, not arrays)
            packing_qty = int(job_data.get('packing_qty', 0) or 0)
            packing_unit_cost = float(job_data.get('packing_unit_cost', 0) or 0)
            packing_unit_selling = float(job_data.get('packing_unit_selling', 0) or 0)

            job_data['packing_qty'] = packing_qty
            job_data['packing_unit_cost'] = packing_unit_cost
            job_data['packing_unit_selling'] = packing_unit_selling


        # Handle service type specific data - remove fields before creating Job
        if job_data.get('job_type') == 'Storage':
            storage_cost = float(job_data.get('storage_cost', 0) or 0)
            storage_revenue = float(job_data.get('storage_revenue', 0) or 0)
            period_from = job_data.get('storage_period_from', '')
            period_to = job_data.get('storage_period_to', '')

            # Set actual model fields
            job_data['other_cost'] = storage_cost
            job_data['other_revenue'] = storage_revenue

            # Format job_code with period for storage
            if period_from and period_to:
                from datetime import datetime
                from_date = datetime.strptime(period_from, '%Y-%m-%d').strftime('%d %b')
                to_date = datetime.strptime(period_to, '%Y-%m-%d').strftime('%d %b')
                job_data['job_code'] = f"{job_data['job_code']} ({from_date} to {to_date})"
                job_data['storage_description'] = f"Period: {period_from} to {period_to}"

            # Ensure truck fields are set to 0 for storage
            job_data['truck_qty'] = 0
            job_data['truck_type'] = None

        elif job_data.get('job_type') == 'Relocation':
            relocation_cost = float(job_data.get('relocation_cost', 0) or 0)
            relocation_revenue = float(job_data.get('relocation_revenue', 0) or 0)

            # Set actual model fields
            job_data['other_cost'] = relocation_cost
            job_data['other_revenue'] = relocation_revenue
            job_data['storage_description'] = None

            # Ensure truck fields are set to 0 for relocation
            job_data['truck_qty'] = 0
            job_data['truck_type'] = None

        # Remove payment_status from job_data - it's not linked to job_status
        job_data.pop('payment_status', None)

        # Remove ALL form-only fields that don't exist in the model
        job_data.pop('storage_period_from', None)
        job_data.pop('storage_period_to', None)
        job_data.pop('storage_cost', None)
        job_data.pop('storage_revenue', None)
        job_data.pop('relocation_cost', None)
        job_data.pop('relocation_revenue', None)
        job_data.pop('relocation_description', None)
        # Remove array fields from form data
        job_data.pop('truck_qty[]', None)
        job_data.pop('truck_type[]', None)
        job_data.pop('truck_unit_selling[]', None)
        job_data.pop('truck_unit_cost[]', None)

        # Remove direct edit fields (not model columns)
        job_data.pop('fte_total_selling_direct', None)
        job_data.pop('fte_total_cost_direct', None)
        job_data.pop('truck_total_selling_direct', None)
        job_data.pop('truck_total_cost_direct', None)
        job_data.pop('packing_total_selling_direct', None)
        job_data.pop('packing_total_cost_direct', None)

        # Calculate totals
        totals = calculate_totals(job_data)

        # Add calculated totals to job_data
        job_data.update(totals)

        # Extract month bucket from date
        if job_data.get('date'):
            job_data['month_bucket'] = job_data['date'].strftime('%Y-%m')

        job = Job(**job_data)
        if supporting_documents:
            job.supporting_document = json.dumps(supporting_documents)

        # Resource assignments - single selections
        assigned_manpower = request.form.get('assigned_manpower', '').strip()
        assigned_trucks = request.form.get('assigned_trucks', '').strip()

        job.assigned_manpower = assigned_manpower if assigned_manpower else None
        job.assigned_trucks = assigned_trucks if assigned_trucks else None

        db.session.add(job)
        db.session.flush()  # Get the ID before commit

        # Generate service-specific reference number
        prefix_map = {
            'Delivery': 'DEL',
            'Storage': 'STO',
            'Relocation': 'REL'
        }
        prefix = prefix_map.get(job.job_type, 'JOB')
        job.reference_number = f'{prefix}-{str(job.id).zfill(5)}'
        db.session.commit()

        return redirect(url_for('jobs.list_jobs'))

    return render_template('jobs/form.html')

@jobs_bp.route('/<int:job_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_job(job_id):
    from datetime import datetime
    job = Job.query.get_or_404(job_id)

    if request.method == 'POST':
        job_data = request.form.to_dict()

        # Handle multiple file uploads - append to existing
        import json
        if 'supporting_documents' in request.files:
            files = request.files.getlist('supporting_documents')
            upload_dir = os.path.join(os.getcwd(), UPLOAD_FOLDER)
            os.makedirs(upload_dir, exist_ok=True)

            # Get existing documents
            existing_docs = json.loads(job.supporting_document) if job.supporting_document else []

            for file in files:
                if file and file.filename and allowed_file(file.filename):
                    filename = secure_filename(file.filename)
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
                    filename = f"{timestamp}_{filename}"
                    filepath = os.path.join(upload_dir, filename)
                    file.save(filepath)
                    existing_docs.append(filepath)

            if existing_docs:
                job_data['supporting_document'] = json.dumps(existing_docs)

        # Convert date string to date object for SQLite
        if job_data.get('date'):
            job_data['date'] = datetime.strptime(job_data['date'], '%Y-%m-%d').date()

        # Convert boolean values properly
        job_data['helper_is_public_holiday'] = job_data.get('helper_is_public_holiday') == 'true'
        job_data['technician_is_public_holiday'] = job_data.get('technician_is_public_holiday') == 'true'
        job_data['is_public_holiday'] = job_data.get('is_public_holiday') == 'true'

        # Clean up empty string values to prevent database errors
        for field in ['truck_qty', 'helper_qty', 'technician_qty', 'entry_qty', 'packing_qty']:
            if job_data.get(field) == '' or job_data.get(field) is None:
                job_data[field] = 0
            else:
                job_data[field] = int(job_data[field])

        # Calculate manpower_qty as sum of helper and technician quantities
        job_data['manpower_qty'] = job_data.get('helper_qty', 0) + job_data.get('technician_qty', 0)

        # Initialize truck fields with defaults before processing
        if 'truck_type' not in job_data or job_data.get('truck_type') == '':
            job_data['truck_type'] = None
        if 'truck_unit_cost' not in job_data:
            job_data['truck_unit_cost'] = 0.0
        if 'truck_unit_selling' not in job_data:
            job_data['truck_unit_selling'] = 0.0
        if 'truck_total_cost' not in job_data:
            job_data['truck_total_cost'] = 0.0
        if 'truck_total_selling' not in job_data:
            job_data['truck_total_selling'] = 0.0

        # Initialize packing material fields with defaults before processing
        if 'packing_qty' not in job_data:
            job_data['packing_qty'] = 0
        if 'packing_unit_cost' not in job_data:
            job_data['packing_unit_cost'] = 0.0
        if 'packing_unit_selling' not in job_data:
            job_data['packing_unit_selling'] = 0.0

        for field in ['other_cost', 'other_revenue', 'detention_charges', 'detention_cost', 'packing_unit_cost', 'packing_unit_selling']:
            if job_data.get(field) == '' or job_data.get(field) is None:
                job_data[field] = 0.0
            else:
                job_data[field] = float(job_data[field])

        # Add detention charges for delivery jobs
        if job_data.get('job_type') == 'Delivery':
            detention_hours = float(job_data.get('detention_hours', 0) or 0)
            job_data['detention_hours'] = detention_hours
            job_data['detention_cost'] = detention_hours * 60
            job_data['detention_charges'] = detention_hours * 60

            # Get entry charges from form (use manual entry if provided)
            entry_qty = int(job_data.get('entry_qty', 0) or 0)
            entry_charges = float(job_data.get('entry_charges', 0) or 0)
            job_data['entry_qty'] = entry_qty
            job_data['entry_charges'] = entry_charges

            # Handle multiple trucks - sum up quantities and consolidate types
            truck_qtys = request.form.getlist('truck_qty[]')
            truck_types = request.form.getlist('truck_type[]')
            truck_sellings = request.form.getlist('truck_unit_selling[]')
            truck_costs = request.form.getlist('truck_unit_cost[]')

            total_truck_qty = 0
            truck_type_list = []
            total_truck_selling = 0
            total_truck_cost = 0

            for qty, ttype, selling, cost in zip(truck_qtys, truck_types, truck_sellings, truck_costs):
                qty_val = int(qty) if qty and qty.strip() else 0
                selling_val = float(selling) if selling and selling.strip() else 0
                cost_val = float(cost) if cost and cost.strip() else (selling_val * 0.75)

                if qty_val > 0 and ttype and ttype.strip():
                    total_truck_qty += qty_val
                    truck_type_list.append(f"{qty_val}x {ttype}")
                    total_truck_selling += qty_val * selling_val
                    total_truck_cost += qty_val * cost_val

            job_data['truck_qty'] = total_truck_qty
            job_data['truck_type'] = ', '.join(truck_type_list) if truck_type_list else None

            # Store total selling/cost values (not averaged)
            job_data['truck_total_selling'] = total_truck_selling
            job_data['truck_total_cost'] = total_truck_cost

            # Unit values are average per truck
            job_data['truck_unit_selling'] = total_truck_selling / total_truck_qty if total_truck_qty > 0 else 0
            job_data['truck_unit_cost'] = total_truck_cost / total_truck_qty if total_truck_qty > 0 else 0

            # Handle packing material for delivery jobs (single values, not arrays)
            packing_qty = int(job_data.get('packing_qty', 0) or 0)
            packing_unit_cost = float(job_data.get('packing_unit_cost', 0) or 0)
            packing_unit_selling = float(job_data.get('packing_unit_selling', 0) or 0)

            job_data['packing_qty'] = packing_qty
            job_data['packing_unit_cost'] = packing_unit_cost
            job_data['packing_unit_selling'] = packing_unit_selling

        # Handle service type specific data - remove fields before updating Job
        if job_data.get('job_type') == 'Storage':
            storage_cost = float(job_data.get('storage_cost', 0) or 0)
            storage_revenue = float(job_data.get('storage_revenue', 0) or 0)
            period_from = job_data.get('storage_period_from', '')
            period_to = job_data.get('storage_period_to', '')

            # Set actual model fields
            job_data['other_cost'] = storage_cost
            job_data['other_revenue'] = storage_revenue

            # Store period in storage_description without modifying job_code
            if period_from and period_to:
                job_data['storage_description'] = f"Period: {period_from} to {period_to}"

            # Only clear truck fields if changing from another type
            if job.job_type != 'Storage':
                job_data['truck_qty'] = 0
                job_data['truck_type'] = None

        elif job_data.get('job_type') == 'Relocation':
            relocation_cost = float(job_data.get('relocation_cost', 0) or 0)
            relocation_revenue = float(job_data.get('relocation_revenue', 0) or 0)

            # Set actual model fields
            job_data['other_cost'] = relocation_cost
            job_data['other_revenue'] = relocation_revenue
            job_data['storage_description'] = None

            # Only clear truck fields if changing from another type
            if job.job_type != 'Relocation':
                job_data['truck_qty'] = 0
                job_data['truck_type'] = None

        # Remove payment_status from job_data - it's not linked to job_status
        job_data.pop('payment_status', None)

        # Handle direct revenue/cost allocation fields (override calculated values)
        fte_total_selling_direct = job_data.pop('fte_total_selling', None)
        fte_total_cost_direct = job_data.pop('fte_total_cost', None)
        truck_total_selling_direct = job_data.pop('truck_total_selling_direct', None)
        truck_total_cost_direct = job_data.pop('truck_total_cost_direct', None)
        packing_total_selling_direct = job_data.pop('packing_total_selling', None)
        packing_total_cost_direct = job_data.pop('packing_total_cost', None)
        technician_total_selling_direct = job_data.pop('technician_total_selling', None)
        technician_total_cost_direct = job_data.pop('technician_total_cost', None)
        entry_revenue_direct = job_data.pop('entry_revenue', None)
        entry_cost_direct = job_data.pop('entry_cost', None)

        # Remove ALL form-only fields that don't exist in the model
        job_data.pop('storage_period_from', None)
        job_data.pop('storage_period_to', None)
        job_data.pop('storage_cost', None)
        job_data.pop('storage_revenue', None)
        job_data.pop('relocation_cost', None)
        job_data.pop('relocation_revenue', None)
        job_data.pop('relocation_description', None)
        # Remove array fields from form data
        job_data.pop('truck_qty[]', None)
        job_data.pop('truck_type[]', None)
        job_data.pop('truck_unit_selling[]', None)
        job_data.pop('truck_unit_cost[]', None)


        # Calculate totals
        totals = calculate_totals(job_data)

        # Override with direct values if provided
        if fte_total_selling_direct is not None and fte_total_selling_direct != '':
            totals['fte_total_selling'] = float(fte_total_selling_direct)
        if fte_total_cost_direct is not None and fte_total_cost_direct != '':
            totals['fte_total_cost'] = float(fte_total_cost_direct)
        if truck_total_selling_direct is not None and truck_total_selling_direct != '':
            totals['truck_total_selling'] = float(truck_total_selling_direct)
        if truck_total_cost_direct is not None and truck_total_cost_direct != '':
            totals['truck_total_cost'] = float(truck_total_cost_direct)
        if packing_total_selling_direct is not None and packing_total_selling_direct != '':
            totals['packing_total_selling'] = float(packing_total_selling_direct)
        if packing_total_cost_direct is not None and packing_total_cost_direct != '':
            totals['packing_total_cost'] = float(packing_total_cost_direct)
        if technician_total_selling_direct is not None and technician_total_selling_direct != '':
            totals['technician_total_selling'] = float(technician_total_selling_direct)
        if technician_total_cost_direct is not None and technician_total_cost_direct != '':
            totals['technician_total_cost'] = float(technician_total_cost_direct)
        if entry_revenue_direct is not None and entry_revenue_direct != '':
            totals['entry_revenue'] = float(entry_revenue_direct)
        if entry_cost_direct is not None and entry_cost_direct != '':
            totals['entry_cost'] = float(entry_cost_direct)

        # Recalculate totals
        totals['selling_total'] = (totals.get('fte_total_selling', 0) or 0) + (totals.get('truck_total_selling', 0) or 0) + (totals.get('packing_total_selling', 0) or 0) + (totals.get('technician_total_selling', 0) or 0) + (totals.get('entry_revenue', 0) or 0) + float(job_data.get('detention_charges', 0) or 0) + float(job_data.get('other_revenue', 0) or 0)
        totals['cost_total'] = (totals.get('fte_total_cost', 0) or 0) + (totals.get('truck_total_cost', 0) or 0) + (totals.get('packing_total_cost', 0) or 0) + (totals.get('technician_total_cost', 0) or 0) + (totals.get('entry_cost', 0) or 0) + float(job_data.get('detention_cost', 0) or 0) + float(job_data.get('other_cost', 0) or 0)
        totals['gross_margin'] = totals['selling_total'] - totals['cost_total']
        totals['margin_pct'] = (totals['gross_margin'] / totals['selling_total'] * 100) if totals['selling_total'] > 0 else 0

        # Update job with calculated values
        for key, value in totals.items():
            setattr(job, key, value)

        # Also update the individual component totals from job_data
        job.helper_unit_cost = job_data.get('helper_unit_cost', 100)
        job.helper_unit_selling = job_data.get('helper_unit_selling', 250)
        job.technician_unit_cost = job_data.get('technician_unit_cost', 300)
        job.technician_unit_selling = job_data.get('technician_unit_selling', 500)


        # Extract month bucket from date
        if job_data.get('date'):
            job_data['month_bucket'] = job_data['date'].strftime('%Y-%m')

        # Update job
        for key, value in job_data.items():
            setattr(job, key, value)

        # Resource assignments - single selections
        assigned_manpower = request.form.get('assigned_manpower', '').strip()
        assigned_trucks = request.form.get('assigned_trucks', '').strip()

        job.assigned_manpower = assigned_manpower if assigned_manpower else None
        job.assigned_trucks = assigned_trucks if assigned_trucks else None


        # Ensure reference number exists with service-specific prefix
        if not job.reference_number:
            prefix_map = {
                'Delivery': 'DEL',
                'Storage': 'STO',
                'Relocation': 'REL'
            }
            prefix = prefix_map.get(job.job_type, 'JOB')
            job.reference_number = f'{prefix}-{str(job.id).zfill(5)}'

        db.session.commit()

        return redirect(url_for('jobs.list_jobs'))

    # Fetch unique approvers for the edit form's dropdown
    all_approvers = Job.query.with_entities(Job.approved_by).distinct().all()
    available_approvers = sorted([a[0] for a in all_approvers if a[0]])

    return render_template('jobs/form.html', job=job, available_approvers=available_approvers)

@jobs_bp.route('/bulk-update-revenue', methods=['POST'])
@login_required
def bulk_update_revenue():
    """Bulk update revenue allocation for multiple jobs"""
    from flask import flash
    from sqlalchemy import extract

    select_all_pages = request.form.get('select_all_pages', '') == 'true'

    if select_all_pages:
        query = Job.query.filter(Job.return_of_job_id.is_(None))
        job_ids = [job.id for job in query.all()]
    else:
        job_ids = request.form.getlist('job_ids')
        if not job_ids:
            flash('No jobs selected for update.', 'error')
            return redirect(url_for('jobs.list_jobs'))
        job_ids = [int(jid) for jid in job_ids]

    if not job_ids:
        flash('No jobs found.', 'error')
        return redirect(url_for('jobs.list_jobs'))

    action = request.form.get('action', 'set')
    jobs = Job.query.filter(Job.id.in_(job_ids)).all()
    updated_count = 0

    if action == 'move':
        move_from = request.form.get('move_from', '')
        move_to = request.form.get('move_to', '')

        if not move_from or not move_to:
            flash('Please select both source and target fields for moving values.', 'error')
            return redirect(url_for('jobs.list_jobs'))

        if move_from == move_to:
            flash('Source and target cannot be the same.', 'error')
            return redirect(url_for('jobs.list_jobs'))

        field_map = {
            'fte_revenue': 'fte_total_selling',
            'fte_cost': 'fte_total_cost',
            'truck_revenue': 'truck_total_selling',
            'truck_cost': 'truck_total_cost',
            'packing_revenue': 'packing_total_selling',
            'packing_cost': 'packing_total_cost',
            'detention': 'detention_charges',
            'detention_cost': 'detention_cost',
            'entry_fee': 'entry_charges',
            'entry_cost': 'entry_cost',
            'technician_revenue': 'technician_total_selling',
            'technician_cost': 'technician_total_cost',
        }

        source_field = field_map.get(move_from)
        target_field = field_map.get(move_to)

        for job in jobs:
            source_value = getattr(job, source_field) or 0
            target_value = getattr(job, target_field) or 0

            setattr(job, target_field, target_value + source_value)
            setattr(job, source_field, 0)

            job.selling_total = (job.fte_total_selling or 0) + (job.truck_total_selling or 0) + (job.packing_total_selling or 0) + (job.technician_total_selling or 0) + (job.entry_revenue or 0) + (job.detention_charges or 0) + (job.other_revenue or 0)
            job.cost_total = (job.fte_total_cost or 0) + (job.truck_total_cost or 0) + (job.packing_total_cost or 0) + (job.technician_total_cost or 0) + (job.entry_cost or 0) + (job.detention_cost or 0) + (job.other_cost or 0)
            job.gross_margin = job.selling_total - job.cost_total
            job.margin_pct = (job.gross_margin / job.selling_total * 100) if job.selling_total > 0 else 0
            updated_count += 1

        db.session.commit()
        flash(f'Successfully moved values from {move_from.replace("_", " ").title()} to {move_to.replace("_", " ").title()} for {updated_count} job(s).', 'success')

    else:
        fte_selling = request.form.get('fte_total_selling', '').strip()
        fte_cost = request.form.get('fte_total_cost', '').strip()
        truck_selling = request.form.get('truck_total_selling', '').strip()
        truck_cost = request.form.get('truck_total_cost', '').strip()
        packing_selling = request.form.get('packing_total_selling', '').strip()
        packing_cost = request.form.get('packing_total_cost', '').strip()

        for job in jobs:
            updated = False

            if fte_selling:
                job.fte_total_selling = float(fte_selling)
                updated = True
            if fte_cost:
                job.fte_total_cost = float(fte_cost)
                updated = True
            if truck_selling:
                job.truck_total_selling = float(truck_selling)
                updated = True
            if truck_cost:
                job.truck_total_cost = float(truck_cost)
                updated = True
            if packing_selling:
                job.packing_total_selling = float(packing_selling)
                updated = True
            if packing_cost:
                job.packing_total_cost = float(packing_cost)
                updated = True

            if updated:
                job.selling_total = (job.fte_total_selling or 0) + (job.truck_total_selling or 0) + (job.packing_total_selling or 0) + (job.technician_total_selling or 0) + (job.entry_revenue or 0) + (job.detention_charges or 0) + (job.other_revenue or 0)
                job.cost_total = (job.fte_total_cost or 0) + (job.truck_total_cost or 0) + (job.packing_total_cost or 0) + (job.technician_total_cost or 0) + (job.entry_cost or 0) + (job.detention_cost or 0) + (job.other_cost or 0)
                job.gross_margin = job.selling_total - job.cost_total
                job.margin_pct = (job.gross_margin / job.selling_total * 100) if job.selling_total > 0 else 0
                updated_count += 1

        db.session.commit()
        flash(f'Successfully updated revenue allocation for {updated_count} job(s).', 'success')

    return redirect(url_for('jobs.list_jobs'))

@jobs_bp.route('/<int:job_id>/duplicate', methods=['GET'])
@login_required
def duplicate_job(job_id):
    """Duplicate a job for return trip - creates a new job with same details"""
    original_job = Job.query.get_or_404(job_id)

    # Create a new job with the same details
    job_data = {
        'date': original_job.date,
        'job_code': f"{original_job.job_code}-RETURN",
        'client': original_job.client,
        'requester': original_job.requester,
        'approved_by': original_job.approved_by,
        'tracking_no': original_job.tracking_no,
        'job_type': original_job.job_type,
        'return_of_job_id': original_job.id,  # Mark as return trip
        'helper_qty': original_job.helper_qty,
        'helper_unit_cost': float(original_job.helper_unit_cost) if original_job.helper_unit_cost else 100,
        'helper_unit_selling': float(original_job.helper_unit_selling) if original_job.helper_unit_selling else 250,
        'technician_qty': original_job.technician_qty,
        'technician_unit_cost': float(original_job.technician_unit_cost) if original_job.technician_unit_cost else 300,
        'technician_unit_selling': float(original_job.technician_unit_selling) if original_job.technician_unit_selling else 500,
        'manpower_qty': original_job.manpower_qty,
        'fte_unit_cost': float(original_job.fte_unit_cost) if original_job.fte_unit_cost else 0,
        'fte_selling': float(original_job.fte_selling) if original_job.fte_selling else 0,
        'truck_qty': original_job.truck_qty,
        'truck_type': original_job.truck_type,
        'truck_unit_cost': float(original_job.truck_unit_cost) if original_job.truck_unit_cost else 0,
        'truck_unit_selling': float(original_job.truck_unit_selling) if original_job.truck_unit_selling else 0,
        'helper_is_public_holiday': original_job.helper_is_public_holiday,
        'technician_is_public_holiday': original_job.technician_is_public_holiday,
        'is_public_holiday': original_job.is_public_holiday,
        'detention_hours': float(original_job.detention_hours) if original_job.detention_hours else 0,
        'detention_charges': float(original_job.detention_charges) if original_job.detention_charges else 0,
        'entry_qty': original_job.entry_qty if original_job.entry_qty else 0,
        'entry_charges': float(original_job.entry_charges) if original_job.entry_charges else 0,
        'other_cost': float(original_job.other_cost) if original_job.other_cost else 0,
        'other_revenue': float(original_job.other_revenue) if original_job.other_revenue else 0,
        'storage_description': original_job.storage_description,
        'pi_no': original_job.pi_no,
        'pi_approval': 'Pending',
        'invoice_no': None,
        'job_status': 'Planned',
        # Add packing material fields from original job
        'packing_qty': original_job.packing_qty,
        'packing_unit_cost': float(original_job.packing_unit_cost) if original_job.packing_unit_cost else 0.0,
        'packing_unit_selling': float(original_job.packing_unit_selling) if original_job.packing_unit_selling else 0.0,
    }

    # Calculate totals
    totals = calculate_totals(job_data)
    job_data.update(totals)

    # Extract month bucket from date
    if job_data.get('date'):
        job_data['month_bucket'] = job_data['date'].strftime('%Y-%m')

    new_job = Job(**job_data)
    db.session.add(new_job)
    db.session.flush()

    # Use the same reference number as the original job
    new_job.reference_number = original_job.reference_number
    db.session.commit()

    return redirect(url_for('jobs.edit_job', job_id=new_job.id))

@jobs_bp.route('/<int:job_id>/delete', methods=['POST'])
@login_required
def delete_job(job_id):
    from sqlalchemy import text
    job = Job.query.get_or_404(job_id)

    # Helper function to convert Decimal to float
    def to_float(val):
        return float(val) if val is not None else 0.0

    # Backup job to deleted_jobs table
    db.session.execute(text('''
        INSERT INTO deleted_jobs (
            original_job_id, date, job_code, job_type,
            manpower_qty, manpower_type, is_public_holiday,
            fte_unit_cost, fte_unit_selling, fte_total_cost, fte_total_selling,
            truck_qty, truck_type, truck_unit_cost, truck_unit_selling,
            truck_total_cost, truck_total_selling, other_cost, other_revenue,
            detention_charges, entry_charges, cost_total, selling_total,
            gross_margin, gross_margin_percentage, requester, approved_by,
            client, pi_approval, pi_no, invoice_no, month_bucket, job_status,
            reference_number, detention_hours, return_of_job_id,
            technician_qty, technician_unit_cost, technician_unit_selling,
            technician_is_public_holiday, deleted_by,
            packing_qty, packing_unit_cost, packing_unit_selling, packing_total_cost, packing_total_selling
        ) VALUES (
            :id, :date, :job_code, :job_type,
            :manpower_qty, :manpower_type, :is_public_holiday,
            :fte_unit_cost, :fte_unit_selling, :fte_total_cost, :fte_total_selling,
            :truck_qty, :truck_type, :truck_unit_cost, :truck_unit_selling,
            :truck_total_cost, :truck_total_selling, :other_cost, :other_revenue,
            :detention_charges, :entry_charges, :cost_total, :selling_total,
            :gross_margin, :gross_margin_percentage, :requester, :approved_by,
            :client, :pi_approval, :pi_no, :invoice_no, :month_bucket, :job_status,
            :reference_number, :detention_hours, :return_of_job_id,
            :technician_qty, :technician_unit_cost, :technician_unit_selling,
            :technician_is_public_holiday, :deleted_by,
            :packing_qty, :packing_unit_cost, :packing_unit_selling, :packing_total_cost, :packing_total_selling
        )
    '''), {
        'id': job.id, 'date': job.date, 'job_code': job.job_code,
        'job_type': job.job_type,
        'manpower_qty': job.manpower_qty, 'manpower_type': job.manpower_type,
        'is_public_holiday': job.is_public_holiday,
        'fte_unit_cost': to_float(job.fte_unit_cost), 'fte_unit_selling': to_float(job.fte_selling),
        'fte_total_cost': to_float(job.fte_total_cost), 'fte_total_selling': to_float(job.fte_total_selling),
        'truck_qty': job.truck_qty, 'truck_type': job.truck_type,
        'truck_unit_cost': to_float(job.truck_unit_cost), 'truck_unit_selling': to_float(job.truck_unit_selling),
        'truck_total_cost': to_float(job.truck_total_cost), 'truck_total_selling': to_float(job.truck_total_selling),
        'other_cost': to_float(job.other_cost), 'other_revenue': to_float(job.other_revenue),
        'detention_charges': to_float(job.detention_charges), 'entry_charges': to_float(job.entry_charges),
        'cost_total': to_float(job.cost_total), 'selling_total': to_float(job.selling_total),
        'gross_margin': to_float(job.gross_margin), 'gross_margin_percentage': to_float(job.margin_pct),
        'requester': job.requester, 'approved_by': job.approved_by,
        'client': job.client, 'pi_approval': job.pi_approval,
        'pi_no': job.pi_no, 'invoice_no': job.invoice_no,
        'month_bucket': job.month_bucket, 'job_status': job.job_status,
        'reference_number': job.reference_number, 'detention_hours': to_float(job.detention_hours),
        'return_of_job_id': job.return_of_job_id,
        'technician_qty': job.technician_qty, 'technician_unit_cost': to_float(job.technician_unit_cost),
        'technician_unit_selling': to_float(job.technician_unit_selling),
        'technician_is_public_holiday': job.technician_is_public_holiday,
        'deleted_by': current_user.email,
        # Add packing material fields to backup
        'packing_qty': job.packing_qty,
        'packing_unit_cost': to_float(job.packing_unit_cost),
        'packing_unit_selling': to_float(job.packing_unit_selling),
        'packing_total_cost': to_float(job.packing_total_cost),
        'packing_total_selling': to_float(job.packing_total_selling),
    })

    # First, delete any return trips that reference this job
    return_trips = Job.query.filter_by(return_of_job_id=job_id).all()
    for return_trip in return_trips:
        # Backup return trip as well
        db.session.execute(text('''
            INSERT INTO deleted_jobs (
                original_job_id, date, job_code, job_type,
                manpower_qty, manpower_type, is_public_holiday,
                fte_unit_cost, fte_unit_selling, fte_total_cost, fte_total_selling,
                truck_qty, truck_type, truck_unit_cost, truck_unit_selling,
                truck_total_cost, truck_total_selling, other_cost, other_revenue,
                detention_charges, entry_charges, cost_total, selling_total,
                gross_margin, gross_margin_percentage, requester, approved_by,
                client, pi_approval, pi_no, invoice_no, month_bucket, job_status,
                reference_number, detention_hours, return_of_job_id,
                technician_qty, technician_unit_cost, technician_unit_selling,
                technician_is_public_holiday, deleted_by,
                packing_qty, packing_unit_cost, packing_unit_selling, packing_total_cost, packing_total_selling
            ) VALUES (
                :id, :date, :job_code, :job_type,
                :manpower_qty, :manpower_type, :is_public_holiday,
                :fte_unit_cost, :fte_unit_selling, :fte_total_cost, :fte_total_selling,
                :truck_qty, :truck_type, :truck_unit_cost, :truck_unit_selling,
                :truck_total_cost, :truck_total_selling, :other_cost, :other_revenue,
                :detention_charges, :entry_charges, :cost_total, :selling_total,
                :gross_margin, :gross_margin_percentage, :requester, :approved_by,
                :client, :pi_approval, :pi_no, :invoice_no, :month_bucket, :job_status,
                :reference_number, :detention_hours, :return_of_job_id,
                :technician_qty, :technician_unit_cost, :technician_unit_selling,
                :technician_is_public_holiday, :deleted_by,
                :packing_qty, :packing_unit_cost, :packing_unit_selling, :packing_total_cost, :packing_total_selling
            )
        '''), {
            'id': return_trip.id, 'date': return_trip.date, 'job_code': return_trip.job_code,
            'job_type': return_trip.job_type,
            'manpower_qty': return_trip.manpower_qty, 'manpower_type': return_trip.manpower_type,
            'is_public_holiday': return_trip.is_public_holiday,
            'fte_unit_cost': to_float(return_trip.fte_unit_cost), 'fte_unit_selling': to_float(return_trip.fte_selling),
            'fte_total_cost': to_float(return_trip.fte_total_cost), 'fte_total_selling': to_float(return_trip.fte_total_selling),
            'truck_qty': return_trip.truck_qty, 'truck_type': return_trip.truck_type,
            'truck_unit_cost': to_float(return_trip.truck_unit_cost), 'truck_unit_selling': to_float(return_trip.truck_unit_selling),
            'truck_total_cost': to_float(return_trip.truck_total_cost), 'truck_total_selling': to_float(return_trip.truck_total_selling),
            'other_cost': to_float(return_trip.other_cost), 'other_revenue': to_float(return_trip.other_revenue),
            'detention_charges': to_float(return_trip.detention_charges), 'entry_charges': to_float(return_trip.entry_charges),
            'cost_total': to_float(return_trip.cost_total), 'selling_total': to_float(return_trip.selling_total),
            'gross_margin': to_float(return_trip.gross_margin), 'gross_margin_percentage': to_float(return_trip.margin_pct),
            'requester': return_trip.requester, 'approved_by': return_trip.approved_by,
            'client': return_trip.client, 'pi_approval': return_trip.pi_approval,
            'pi_no': return_trip.pi_no, 'invoice_no': return_trip.invoice_no,
            'month_bucket': return_trip.month_bucket, 'job_status': return_trip.job_status,
            'reference_number': return_trip.reference_number, 'detention_hours': to_float(return_trip.detention_hours),
            'return_of_job_id': return_trip.return_of_job_id,
            'technician_qty': return_trip.technician_qty, 'technician_unit_cost': to_float(return_trip.technician_unit_cost),
            'technician_unit_selling': to_float(return_trip.technician_unit_selling),
            'technician_is_public_holiday': return_trip.technician_is_public_holiday,
            'deleted_by': current_user.email,
            # Add packing material fields to backup
            'packing_qty': return_trip.packing_qty,
            'packing_unit_cost': to_float(return_trip.packing_unit_cost),
            'packing_unit_selling': to_float(return_trip.packing_unit_selling),
            'packing_total_cost': to_float(return_trip.packing_total_cost),
            'packing_total_selling': to_float(return_trip.packing_total_selling),
        })
        db.session.delete(return_trip)

    # Then delete the job itself
    db.session.delete(job)
    db.session.commit()
    return redirect(url_for('jobs.list_jobs'))

@jobs_bp.route('/<int:job_id>/view-documents')
@login_required
def view_combined_documents(job_id):
    """View/download all supporting documents - combines PDFs and images, lists other files"""
    import json
    from PyPDF2 import PdfMerger
    from PIL import Image
    from io import BytesIO
    import tempfile
    from flask import render_template_string

    job = Job.query.get_or_404(job_id)
    if not job.supporting_document:
        return "No documents found", 404

    try:
        file_paths = json.loads(job.supporting_document)
    except:
        # Handle old single-file format
        file_paths = [job.supporting_document]

    # Separate files by type
    pdf_image_files = []
    other_files = []

    for filepath in file_paths:
        if not os.path.exists(filepath):
            continue
        file_ext = filepath.lower().split('.')[-1]
        filename = os.path.basename(filepath)

        if file_ext in ['pdf', 'jpg', 'jpeg', 'png']:
            pdf_image_files.append((filepath, file_ext, filename))
        else:
            other_files.append((filepath, file_ext, filename))

    # If only other files (Excel, Word), show download links
    if not pdf_image_files and other_files:
        html = f'''
        <!DOCTYPE html>
        <html>
        <head>
            <title>Job {job_id} Documents</title>
            <script src="https://cdn.tailwindcss.com"></script>
        </head>
        <body class="bg-gray-100 p-8">
            <div class="max-w-2xl mx-auto bg-white rounded-lg shadow p-6">
                <h2 class="text-2xl font-bold mb-4">Job {job_id} - Supporting Documents</h2>
                <p class="text-gray-600 mb-4">The following documents are available for download:</p>
                <ul class="space-y-2">
        '''
        for filepath, ext, filename in other_files:
            # Create download route for individual files
            html += f'<li><a href="/jobs/{job_id}/download-document/{filename}" class="text-blue-600 hover:underline">{filename}</a> <span class="text-gray-500 text-sm">({ext.upper()})</span></li>'
        html += '''
                </ul>
                <div class="mt-6">
                    <a href="/payments/" class="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700">Back to Payments</a>
                </div>
            </div>
        </body>
        </html>
        '''
        return render_template_string(html)

    # Combine PDFs and images
    merger = PdfMerger()
    temp_files = []

    try:
        for filepath, file_ext, filename in pdf_image_files:
            if file_ext == 'pdf':
                merger.append(filepath)
            elif file_ext in ['jpg', 'jpeg', 'png']:
                img = Image.open(filepath)
                if img.mode != 'RGB':
                    img = img.convert('RGB')
                temp_pdf = tempfile.NamedTemporaryFile(delete=False, suffix='.pdf')
                temp_files.append(temp_pdf.name)
                img.save(temp_pdf.name, 'PDF')
                merger.append(temp_pdf.name)

        output = BytesIO()
        merger.write(output)
        merger.close()
        output.seek(0)

        # Clean up temp files
        for temp_file in temp_files:
            try:
                os.unlink(temp_file)
            except:
                pass

        # If there are also other files, show a page with combined PDF and download links
        if other_files:
            # Save combined PDF temporarily
            combined_pdf_path = os.path.join(os.getcwd(), 'uploads/job_attachments', f'combined_{job_id}.pdf')
            with open(combined_pdf_path, 'wb') as f:
                f.write(output.getvalue())

            html = f'''
            <!DOCTYPE html>
            <html>
            <head>
                <title>Job {job_id} Documents</title>
                <script src="https://cdn.tailwindcss.com"></script>
            </head>
            <body class="bg-gray-100 p-8">
                <div class="max-w-4xl mx-auto bg-white rounded-lg shadow p-6">
                    <h2 class="text-2xl font-bold mb-4">Job {job_id} - Supporting Documents</h2>
                    <div class="mb-6">
                        <h3 class="text-lg font-semibold mb-2">Combined PDF (Images & PDFs)</h3>
                        <iframe src="/jobs/{job_id}/download-combined-pdf" class="w-full h-96 border rounded"></iframe>
                    </div>
                    <div>
                        <h3 class="text-lg font-semibold mb-2">Additional Files (Excel, Word, etc.)</h3>
                        <ul class="space-y-2">
            '''
            for filepath, ext, filename in other_files:
                html += f'<li><a href="/jobs/{job_id}/download-document/{filename}" class="text-blue-600 hover:underline">{filename}</a> <span class="text-gray-500 text-sm">({ext.upper()})</span></li>'
            html += '''
                        </ul>
                    </div>
                    <div class="mt-6">
                        <a href="/payments/" class="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700">Back to Payments</a>
                    </div>
                </div>
            </body>
            </html>
            '''
            return render_template_string(html)

        return send_file(
            output,
            mimetype='application/pdf',
            as_attachment=False,
            download_name=f'job_{job_id}_documents.pdf'
        )
    except Exception as e:
        return f"Error processing documents: {str(e)}", 500

@jobs_bp.route('/<int:job_id>/download-document/<filename>')
@login_required
def download_document(job_id, filename):
    """Download individual document file"""
    import json
    job = Job.query.get_or_404(job_id)
    if not job.supporting_document:
        return "No documents found", 404

    try:
        file_paths = json.loads(job.supporting_document)
    except:
        file_paths = [job.supporting_document]

    # Find the file
    for filepath in file_paths:
        if os.path.basename(filepath) == filename:
            return send_file(filepath, as_attachment=True, download_name=filename)

    return "File not found", 404

@jobs_bp.route('/<int:job_id>/download-combined-pdf')
@login_required
def download_combined_pdf(job_id):
    """Download the combined PDF file"""
    combined_pdf_path = os.path.join(os.getcwd(), 'uploads/job_attachments', f'combined_{job_id}.pdf')
    if os.path.exists(combined_pdf_path):
        return send_file(combined_pdf_path, mimetype='application/pdf', as_attachment=False)
    return "Combined PDF not found", 404

@jobs_bp.route('/delete-all', methods=['POST'])
@login_required
def delete_all_jobs():
    """Delete all jobs with passcode verification"""
    data = request.get_json()
    passcode = data.get('passcode')

    # Verify passcode
    if passcode != '240986':
        return jsonify({'success': False, 'message': 'Invalid passcode'}), 403

    try:
        # Count jobs before deletion
        job_count = Job.query.count()

        # Delete all jobs
        Job.query.delete()
        db.session.commit()

        return jsonify({
            'success': True,
            'message': f'Successfully deleted {job_count} jobs'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'Error deleting jobs: {str(e)}'
        }), 500