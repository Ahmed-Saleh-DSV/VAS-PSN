
from decimal import Decimal

def safe_decimal(value, default=0):
    """Safely convert to Decimal"""
    try:
        return Decimal(str(value)) if value else Decimal(str(default))
    except:
        return Decimal(str(default))

def safe_mul(qty, price):
    """Safely multiply quantity and price"""
    qty_val = safe_decimal(qty, 0)
    price_val = safe_decimal(price, 0)
    return qty_val * price_val

def calculate_totals(job_data):
    """Calculate job totals and return as float for SQLite compatibility"""

    # Helper costs/revenue
    helper_qty = int(job_data.get('helper_qty', 0) or 0)
    helper_unit_cost = float(job_data.get('helper_unit_cost', 100) or 100)
    helper_unit_selling = float(job_data.get('helper_unit_selling', 250) or 250)
    helper_is_ph = job_data.get('helper_is_public_holiday', False)

    # Apply 1.5x multiplier for public holidays
    if helper_is_ph:
        helper_unit_cost *= 1.5
        helper_unit_selling *= 1.5

    helper_total_cost = helper_qty * helper_unit_cost
    helper_total_selling = helper_qty * helper_unit_selling

    # Technician costs/revenue
    tech_qty = int(job_data.get('technician_qty', 0) or 0)
    tech_unit_cost = float(job_data.get('technician_unit_cost', 300) or 300)
    tech_unit_selling = float(job_data.get('technician_unit_selling', 500) or 500)
    tech_is_ph = job_data.get('technician_is_public_holiday', False)

    # Apply 1.5x multiplier for public holidays
    if tech_is_ph:
        tech_unit_cost *= 1.5
        tech_unit_selling *= 1.5

    tech_total_cost = tech_qty * tech_unit_cost
    tech_total_selling = tech_qty * tech_unit_selling

    # FTE totals (helpers only - technicians tracked separately)
    fte_total_cost = helper_total_cost
    fte_total_selling = helper_total_selling

    # Truck costs/revenue
    truck_qty = int(job_data.get('truck_qty', 0) or 0)
    truck_unit_cost = float(job_data.get('truck_unit_cost', 0) or 0)
    truck_unit_selling = float(job_data.get('truck_unit_selling', 0) or 0)

    truck_total_cost = truck_qty * truck_unit_cost
    truck_total_selling = truck_qty * truck_unit_selling

    # Packing Material costs/revenue
    packing_qty = int(job_data.get('packing_qty', 0) or 0)
    packing_unit_cost = float(job_data.get('packing_unit_cost', 0) or 0)
    packing_unit_selling = float(job_data.get('packing_unit_selling', 0) or 0)

    packing_total_cost = packing_qty * packing_unit_cost
    packing_total_selling = packing_qty * packing_unit_selling

    # Other costs/revenue
    other_cost = float(job_data.get('other_cost', 0) or 0)
    other_revenue = float(job_data.get('other_revenue', 0) or 0)
    detention_charges = float(job_data.get('detention_charges', 0) or 0)
    
    # Entry pass - entry_charges is already the total (qty × unit_price from form)
    entry_charges = float(job_data.get('entry_charges', 0) or 0)
    # entry_cost = entry_charges (pass-through cost), entry_revenue = entry_charges
    entry_cost = entry_charges
    entry_revenue = entry_charges

    # Calculate totals - include technician and entry pass separately
    cost_total = fte_total_cost + truck_total_cost + packing_total_cost + tech_total_cost + entry_cost + other_cost
    selling_total = fte_total_selling + truck_total_selling + packing_total_selling + tech_total_selling + entry_revenue + detention_charges + other_revenue

    # Calculate margins
    gross_margin = selling_total - cost_total
    margin_pct = (gross_margin / selling_total * 100) if selling_total > 0 else 0

    return {
        'fte_total_cost': float(fte_total_cost),
        'fte_total_selling': float(fte_total_selling),
        'truck_total_cost': float(truck_total_cost),
        'truck_total_selling': float(truck_total_selling),
        'packing_total_cost': float(packing_total_cost),
        'packing_total_selling': float(packing_total_selling),
        'technician_total_cost': float(tech_total_cost),
        'technician_total_selling': float(tech_total_selling),
        'entry_cost': float(entry_cost),
        'entry_revenue': float(entry_revenue),
        'cost_total': float(cost_total),
        'selling_total': float(selling_total),
        'gross_margin': float(gross_margin),
        'margin_pct': float(margin_pct)
    }
