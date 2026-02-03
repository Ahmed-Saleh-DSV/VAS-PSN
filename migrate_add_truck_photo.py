
from vaspsn import db, create_app
from sqlalchemy import text

app = create_app()

with app.app_context():
    try:
        # Add photo_path column to trucks table (PostgreSQL syntax)
        print("Adding photo_path column to trucks table...")
        db.session.execute(text("ALTER TABLE trucks ADD COLUMN IF NOT EXISTS photo_path VARCHAR(255)"))
        db.session.commit()
        print("✓ photo_path column added successfully")
            
    except Exception as e:
        print(f"Error: {e}")
        db.session.rollback()
