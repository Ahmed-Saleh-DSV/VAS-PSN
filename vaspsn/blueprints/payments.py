from flask import Blueprint, render_template
from flask_login import login_required
from vaspsn.models import Job, Payment
from vaspsn import db
from sqlalchemy import func

payments_bp = Blueprint('payments', __name__, template_folder='../templates')

@payments_bp.route('/')
@login_required
def list_payments():
    from flask import request
    from datetime import datetime

    search = request.args.get('search', '')
    status_filter = request.args.get('status', '')
    pi_approval_filter = request.args.get('pi_approval', '')
    month_filter = request.args.get('month', '')
    year_filter = request.args.get('year', type=int)
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')
    page = request.args.get('page', 1, type=int)
    per_page = 50

    # Parse date filters
    date_from_parsed = None
    date_to_parsed = None
    if date_from:
        try:
            date_from_parsed = datetime.strptime(date_from, '%Y-%m-%d').date()
        except ValueError:
            pass
    if date_to:
        try:
            date_to_parsed = datetime.strptime(date_to, '%Y-%m-%d').date()
        except ValueError:
            pass

    # Get all jobs with payment information
    query = Job.query
    if search:
        search_filter = f"%{search}%"
        query = query.filter(
            db.or_(
                Job.job_code.ilike(search_filter),
                Job.client.ilike(search_filter),
                Job.pi_no.ilike(search_filter),
                Job.po_no.ilike(search_filter),
                Job.invoice_no.ilike(search_filter)
            )
        )

    if status_filter:
        if status_filter == 'Unpaid':
            # Unpaid means has invoice but status is not Paid
            query = query.filter(
                Job.invoice_no.isnot(None),
                Job.job_status != 'Paid'
            )
        else:
            query = query.filter(Job.job_status == status_filter)

    if pi_approval_filter:
        query = query.filter(Job.pi_approval == pi_approval_filter)

    if year_filter:
        query = query.filter(func.extract('year', Job.date) == year_filter)

    if month_filter:
        query = query.filter(func.extract('month', Job.date) == int(month_filter))

    # Date range filter
    if date_from_parsed:
        query = query.filter(Job.date >= date_from_parsed)
    if date_to_parsed:
        query = query.filter(Job.date <= date_to_parsed)

    # Apply filter to exclude return jobs from the main query
    query = query.filter(Job.return_of_job_id == None)

    # Get main jobs with pagination
    pagination = query.order_by(Job.date.desc()).paginate(page=page, per_page=per_page, error_out=False)
    all_jobs = pagination.items

    # Get all job IDs for finding returns
    all_job_ids = [job.id for job in all_jobs]

    # Get return jobs for the current page
    return_jobs_list = Job.query.filter(Job.return_of_job_id.in_(all_job_ids)).all()

    # Group jobs with their returns
    jobs_with_payments = []

    for job in all_jobs:
        # Find all return jobs for this job
        return_jobs = [j for j in return_jobs_list if j.return_of_job_id == job.id]

        jobs_with_payments.append({
            'job': job,
            'returns': return_jobs
        })

    # Calculate statistics based on the SAME filtered query
    # Build a separate stats query that includes both main jobs and return jobs for accurate totals
    stats_query = Job.query
    if search:
        search_filter = f"%{search}%"
        stats_query = stats_query.filter(
            db.or_(
                Job.job_code.ilike(search_filter),
                Job.client.ilike(search_filter),
                Job.pi_no.ilike(search_filter),
                Job.po_no.ilike(search_filter),
                Job.invoice_no.ilike(search_filter)
            )
        )

    if status_filter:
        if status_filter == 'Unpaid':
            # Unpaid means has invoice but status is not Paid
            stats_query = stats_query.filter(
                Job.invoice_no.isnot(None),
                Job.job_status != 'Paid'
            )
        else:
            stats_query = stats_query.filter(Job.job_status == status_filter)

    if pi_approval_filter:
        stats_query = stats_query.filter(Job.pi_approval == pi_approval_filter)

    if year_filter:
        stats_query = stats_query.filter(func.extract('year', Job.date) == year_filter)

    if month_filter:
        stats_query = stats_query.filter(func.extract('month', Job.date) == int(month_filter))

    # Date range filter for stats
    if date_from_parsed:
        stats_query = stats_query.filter(Job.date >= date_from_parsed)
    if date_to_parsed:
        stats_query = stats_query.filter(Job.date <= date_to_parsed)

    # For stats about individual jobs (counts, paid status), exclude return jobs
    # to match what's visible in the main table
    main_jobs_stats = stats_query.filter(Job.return_of_job_id.is_(None))
    
    # For financial totals, include ALL jobs (main + returns) for accurate revenue/cost sums
    # This is stored in stats_query (unfiltered by return_of_job_id)

    # Calculate totals from all matching jobs (including returns)
    total_revenue = stats_query.with_entities(func.sum(Job.selling_total)).scalar() or 0
    total_costs = stats_query.with_entities(func.sum(Job.cost_total)).scalar() or 0
    total_profit = total_revenue - total_costs
    avg_margin = stats_query.with_entities(func.avg(Job.margin_pct)).scalar() or 0

    # Manpower totals
    total_manpower = stats_query.with_entities(func.sum(Job.manpower_qty)).scalar() or 0
    total_manpower_cost = stats_query.with_entities(func.sum(Job.fte_total_cost)).scalar() or 0
    total_manpower_revenue = stats_query.with_entities(func.sum(Job.fte_total_selling)).scalar() or 0

    # Truck totals
    total_trucks = stats_query.with_entities(func.sum(Job.truck_qty)).scalar() or 0
    total_truck_cost = stats_query.with_entities(func.sum(Job.truck_total_cost)).scalar() or 0
    total_truck_revenue = stats_query.with_entities(func.sum(Job.truck_total_selling)).scalar() or 0

    # Other costs/revenues
    total_other_costs = stats_query.with_entities(func.sum(Job.other_cost)).scalar() or 0
    total_other_revenue = stats_query.with_entities(func.sum(Job.other_revenue)).scalar() or 0

    # Detention and Entry charges
    total_detention_charges = stats_query.with_entities(func.sum(Job.detention_charges)).scalar() or 0
    total_entry_charges = stats_query.with_entities(func.sum(Job.entry_charges)).scalar() or 0

    # Invoice statistics - use main_jobs_stats for counts (excluding return jobs)
    # Jobs with Invoice - count jobs that have tax invoice number (regardless of PI/PO)
    jobs_with_invoice = main_jobs_stats.filter(
        Job.invoice_no.isnot(None), 
        Job.invoice_no != '',
        Job.invoice_no != 'None'
    ).count()
    
    # Total Invoiced - sum of revenue from jobs that have tax invoice numbers (including returns)
    total_invoiced = stats_query.filter(
        Job.invoice_no.isnot(None), 
        Job.invoice_no != '',
        Job.invoice_no != 'None'
    ).with_entities(func.sum(Job.selling_total)).scalar() or 0
    
    # Pending Invoices - jobs that do NOT have tax invoice yet (main jobs only for count)
    pending_invoice_count = main_jobs_stats.filter(
        db.or_(
            Job.invoice_no.is_(None),
            Job.invoice_no == '',
            Job.invoice_no == 'None'
        )
    ).count()
    
    # Sum of revenue for jobs without tax invoice (including returns for value)
    pending_invoice_value = stats_query.filter(
        db.or_(
            Job.invoice_no.is_(None),
            Job.invoice_no == '',
            Job.invoice_no == 'None'
        )
    ).with_entities(func.sum(Job.selling_total)).scalar() or 0

    # Invoice payment status - use main_jobs_stats for counts to match table
    # Paid invoices - main jobs with status 'Paid'
    paid_invoices_count = main_jobs_stats.filter(Job.job_status == 'Paid').count()
    paid_invoices_value = stats_query.filter(Job.job_status == 'Paid').with_entities(func.sum(Job.selling_total)).scalar() or 0
    
    # Unpaid invoices - total revenue minus paid invoices
    unpaid_invoices_value = total_revenue - paid_invoices_value
    unpaid_invoices_count = main_jobs_stats.filter(Job.job_status != 'Paid').count()

    # Get actual payment records if they exist
    payments = Payment.query.order_by(Payment.date.desc()).all()

    # Get available years for filter
    available_years = Job.query.with_entities(
        func.distinct(func.extract('year', Job.date))
    ).order_by(func.extract('year', Job.date).desc()).all()
    available_years = [int(year[0]) for year in available_years if year[0]]

    return render_template('payments/list.html',
                         jobs_with_payments=jobs_with_payments,
                         payments=payments,
                         pagination=pagination,
                         total_revenue=total_revenue,
                         total_costs=total_costs,
                         total_profit=total_profit,
                         avg_margin=avg_margin,
                         jobs_with_invoice=jobs_with_invoice,
                         total_invoiced=total_invoiced,
                         pending_invoice_count=pending_invoice_count,
                         pending_invoice_value=pending_invoice_value,
                         paid_invoices_count=paid_invoices_count,
                         paid_invoices_value=paid_invoices_value,
                         unpaid_invoices_count=unpaid_invoices_count,
                         unpaid_invoices_value=unpaid_invoices_value,
                         search=search,
                         status_filter=status_filter,
                         pi_approval_filter=pi_approval_filter,
                         month_filter=month_filter,
                         year_filter=year_filter,
                         date_from=date_from,
                         date_to=date_to,
                         available_years=available_years)

@payments_bp.route('/bulk-update', methods=['POST'])
@login_required
def bulk_update():
    """Bulk update PI, PO, Invoice numbers and PI approval status for multiple jobs"""
    from flask import request, redirect, url_for, flash
    from sqlalchemy import extract
    from datetime import datetime

    # Get current filters to preserve them
    search = request.args.get('search', '')
    status_filter = request.args.get('status', '')
    pi_approval_filter = request.args.get('pi_approval', '')
    month_filter = request.args.get('month', '')
    year_filter = request.args.get('year', type=int)
    page = request.args.get('page', 1, type=int)

    # Check if "Select All Pages" was checked
    select_all_pages = request.form.get('select_all_pages', '') == 'true'

    if select_all_pages:
        # Build query with the same filters as list_payments
        query = Job.query.filter(Job.return_of_job_id.is_(None))

        if search:
            search_term = f'%{search}%'
            query = query.filter(
                (Job.job_code.ilike(search_term)) |
                (Job.client.ilike(search_term)) |
                (Job.pi_no.ilike(search_term))
            )

        if year_filter:
            query = query.filter(extract('year', Job.date) == year_filter)

        if month_filter:
            query = query.filter(extract('month', Job.date) == int(month_filter))

        if status_filter:
            query = query.filter(Job.job_status == status_filter)

        if pi_approval_filter:
            query = query.filter(Job.pi_approval == pi_approval_filter)

        # Get all job IDs matching the filters
        job_ids = [job.id for job in query.all()]
    else:
        job_ids = request.form.getlist('job_ids')
        if not job_ids:
            flash('No jobs selected for update.', 'error')
            return redirect(url_for('payments.list_payments'))
        # Convert job_ids to integers
        job_ids = [int(jid) for jid in job_ids]

    if not job_ids:
        flash('No jobs found matching the criteria.', 'error')
        return redirect(url_for('payments.list_payments'))

    job_date = request.form.get('job_date', '').strip()
    pi_no = request.form.get('pi_no', '').strip()
    po_no = request.form.get('po_no', '').strip()
    invoice_no = request.form.get('invoice_no', '').strip()
    pi_approval = request.form.get('pi_approval', '').strip()
    payment_status = request.form.get('payment_status', '').strip()

    # Parse job_date if provided
    parsed_job_date = None
    if job_date:
        try:
            parsed_job_date = datetime.strptime(job_date, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date format.', 'error')
            return redirect(url_for('payments.list_payments'))

    # Update jobs
    jobs = Job.query.filter(Job.id.in_(job_ids)).all()

    updated_count = 0
    for job in jobs:
        updated = False
        if parsed_job_date:
            job.date = parsed_job_date
            updated = True
        if pi_no and pi_no.strip():
            job.pi_no = pi_no.strip()
            updated = True
        if po_no and po_no.strip():
            job.po_no = po_no.strip()
            updated = True
        if invoice_no and invoice_no.strip():
            job.invoice_no = invoice_no.strip()
            updated = True
        if pi_approval and pi_approval.strip():
            job.pi_approval = pi_approval.strip()
            updated = True
        if payment_status and payment_status.strip():
            job.job_status = payment_status.strip()
            updated = True

        if updated:
            updated_count += 1

    db.session.commit()

    flash(f'Successfully updated {updated_count} job(s).', 'success')

    # Redirect back with the same filters
    return redirect(url_for('payments.list_payments', 
                           search=search, 
                           status=status_filter, 
                           pi_approval=pi_approval_filter,
                           month=month_filter,
                           year=year_filter,
                           page=page))

@payments_bp.route('/export')
@login_required
def export_payments():
    """Export payment data to Excel"""
    from flask import send_file
    from io import BytesIO
    import pandas as pd
    from datetime import datetime

    jobs = Job.query.order_by(Job.date.desc()).all()

    export_data = []
    for job in jobs:
        export_data.append({
            'Date': job.date.strftime('%Y-%m-%d'),
            'Job Code': job.job_code,
            'Client': job.client or '',
            'Manpower Qty': job.manpower_qty or 0,
            'FTE Cost': float(job.fte_total_cost or 0),
            'FTE Revenue': float(job.fte_total_selling or 0),
            'Truck Qty': job.truck_qty or 0,
            'Truck Type': job.truck_type or '',
            'Truck Cost': float(job.truck_total_cost or 0),
            'Truck Revenue': float(job.truck_total_selling or 0),
            'Other Cost': float(job.other_cost or 0),
            'Other Revenue': float(job.other_revenue or 0),
            'Total Cost': float(job.cost_total or 0),
            'Total Revenue': float(job.selling_total or 0),
            'Gross Profit': float(job.gross_margin or 0),
            'PI Status': job.pi_approval or 'Pending',
            'PI No': job.pi_no or '',
            'Invoice No': job.invoice_no or '',
            'Job Status': job.job_status or 'Planned'
        })

    df = pd.DataFrame(export_data)

    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Payments', index=False)
    output.seek(0)

    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=f'payments_export_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
    )