# ==============================================================================
# Gemini API Master - Modelo de Usuários (Administradores do Gateway)
# ==============================================================================

from datetime import datetime
from flask_login import UserMixin
from app.extensions import db, bcrypt, login_manager

class AdminUser(db.Model, UserMixin):
    """
    Representa um administrador com acesso ao painel de controle do Gateway.
    Este usuário tem privilégios para criar ApiClients, revogar ApiKeys e ver logs.
    """
    __tablename__ = 'admin_users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(128), nullable=False)
    
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login_at = db.Column(db.DateTime, nullable=True)

    def set_password(self, password):
        """Gera e armazena o hash da senha de forma segura usando Bcrypt."""
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')

    def check_password(self, password):
        """Verifica se a senha em texto plano confere com o hash salvo."""
        return bcrypt.check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<AdminUser {self.username} (Active: {self.is_active})>"


# ==============================================================================
# Callback Obrigatório do Flask-Login
# ==============================================================================
@login_manager.user_loader
def load_user(user_id):
    """
    Recarrega o objeto do usuário a partir do ID armazenado no cookie de sessão.
    Essencial para o decorator @login_required funcionar nas rotas do painel.
    """
    return AdminUser.query.get(int(user_id))