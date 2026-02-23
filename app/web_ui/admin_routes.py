# ==============================================================================
# Gemini API Master - Rotas Administrativas (Clientes, Chaves e Logs)
# ==============================================================================

import logging
from flask import Blueprint, render_template, request, flash, redirect, url_for
from flask_login import login_required
from sqlalchemy import desc

from app.extensions import db
from app.models.gateway_models import ApiClient, ApiKey, AccessLog

logger = logging.getLogger(__name__)

# Prefixo /admin separa este escopo do resto da aplicação
admin_bp = Blueprint('admin_ui', __name__, url_prefix='/admin')

# ==============================================================================
# 1. Gerenciamento de Clientes (Aplicações que consomem o Gateway)
# ==============================================================================

@admin_bp.route('/clients', methods=['GET'])
@login_required
def list_clients():
    """Lista todos os clientes cadastrados no Gateway."""
    clients = ApiClient.query.order_by(desc(ApiClient.created_at)).all()
    return render_template('web_ui/admin/clients_list.html', clients=clients)


@admin_bp.route('/clients/new', methods=['GET', 'POST'])
@login_required
def create_client():
    """Cria um novo cliente e gera sua primeira chave de API automaticamente."""
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        requests_per_minute = request.form.get('requests_per_minute', 60, type=int)
        max_monthly_tokens = request.form.get('max_monthly_tokens', type=int) # Pode ser nulo
        
        if not name:
            flash('O nome do cliente é obrigatório.', 'warning')
            return redirect(request.url)
            
        try:
            # 1. Cria o Cliente
            new_client = ApiClient(
                name=name,
                email=email,
                requests_per_minute=requests_per_minute,
                max_monthly_tokens=max_monthly_tokens,
                is_active='is_active' in request.form
            )
            db.session.add(new_client)
            db.session.commit() # Comita para gerar o ID do cliente
            
            # 2. Gera a primeira chave de API associada a este cliente
            initial_key = ApiKey(client_id=new_client.id, name="Chave de Produção")
            db.session.add(initial_key)
            db.session.commit()
            
            flash(f'Cliente "{name}" e Chave de API criados com sucesso!', 'success')
            return redirect(url_for('admin_ui.list_clients'))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Erro ao criar cliente: {e}")
            flash('Erro ao criar cliente. Verifique se o nome já está em uso.', 'danger')

    return render_template('web_ui/admin/client_form.html', client=None)


@admin_bp.route('/clients/<int:client_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_client(client_id):
    """Edita os limites e informações de um cliente existente."""
    client = ApiClient.query.get_or_404(client_id)
    
    if request.method == 'POST':
        try:
            client.name = request.form.get('name', client.name)
            client.email = request.form.get('email')
            client.requests_per_minute = request.form.get('requests_per_minute', 60, type=int)
            client.max_monthly_tokens = request.form.get('max_monthly_tokens', type=int)
            client.is_active = 'is_active' in request.form
            
            db.session.commit()
            flash(f'Cliente "{client.name}" atualizado.', 'success')
            return redirect(url_for('admin_ui.list_clients'))
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao atualizar cliente: {str(e)}', 'danger')

    return render_template('web_ui/admin/client_form.html', client=client)


# ==============================================================================
# 2. Gerenciamento de Chaves de API (ApiKeys)
# ==============================================================================

@admin_bp.route('/clients/<int:client_id>/keys', methods=['GET', 'POST'])
@login_required
def manage_client_keys(client_id):
    """Lista, cria ou revoga chaves de API para um cliente específico."""
    client = ApiClient.query.get_or_404(client_id)
    
    if request.method == 'POST':
        action = request.form.get('action')
        
        try:
            if action == 'create':
                key_name = request.form.get('key_name', 'Nova Chave')
                new_key = ApiKey(client_id=client.id, name=key_name)
                db.session.add(new_key)
                flash('Nova chave de API gerada com sucesso!', 'success')
                
            elif action == 'revoke':
                key_id = request.form.get('key_id', type=int)
                key_to_revoke = ApiKey.query.filter_by(id=key_id, client_id=client.id).first()
                if key_to_revoke:
                    key_to_revoke.is_active = False
                    flash('Chave revogada com sucesso. Ela não poderá mais fazer requisições.', 'info')
                    
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            flash(f'Erro na operação de chave: {e}', 'danger')
            
        return redirect(url_for('admin_ui.manage_client_keys', client_id=client.id))
        
    keys = client.keys.order_by(desc(ApiKey.created_at)).all()
    return render_template('web_ui/admin/client_keys.html', client=client, keys=keys)


# ==============================================================================
# 3. Auditoria e Billing (Access Logs)
# ==============================================================================

@admin_bp.route('/logs', methods=['GET'])
@login_required
def view_access_logs():
    """
    Exibe os logs de acesso ao Gateway.
    Implementa paginação para não travar o banco, pois essa tabela cresce rápido.
    """
    page = request.args.get('page', 1, type=int)
    per_page = 50
    
    # Filtro opcional por cliente
    client_id = request.args.get('client_id', type=int)
    query = AccessLog.query

    if client_id:
        query = query.filter_by(client_id=client_id)

    # Ordena pelos mais recentes
    pagination = query.order_by(desc(AccessLog.created_at)).paginate(page=page, per_page=per_page, error_out=False)
    
    # Traz a lista de clientes para popular o filtro (dropdown)
    clients = ApiClient.query.order_by(ApiClient.name).all()

    return render_template('web_ui/admin/access_logs.html', pagination=pagination, clients=clients, selected_client=client_id)