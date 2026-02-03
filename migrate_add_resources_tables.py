
from vaspsn import create_app, db
from sqlalchemy import text

app = create_app()

with app.app_context():
    # Drop and recreate tables to ensure schema matches
    try:
        # Drop existing tables if they exist
        db.session.execute(text('DROP TABLE IF EXISTS locations CASCADE'))
        db.session.execute(text('DROP TABLE IF EXISTS trucks CASCADE'))
        db.session.execute(text('DROP TABLE IF EXISTS manpower CASCADE'))
        print("Dropped existing tables")
    except Exception as e:
        print(f"Error dropping tables: {e}")
    
    # Create Manpower table
    try:
        db.session.execute(text('''
            CREATE TABLE manpower (
                id SERIAL PRIMARY KEY,
                name VARCHAR(100) NOT NULL UNIQUE,
                status VARCHAR(20) DEFAULT 'available',
                photo_path VARCHAR(255),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        '''))
        db.session.commit()
        print("Created manpower table")
    except Exception as e:
        db.session.rollback()
        print(f"Error creating manpower table: {e}")
    
    # Create Trucks table
    try:
        db.session.execute(text('''
            CREATE TABLE trucks (
                id SERIAL PRIMARY KEY,
                name VARCHAR(100) NOT NULL UNIQUE,
                truck_number VARCHAR(50),
                truck_type VARCHAR(50),
                status VARCHAR(20) DEFAULT 'available',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        '''))
        db.session.commit()
        print("Created trucks table")
    except Exception as e:
        db.session.rollback()
        print(f"Error creating trucks table: {e}")
    
    # Create Locations table with latitude and longitude
    try:
        db.session.execute(text('''
            CREATE TABLE locations (
                id SERIAL PRIMARY KEY,
                name VARCHAR(100) NOT NULL UNIQUE,
                latitude DOUBLE PRECISION,
                longitude DOUBLE PRECISION,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        '''))
        db.session.commit()
        print("Created locations table")
    except Exception as e:
        db.session.rollback()
        print(f"Error creating locations table: {e}")
    
    # Add some sample data for testing
    try:
        # Sample manpower
        db.session.execute(text('''
            INSERT INTO manpower (name, status) VALUES
            ('Ahmed Hassan', 'available'),
            ('Mohammed Ali', 'available'),
            ('Omar Ibrahim', 'available')
            ON CONFLICT (name) DO NOTHING
        '''))
        
        # Sample trucks
        db.session.execute(text('''
            INSERT INTO trucks (name, truck_number, truck_type, status) VALUES
            ('Truck 001', 'DXB-001', '3 Ton', 'available'),
            ('Truck 002', 'DXB-002', '10 Ton', 'available'),
            ('Truck 003', 'DXB-003', '1 Ton Pickup', 'available')
            ON CONFLICT (name) DO NOTHING
        '''))
        
        # Sample locations
        db.session.execute(text('''
            INSERT INTO locations (name, latitude, longitude) VALUES
            ('Dubai Warehouse', 25.2048, 55.2708),
            ('Sharjah Storage', 25.3463, 55.4209),
            ('Abu Dhabi Depot', 24.4539, 54.3773)
            ON CONFLICT (name) DO NOTHING
        '''))
        
        db.session.commit()
        print("Added sample data")
    except Exception as e:
        db.session.rollback()
        print(f"Error adding sample data: {e}")
    
    print("Migration completed successfully!")
