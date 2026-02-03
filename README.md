
# VAS-PSN Management System

Professional web application for managing VAS services for PSN, tracking jobs, costs, invoices, payments, and analytics.

## Quick Start

1. **Install dependencies**
```bash
pip install -r requirements.txt
```

2. **Set up environment**
```bash
cp .env.example .env
# Edit .env with your settings
```

3. **Initialize database**
```bash
flask seed-admin
```

4. **Run application**
```bash
python app.py
```

5. **Login**
- URL: http://0.0.0.0:5000
- Email: admin@vaspsn.com
- Password: admin123

## Features

- **Jobs Management**: Track jobs with costs, selling prices, margins
- **Payments**: Reconcile payments with invoices and jobs
- **Analytics**: Real-time dashboard with KPIs and charts
- **Excel Import/Export**: Import from existing sheets, export filtered data
- **Role-based Access**: Admin, Finance, Ops roles with appropriate permissions

## Roles & Permissions

- **Admin**: Full access, user management
- **Finance**: Edit payments, invoices, PI approvals, exports
- **Ops**: Create/edit jobs, view analytics (read-only for financial data)

## Excel Import

Upload your "Extra Jobs.xlsx" file:
- **Job Tracker 2024** sheet → Jobs table
- **Payment Search 2024** sheet → Payments table

Column mapping is automatic with preview before import.

## Switch to PostgreSQL

Update DATABASE_URL in .env:
```
DATABASE_URL=postgresql://user:pass@host:5432/dbname
```

## Production Deployment

```bash
gunicorn -w 2 -b 0.0.0.0:8000 app:app
```

## Tech Stack

- Backend: Flask + SQLAlchemy + Flask-Login
- Frontend: HTMX + Tailwind CSS
- Database: SQLite (dev) / PostgreSQL (prod)
- Excel: pandas, openpyxl, xlsxwriter
