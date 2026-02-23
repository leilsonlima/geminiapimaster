import os
import sys
import logging
from flask import Flask, render_template, redirect, url_for

from app.config import Config
from app.extensions import db, migrate, bcrypt, login_manager, csrf, celery

def create_app(config_name='default'):
    """Factory para criação e configuração da instância do Flask."""
    app = Flask(__name__)
    
    app.config.from_object(Config)
    
    db.init_app(app)
    migrate.init_app(app, db)
    bcrypt.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    
    init_celery(app)

    from app.auth.routes import auth_bp
    from app.web_ui.admin_routes import admin_bp
    from app.web_ui.gemini_routes import gemini_bp
    from app.web_ui.ai_chat_routes import gemini_ui_chat_bp
    from app.web_ui.api_routes import api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(gemini_bp)
    app.register_blueprint(gemini_ui_chat_bp)
    app.register_blueprint(api_bp, url_prefix='/api')

    setup_app_environment(app)
    register_error_handlers(app)
    register_root_routes(app)

    return app

def init_celery(app):
    """Sincroniza a configuração do Flask com a instância global do Celery."""
    celery.conf.update(app.config)
    
    class ContextTask(celery.Task):
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)
    
    celery.Task = ContextTask

def setup_app_environment(app):
    """Cria pastas de upload e configura logs via stdout (Docker Native)."""
    upload_folder = app.config.get('UPLOAD_FOLDER', os.path.join(os.getcwd(), 'uploads'))
    app.config['UPLOAD_FOLDER'] = upload_folder
    
    try:
        if not os.path.exists(upload_folder):
            os.makedirs(upload_folder)
    except Exception:
        pass

    # Solução Definitiva: Loga direto no terminal (stdout)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(
        '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
    ))
    
    app.logger.handlers.clear()
    app.logger.addHandler(handler)
    app.logger.setLevel(logging.INFO)
    app.logger.info('Gemini API Master Startup (Console Logging)')

def register_error_handlers(app):
    """Redireciona erros comuns para páginas amigáveis."""
    @app.errorhandler(404)
    def not_found_error(error):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return render_template('errors/500.html'), 500

def register_root_routes(app):
    """Garante que rotas na raiz não gerem erro 404."""
    @app.route('/')
    def index():
        return redirect(url_for('auth.login'))

    @app.route('/favicon.ico')
    def favicon():
        return '', 204