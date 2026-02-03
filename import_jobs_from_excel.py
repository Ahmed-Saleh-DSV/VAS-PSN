
"""
Import jobs from Excel file to PostgreSQL database
"""
from vaspsn import create_app, db
from vaspsn.models import Job
from vaspsn.services.calculators import calculate_totals
import pandas as pd
from datetime import datetime
from decimal import Decimal, InvalidOperation
import re

app = create_app()

def norm(s: str) -> str:
    """Normalize string for header matching."""
    return re.sub(r'[^a-z0-9]+', '', (s or '').strip().lower())

# Canonical field → acceptable header variants (normalized)
HEADER_MAP = {
    'date': {'date','jobdate','workdate'},
    'job_code': {'job','jobcode','code','jobno','job#','jobdescription'},
    'client': {'client','customer'},
    'requester': {'requester','requestedby','req'},
    'tracking_no': {'trackingno','tracking','trackingnumber','awb','remark','remarks'},
    'reference_number': {'referencenumber','reference','refno','ref'},
    
    # Helper fields
    'helper_qty': {'helperqty','helper','helpers','helpermanpower'},
    'helper_unit_cost': {'helperunitcost','unitcosthelper','helperunitprice'},
    'helper_total_cost': {'helpertotalcost','totalcosthelper'},
    'helper_unit_selling': {'helperunitselling','unitsellinghelper','helpersellingprice'},
    'helper_total_selling': {'helpertotalselling','totalsellinghelper'},
    'helper_public_holiday': {'helperpublicholiday','helperph','helperisph'},
    
    # Technician fields
    'technician_qty': {'technicianqty','technician','technicians','techqty'},
    'technician_unit_cost': {'technicianunitcost','unitcosttechnician','technicianunitprice'},
    'technician_total_cost': {'techniciantotalcost','totalcosttechnician'},
    'technician_unit_selling': {'technicianunitselling','unitsellingtechnician','techniciansellingprice'},
    'technician_total_selling': {'techniciantotalselling','totalsellingtechnician'},
    'technician_public_holiday': {'technicianpublicholiday','technicianph','technicianisph'},
    
    # Truck fields
    'truck_qty': {'truckqty','trucks','qtytruck'},
    'truck_type': {'trucktype','type','vehicletype'},
    'truck_unit_cost': {'truckunitcost','unitcosttruck'},
    'truck_total_cost': {'trucktotalcost','totalcosttruck'},
    'truck_unit_selling': {'truckunitselling','unitsellingtruck','truckselling'},
    'truck_total_selling': {'trucktotalselling','totalsellingtruck'},
    
    'other_cost': {'othercost','additionalcost','extracost'},
    'other_revenue': {'otherrevenue','additionalrevenue','extrarevenue'},
    'total_cost': {'totalcost','costtotal'},
    'total_selling': {'totalselling','sellingtotal'},
    'gross_margin': {'grossmargin','margin'},
    'margin_pct': {'marginpct','marginpercent','margin%'},
    
    'pi_no': {'pi#','pino','pinumber','pi'},
    'pi_approval': {'piapproval','pistatus','postatus','approval'},
    'invoice_no': {'inv#','invoiceno','invoicenumber','invoice'},
    'job_status': {'jobstatus','status'},
    'approved_by': {'approvedby','approver'},
    'storage_description': {'storagedescription','description','storage'},
    'job_type': {'jobtype','type','servicetype'},
}

def header_lookup(df_columns):
    """Build a dict: canonical_field -> actual_df_column (or None if missing)."""
    norm_cols = {norm(c): c for c in df_columns}
    result = {}
    for canonical, variants in HEADER_MAP.items():
        hit = None
        for v in variants:
            if v in norm_cols:
                hit = norm_cols[v]
                break
        result[canonical] = hit
    return result

def parse_decimal(val):
    """Parse decimal from various formats."""
    if val is None or (isinstance(val, float) and pd.isna(val)) or (isinstance(val, str) and val.strip()==""):
        return Decimal("0")
    if isinstance(val, (int, float)):
        return Decimal(str(val))
    s = str(val).strip()
    s = s.replace(",", "")
    s = re.sub(r"[^\d\.\-]", "", s)
    try:
        return Decimal(s)
    except (InvalidOperation, ValueError):
        return Decimal("0")

def parse_date(val):
    """Parse date from various formats."""
    if pd.isna(val) or val == "":
        return None
    if isinstance(val, datetime):
        return val.date()
    
    # Try multiple date formats
    formats = ['%Y-%m-%d', '%d/%m/%Y', '%m/%d/%Y', '%d-%m-%Y']
    
    if isinstance(val, str):
        for fmt in formats:
            try:
                return datetime.strptime(val.strip(), fmt).date()
            except ValueError:
                continue
    
    # Fall back to pandas parsing
    try:
        parsed = pd.to_datetime(val, format='%Y-%m-%d', errors='coerce')
        if pd.isna(parsed):
            parsed = pd.to_datetime(val, dayfirst=True, errors='coerce')
        return parsed.date() if not pd.isna(parsed) else None
    except Exception:
        return None

with app.app_context():
    try:
        # Use the Excel file from attached_assets folder
        file_path = 'attached_assets/jobs_export_20251118_100342_1764045860393.xlsx'
        print(f"📂 Using Excel file: {file_path}")
        
        # Read Excel with sheet detection
        xls = pd.ExcelFile(file_path)
        print(f"📊 Available sheets: {xls.sheet_names}")
        
        # Try to find the right sheet
        sheet_name = xls.sheet_names[0]
        for name in xls.sheet_names:
            if 'job' in name.lower() or 'export' in name.lower() or '2025' in name.lower():
                sheet_name = name
                break
        
        print(f"✅ Using sheet: {sheet_name}")
        df = pd.read_excel(xls, sheet_name=sheet_name)
        
        print(f"\n📈 Total rows in Excel: {len(df)}")
        print(f"📋 Columns: {df.columns.tolist()}")
        
        # Map headers to canonical fields
        colmap = header_lookup(df.columns)
        
        print(f"\n🔗 Column mappings found:")
        for canonical, actual in colmap.items():
            if actual:
                print(f"  {canonical} -> '{actual}'")
        
        def get(row, key):
            col = colmap.get(key)
            return row[col] if col and col in row and pd.notna(row[col]) else None
        
        # First, delete all existing jobs to reimport cleanly
        deleted_count = Job.query.delete()
        db.session.commit()
        print(f"\n🗑️  Deleted {deleted_count} existing jobs for clean reimport")
        
        imported = 0
        skipped = 0
        total_selling_check = Decimal('0')
        total_cost_check = Decimal('0')
        
        for idx, row in df.iterrows():
            try:
                # Parse date
                job_date = parse_date(get(row, 'date'))
                if not job_date:
                    job_date = datetime.now().date()
                
                # Get job code
                job_code = (get(row, 'job_code') or '').strip()
                if not job_code:
                    job_code = f"AUTO-{idx+1:04d}"
                
                # Get job type
                job_type = (get(row, 'job_type') or 'Delivery').strip()
                
                # Parse all cost and revenue fields from Excel
                helper_qty = int(parse_decimal(get(row, 'helper_qty')))
                helper_unit_cost = parse_decimal(get(row, 'helper_unit_cost'))
                helper_unit_selling = parse_decimal(get(row, 'helper_unit_selling'))
                
                technician_qty = int(parse_decimal(get(row, 'technician_qty')))
                technician_unit_cost = parse_decimal(get(row, 'technician_unit_cost'))
                technician_unit_selling = parse_decimal(get(row, 'technician_unit_selling'))
                
                truck_qty = int(parse_decimal(get(row, 'truck_qty')))
                truck_unit_cost = parse_decimal(get(row, 'truck_unit_cost'))
                truck_unit_selling = parse_decimal(get(row, 'truck_unit_selling'))
                
                other_cost = parse_decimal(get(row, 'other_cost'))
                other_revenue = parse_decimal(get(row, 'other_revenue'))
                
                # Use the TOTAL values from Excel if available (this is the exported data)
                cost_total = parse_decimal(get(row, 'total_cost'))
                selling_total = parse_decimal(get(row, 'total_selling'))
                
                # Build job data
                job_data = {
                    'date': job_date,
                    'job_code': job_code,
                    'client': (get(row, 'client') or 'PSN').strip(),
                    'job_type': job_type,
                    'requester': get(row, 'requester'),
                    'tracking_no': get(row, 'tracking_no'),
                    'approved_by': get(row, 'approved_by'),
                    'storage_description': get(row, 'storage_description'),
                    
                    # Helper fields
                    'helper_qty': helper_qty,
                    'helper_unit_cost': helper_unit_cost,
                    'helper_unit_selling': helper_unit_selling,
                    'helper_is_public_holiday': False,
                    
                    # Technician fields
                    'technician_qty': technician_qty,
                    'technician_unit_cost': technician_unit_cost,
                    'technician_unit_selling': technician_unit_selling,
                    'technician_is_public_holiday': False,
                    
                    # Calculate total manpower
                    'manpower_qty': helper_qty + technician_qty,
                    
                    # Truck fields
                    'truck_qty': truck_qty,
                    'truck_type': get(row, 'truck_type'),
                    'truck_unit_cost': truck_unit_cost,
                    'truck_unit_selling': truck_unit_selling,
                    
                    'other_cost': other_cost,
                    'other_revenue': other_revenue,
                    
                    # Use the totals from Excel directly
                    'cost_total': cost_total,
                    'selling_total': selling_total,
                    'gross_margin': selling_total - cost_total,
                    'margin_pct': ((selling_total - cost_total) / selling_total * 100) if selling_total > 0 else Decimal('0'),
                    
                    'pi_no': str(get(row, 'pi_no')) if get(row, 'pi_no') is not None else None,
                    'pi_approval': str(get(row, 'pi_approval') or 'Pending'),
                    'invoice_no': str(get(row, 'invoice_no')) if get(row, 'invoice_no') is not None else None,
                    'job_status': str(get(row, 'job_status') or 'Planned'),
                    'month_bucket': job_date.strftime('%Y-%m'),
                }
                
                # Track totals for verification
                total_selling_check += selling_total
                total_cost_check += cost_total
                
                # Create new job
                job = Job(**job_data)
                db.session.add(job)
                db.session.flush()  # Get the ID
                
                # Generate reference number based on job type
                prefix_map = {
                    'Delivery': 'DEL',
                    'Storage': 'STO',
                    'Relocation': 'REL'
                }
                prefix = prefix_map.get(job_type, 'JOB')
                job.reference_number = f'{prefix}-{str(job.id).zfill(5)}'
                
                imported += 1
                
                if imported % 50 == 0:
                    db.session.commit()
                    print(f"⚙️  Processed {imported} jobs...")
                    
            except Exception as e:
                print(f"❌ Error on row {idx}: {e}")
                import traceback
                traceback.print_exc()
                skipped += 1
                continue
        
        db.session.commit()
        
        print(f"\n✅ Successfully imported {imported} jobs!")
        if skipped > 0:
            print(f"⚠️  Skipped {skipped} rows")
        
        print(f"\n📊 Verification:")
        print(f"  Total Selling: {total_selling_check:,.2f} (Expected: 1,233,809.05)")
        print(f"  Total Cost: {total_cost_check:,.2f} (Expected: 699,054.50)")
        print(f"  Difference Selling: {1233809.05 - float(total_selling_check):,.2f}")
        print(f"  Difference Cost: {699054.50 - float(total_cost_check):,.2f}")
            
    except Exception as e:
        db.session.rollback()
        print(f"❌ Import failed: {e}")
        import traceback
        traceback.print_exc()
