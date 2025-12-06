from flask import Flask
from config import Config
from .extensions import db, migrate, login_manager, csrf
from .models import User

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Inisialisasi ekstensi
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Fungsi ini digunakan oleh Flask-Login untuk mengambil user saat sesi berlangsung
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))
    
    @app.template_filter('mask_email')
    def mask_email_filter(email):
        """Menyembunyikan email di template."""
        try:
            name, domain = email.split('@')
            return f"{name[0]}{'*' * (len(name) - 1)}@{domain[0]}{'*' * (len(domain) - 2)}{domain[-1]}"
        except:
            return "email.tersembunyi"

    # Registrasi Blueprints
    from .blueprints.auth import routes as auth_routes
    app.register_blueprint(auth_routes.auth_bp, url_prefix='/auth')

    from .blueprints.main import routes as main_routes
    app.register_blueprint(main_routes.main_bp)

    from .blueprints.admin import routes as admin_routes
    app.register_blueprint(admin_routes.admin_bp, url_prefix='/admin')

    from .blueprints.superuser import routes as superuser_routes
    app.register_blueprint(superuser_routes.superuser_bp, url_prefix='/superuser')
    
    # Redirect root URL ke dashboard atau login
    from flask import redirect, url_for
    @app.route('/')
    def index():
        return redirect(url_for('main.dashboard'))

    return app