
from vaspsn import db, create_app
from sqlalchemy import text

app = create_app()

with app.app_context():
    # Add assignment columns
    try:
        db.session.execute(text('ALTER TABLE jobs ADD COLUMN assigned_manpower TEXT'))
        print("Added assigned_manpower column")
    except Exception as e:
        print(f"assigned_manpower column may already exist: {e}")
    
    try:
        db.session.execute(text('ALTER TABLE jobs ADD COLUMN assigned_trucks TEXT'))
        print("Added assigned_trucks column")
    except Exception as e:
        print(f"assigned_trucks column may already exist: {e}")
    
    try:
        db.session.execute(text('ALTER TABLE jobs ADD COLUMN route_from TEXT'))
        print("Added route_from column")
    except Exception as e:
        print(f"route_from column may already exist: {e}")
    
    try:
        db.session.execute(text('ALTER TABLE jobs ADD COLUMN route_to TEXT'))
        print("Added route_to column")
    except Exception as e:
        print(f"route_to column may already exist: {e}")
    
    db.session.commit()
    print("Migration completed successfully!")
