from flask import Flask
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
import json

db = SQLAlchemy()
login_manager = LoginManager()

def create_app(config_class='config.Config'):
    app = Flask(__name__, static_folder='../static', static_url_path='/static')
    app.config.from_object(config_class)

    # Add custom Jinja2 filters and globals
    def from_json(s):
        if not s:
            return []
        try:
            return json.loads(s)
        except:
            return []
    
    app.jinja_env.filters['from_json'] = from_json
    app.jinja_env.globals.update(min=min, max=max)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'

    from vaspsn.blueprints.auth import auth_bp
    from vaspsn.blueprints.jobs import jobs_bp
    from vaspsn.blueprints.payments import payments_bp
    from vaspsn.blueprints.analytics import analytics_bp
    from vaspsn.blueprints.admin import admin_bp
    from vaspsn.blueprints.import_export import import_export_bp

    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(jobs_bp, url_prefix='/jobs')
    app.register_blueprint(payments_bp, url_prefix='/payments')
    app.register_blueprint(analytics_bp, url_prefix='/analytics')
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(import_export_bp, url_prefix='/import')

    from vaspsn.blueprints.live import live_bp
    app.register_blueprint(live_bp, url_prefix='/live')
    
    from vaspsn.blueprints.map import map_bp
    app.register_blueprint(map_bp, url_prefix='/map')

    return app