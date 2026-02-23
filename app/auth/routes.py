# ==============================================================================
# Gemini API Master - Autenticação Administrativa (Login/Logout)
# ==============================================================================

import logging
from flask import Blueprint, render_template, request, flash, redirect, url_for
from flask_login import login_user, logout_user, login_required, current_user
from urllib.parse import urlparse

from app.extensions import db
from app.models.user_models import AdminUser

logger = logging.getLogger(__name__)

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')

# ==============================================================================
# 1. Login e Logout
# ==============================================================================

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Valida as credenciais e inicia a sessão do administrador."""
    # Se já estiver logado, redireciona para o painel
    if current_user.is_authenticated:
        return redirect(url_for('admin_ui.view_access_logs'))

    # Verifica se o sistema é "zero-km" para orientar o admin
    is_first_run = AdminUser.query.first() is None

    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        remember = 'remember' in request.form

        user = AdminUser.query.filter_by(email=email).first()

        # Verifica se o usuário existe, está ativo e a senha bate
        if user and user.is_active and user.check_password(password):
            login_user(user, remember=remember)
            user.last_login_at = db.func.now()
            db.session.commit()
            
            logger.info(f"Admin logado: {user.email}")
            
            # Redireciona para a página que ele tentou acessar antes do login (se houver)
            next_page = request.args.get('next')
            if not next_page or urlparse(next_page).netloc != '':
                next_page = url_for('admin_ui.view_access_logs')
                
            return redirect(next_page)
        else:
            flash('Credenciais inválidas ou conta inativa.', 'danger')

    return render_template('web_ui/auth/login.html', is_first_run=is_first_run)


@auth_bp.route('/logout')
@login_required
def logout():
    """Encerra a sessão do administrador."""
    logger.info(f"Admin deslogado: {current_user.email}")
    logout_user()
    flash('Você saiu do painel de controle.', 'info')
    return redirect(url_for('auth.login'))


# ==============================================================================
# 2. Setup Inicial (Instalação)
# ==============================================================================

@auth_bp.route('/setup', methods=['GET', 'POST'])
def setup():
    """
    Rota executada apenas uma vez na vida útil da aplicação.
    Cria o usuário Master administrador. Se já existir um usuário no banco, 
    esta rota bloqueia o acesso imediatamente.
    """
    # Proteção: Se já houver qualquer Admin, bloqueia
    if AdminUser.query.first():
        flash('O setup inicial já foi realizado. Por favor, faça login.', 'warning')
        return redirect(url_for('auth.login'))

    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        password_confirm = request.form.get('password_confirm')

        if not username or not email or not password:
            flash('Preencha todos os campos.', 'danger')
            return redirect(url_for('auth.setup'))

        if password != password_confirm:
            flash('As senhas não conferem.', 'danger')
            return redirect(url_for('auth.setup'))

        try:
            # Cria o Admin Master
            master_admin = AdminUser(username=username, email=email)
            master_admin.set_password(password)
            
            db.session.add(master_admin)
            db.session.commit()
            
            flash('Setup concluído! Conta de administrador criada com sucesso. Faça login.', 'success')
            return redirect(url_for('auth.login'))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Erro no Setup: {e}")
            flash('Erro ao configurar o sistema. Verifique os logs.', 'danger')

    return render_template('web_ui/auth/setup.html')