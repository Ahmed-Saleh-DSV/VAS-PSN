from flask import Blueprint, render_template
from flask_login import login_required
from vaspsn.models import Job
from vaspsn import db
from sqlalchemy import func
from datetime import datetime, timedelta
from decimal import Decimal

analytics_bp = Blueprint('analytics', __name__, template_folder='../templates')

@analytics_bp.route('/dashboard')
@login_required
def dashboard():
    from flask import request

    selected_year = request.args.get('year', type=int)
    selected_month = request.args.get('month', type=str)

    base_query = Job.query
    if selected_year:
        base_query = base_query.filter(func.extract('year', Job.date) == selected_year)
    if selected_month:
        base_query = base_query.filter(func.extract('month', Job.date) == int(selected_month))

    total_jobs = base_query.count()

    paid_jobs = base_query.filter(Job.job_status == 'Paid').count()
    unpaid_jobs = base_query.filter(Job.job_status == 'Unpaid').count()
    completed_jobs = total_jobs
    active_jobs = 0

    total_revenue = base_query.with_entities(func.sum(Job.selling_total)).scalar() or 0
    total_cost = base_query.with_entities(func.sum(Job.cost_total)).scalar() or 0
    total_profit = total_revenue - total_cost
    avg_margin = (total_profit / total_revenue * 100) if total_revenue > 0 else 0

    total_manpower = base_query.with_entities(func.sum(Job.manpower_qty)).scalar() or 0
    total_trucks = base_query.with_entities(func.sum(Job.truck_qty)).scalar() or 0

    manpower_revenue = base_query.with_entities(func.sum(Job.fte_total_selling)).scalar() or 0
    manpower_cost = base_query.with_entities(func.sum(Job.fte_total_cost)).scalar() or 0
    
    truck_revenue = base_query.with_entities(func.sum(Job.truck_total_selling)).scalar() or 0
    truck_cost = base_query.with_entities(func.sum(Job.truck_total_cost)).scalar() or 0
    
    packing_revenue = base_query.with_entities(func.sum(Job.packing_total_selling)).scalar() or 0
    packing_cost = base_query.with_entities(func.sum(Job.packing_total_cost)).scalar() or 0
    
    detention_revenue = base_query.with_entities(func.sum(Job.detention_charges)).scalar() or 0
    entry_revenue = base_query.with_entities(func.sum(Job.entry_charges)).scalar() or 0
    other_revenue = base_query.with_entities(func.sum(Job.other_revenue)).scalar() or 0
    other_cost = base_query.with_entities(func.sum(Job.other_cost)).scalar() or 0

    categorized_revenue = (manpower_revenue or 0) + (truck_revenue or 0) + (packing_revenue or 0) + (detention_revenue or 0) + (entry_revenue or 0) + (other_revenue or 0)
    uncategorized_revenue = total_revenue - categorized_revenue
    
    categorized_cost = (manpower_cost or 0) + (truck_cost or 0) + (packing_cost or 0) + (other_cost or 0)
    uncategorized_cost = total_cost - categorized_cost

    transport_revenue = truck_revenue
    transport_cost = truck_cost
    transport_profit = transport_revenue - transport_cost

    manpower_profit = manpower_revenue - manpower_cost
    total_resources = total_manpower + total_trucks

    jobs_by_status = base_query.with_entities(
        Job.job_status, func.count(Job.id)
    ).group_by(Job.job_status).all()

    if selected_year:
        monthly_data = base_query.with_entities(
            Job.month_bucket,
            func.sum(Job.selling_total),
            func.sum(Job.cost_total)
        ).group_by(Job.month_bucket).order_by(Job.month_bucket).all()
    else:
        twelve_months_ago = datetime.now() - timedelta(days=365)
        monthly_data = base_query.filter(Job.date >= twelve_months_ago).with_entities(
            Job.month_bucket,
            func.sum(Job.selling_total),
            func.sum(Job.cost_total)
        ).group_by(Job.month_bucket).order_by(Job.month_bucket).all()

    top_approvers = base_query.with_entities(
        Job.approved_by,
        func.count(Job.id).label('count'),
        func.sum(Job.selling_total).label('revenue')
    ).group_by(Job.approved_by).order_by(func.sum(Job.selling_total).desc()).limit(5).all()

    top_requesters = base_query.with_entities(
        Job.requester,
        func.count(Job.id).label('count'),
        func.sum(Job.selling_total).label('revenue')
    ).group_by(Job.requester).order_by(func.count(Job.id).desc()).limit(5).all()

    pi_approval_stats = base_query.with_entities(
        Job.pi_approval,
        func.count(Job.id)
    ).group_by(Job.pi_approval).all()

    jobs_with_invoice = base_query.filter(
        Job.invoice_no.isnot(None), 
        Job.invoice_no != '',
        Job.invoice_no != 'None'
    ).count()
    
    total_invoiced = base_query.filter(
        Job.invoice_no.isnot(None), 
        Job.invoice_no != '',
        Job.invoice_no != 'None'
    ).with_entities(func.sum(Job.selling_total)).scalar() or 0
    
    pending_invoice_count = base_query.filter(
        db.or_(
            Job.invoice_no.is_(None),
            Job.invoice_no == '',
            Job.invoice_no == 'None'
        )
    ).count()
    
    pending_invoice_value = base_query.filter(
        db.or_(
            Job.invoice_no.is_(None),
            Job.invoice_no == '',
            Job.invoice_no == 'None'
        )
    ).with_entities(func.sum(Job.selling_total)).scalar() or 0

    total_pi_value = base_query.filter(Job.pi_no.isnot(None), Job.pi_no != '').with_entities(func.sum(Job.selling_total)).scalar() or 0
    approved_pi_count = base_query.filter(Job.pi_approval == 'Approved').count()
    pending_pi_count = base_query.filter(Job.pi_approval == 'Pending').count()

    paid_invoices_count = base_query.filter(Job.job_status == 'Paid').count()
    paid_invoices_value = base_query.filter(Job.job_status == 'Paid').with_entities(func.sum(Job.selling_total)).scalar() or 0
    paid_invoices_cost = base_query.filter(Job.job_status == 'Paid').with_entities(func.sum(Job.cost_total)).scalar() or 0
    
    # Unpaid = Total - Paid (matching payment page logic)
    unpaid_invoices_count = base_query.filter(Job.job_status != 'Paid').count()
    unpaid_invoices_value = total_revenue - paid_invoices_value
    unpaid_invoices_cost = total_cost - paid_invoices_cost

    truck_type_data = base_query.filter(
        Job.truck_type.isnot(None),
        Job.truck_type != ''
    ).with_entities(
        Job.truck_type,
        func.sum(Job.truck_qty),
        func.sum(Job.truck_total_selling),
        func.sum(Job.truck_total_cost)
    ).group_by(Job.truck_type).all()

    truck_types = {}
    for row in truck_type_data:
        raw_type = row[0]
        qty = row[1] or 0
        revenue = Decimal(str(row[2] or 0))
        cost = Decimal(str(row[3] or 0))

        if 'x ' in raw_type:
            parts = raw_type.split(', ')
            for part in parts:
                if 'x ' in part:
                    try:
                        type_parts = part.split('x ')
                        ttype = type_parts[1].strip()
                    except:
                        ttype = raw_type
                else:
                    ttype = part.strip()
        else:
            ttype = raw_type.strip()

        if ttype not in truck_types:
            truck_types[ttype] = {'count': 0, 'revenue': Decimal('0'), 'cost': Decimal('0')}

        truck_types[ttype]['count'] += qty
        truck_types[ttype]['revenue'] += revenue
        truck_types[ttype]['cost'] += cost

    truck_type_stats = [(ttype, data['count'], data['revenue']) for ttype, data in sorted(truck_types.items(), key=lambda x: x[1]['revenue'], reverse=True)]

    available_years = Job.query.with_entities(
        func.distinct(func.extract('year', Job.date))
    ).order_by(func.extract('year', Job.date).desc()).all()
    available_years = [int(year[0]) for year in available_years if year[0]]

    return render_template('analytics/dashboard.html',
                         total_jobs=total_jobs,
                         active_jobs=active_jobs,
                         completed_jobs=completed_jobs,
                         paid_jobs=paid_jobs,
                         unpaid_jobs=unpaid_jobs,
                         total_revenue=total_revenue,
                         total_cost=total_cost,
                         total_profit=total_profit,
                         avg_margin=avg_margin,
                         total_manpower=total_manpower,
                         total_trucks=total_trucks,
                         total_resources=total_resources,
                         manpower_revenue=manpower_revenue,
                         manpower_cost=manpower_cost,
                         manpower_profit=manpower_profit,
                         truck_revenue=truck_revenue,
                         truck_cost=truck_cost,
                         transport_revenue=transport_revenue,
                         transport_cost=transport_cost,
                         transport_profit=transport_profit,
                         packing_revenue=packing_revenue,
                         packing_cost=packing_cost,
                         detention_revenue=detention_revenue,
                         entry_revenue=entry_revenue,
                         other_revenue=other_revenue,
                         other_cost=other_cost,
                         uncategorized_revenue=uncategorized_revenue,
                         uncategorized_cost=uncategorized_cost,
                         jobs_by_status=jobs_by_status,
                         monthly_data=monthly_data,
                         top_approvers=top_approvers,
                         top_requesters=top_requesters,
                         pi_approval_stats=pi_approval_stats,
                         jobs_with_invoice=jobs_with_invoice,
                         total_invoiced=total_invoiced,
                         pending_invoice_count=pending_invoice_count,
                         pending_invoice_value=pending_invoice_value,
                         total_pi_value=total_pi_value,
                         approved_pi_count=approved_pi_count,
                         pending_pi_count=pending_pi_count,
                         truck_type_stats=truck_type_stats,
                         paid_invoices_count=paid_invoices_count,
                         unpaid_invoices_count=unpaid_invoices_count,
                         paid_invoices_value=paid_invoices_value,
                         unpaid_invoices_value=unpaid_invoices_value,
                         paid_invoices_cost=paid_invoices_cost,
                         unpaid_invoices_cost=unpaid_invoices_cost,
                         available_years=available_years,
                         selected_year=selected_year,
                         selected_month=selected_month)
