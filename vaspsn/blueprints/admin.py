
from flask import Blueprint, render_template
from flask_login import login_required, current_user
from flask import abort

admin_bp = Blueprint('admin', __name__, template_folder='../templates')

@admin_bp.route('/users')
@login_required
def users():
    if current_user.role != 'admin':
        abort(403)
    return "<h1>Admin Users (stub)</h1>"
