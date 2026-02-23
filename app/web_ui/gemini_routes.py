# ==============================================================================
# Gemini API Master - Rotas do Painel Administrativo (UI)
# ==============================================================================

import json
import logging
from flask import Blueprint, render_template, request, flash, redirect, url_for, jsonify, current_app
from flask_login import login_required
from werkzeug.utils import secure_filename # IMPORTANTE PARA ARQUIVOS

from app.extensions import db
from app.models.gemini_models import GeminiProfile, GeminiWebCookie, GeminiConnectionType
from app.models.ai_chat_models import AIChatSession, AIChatMessage
from app.services.gemini_service import GeminiService

logger = logging.getLogger(__name__)

# O prefixo /admin/gemini isola esta interface das rotas de API públicas (/api/v1/...)
gemini_bp = Blueprint('gemini_ui', __name__, url_prefix='/admin/gemini')


# ==============================================================================
# 1. Gerenciamento de Perfis (Modelos e Chaves)
# ==============================================================================

@gemini_bp.route('/profiles', methods=['GET'])
@login_required
def list_profiles():
    """Lista todos os perfis de IA configurados no Gateway."""
    profiles = GeminiProfile.query.order_by(GeminiProfile.name).all()
    return render_template('web_ui/gemini/profiles.html', profiles=profiles)


@gemini_bp.route('/profiles/new', methods=['GET', 'POST'])
@login_required
def create_profile():
    """Cria um novo perfil de roteamento (API Oficial ou Web Client)."""
    if request.method == 'POST':
        try:
            name = request.form.get('name')
            connection_type = request.form.get('connection_type', GeminiConnectionType.OFFICIAL_API.value)
            
            temp = request.form.get('temperature')
            temp_val = float(temp) if temp and str(temp).strip() else 1.0
            
            max_tok = request.form.get('max_output_tokens')
            max_tok_val = int(max_tok) if max_tok and str(max_tok).strip() else None
            
            top_p = request.form.get('top_p')
            top_p_val = float(top_p) if top_p and str(top_p).strip() else None
            
            top_k = request.form.get('top_k')
            top_k_val = int(top_k) if top_k and str(top_k).strip() else None

            new_profile = GeminiProfile(
                name=name,
                description=request.form.get('description'),
                is_active='is_active' in request.form,
                connection_type=connection_type,
                api_key=request.form.get('api_key') if connection_type == GeminiConnectionType.OFFICIAL_API.value else None,
                model_name=request.form.get('model_name', 'gemini-1.5-pro'),
                system_instruction=request.form.get('system_instruction'),
                temperature=temp_val,
                max_output_tokens=max_tok_val,
                top_p=top_p_val,
                top_k=top_k_val,
                response_mime_type=request.form.get('response_mime_type', 'text/plain'),
                stop_sequences=request.form.get('stop_sequences'),
                enable_context_caching='enable_context_caching' in request.form,
                safety_harassment=request.form.get('safety_harassment', 'BLOCK_NONE'),
                safety_hate_speech=request.form.get('safety_hate_speech', 'BLOCK_NONE'),
                safety_sexually_explicit=request.form.get('safety_sexually_explicit', 'BLOCK_NONE'),
                safety_dangerous_content=request.form.get('safety_dangerous_content', 'BLOCK_NONE'),
                safety_civic_integrity=request.form.get('safety_civic_integrity', 'BLOCK_NONE')
            )
            
            if connection_type == GeminiConnectionType.WEB_CLIENT.value:
                cookie_id = request.form.get('cookie_id')
                if cookie_id and str(cookie_id).isdigit():
                    new_profile.cookie_id = int(cookie_id)
            
            db.session.add(new_profile)
            db.session.commit()
            
            flash(f'Perfil "{name}" criado com sucesso!', 'success')
            return redirect(url_for('gemini_ui.list_profiles'))
        except Exception as e:
            db.session.rollback()
            logger.error(f"Erro ao criar perfil: {e}")
            flash(f'Erro ao criar perfil: {str(e)}', 'danger')

    cookies = GeminiWebCookie.query.all()
    return render_template('web_ui/gemini/profile_edit.html', profile=None, cookies=cookies, connection_types=GeminiConnectionType)


@gemini_bp.route('/profiles/<int:profile_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_profile(profile_id):
    """Edita um perfil existente."""
    profile = GeminiProfile.query.get_or_404(profile_id)
    
    if request.method == 'POST':
        try:
            profile.name = request.form.get('name')
            profile.description = request.form.get('description')
            profile.is_active = 'is_active' in request.form
            profile.connection_type = request.form.get('connection_type')
            profile.model_name = request.form.get('model_name')
            profile.system_instruction = request.form.get('system_instruction')
            
            temp = request.form.get('temperature')
            profile.temperature = float(temp) if temp and str(temp).strip() else 1.0
            
            max_tok = request.form.get('max_output_tokens')
            profile.max_output_tokens = int(max_tok) if max_tok and str(max_tok).strip() else None
            
            top_p = request.form.get('top_p')
            profile.top_p = float(top_p) if top_p and str(top_p).strip() else None
            
            top_k = request.form.get('top_k')
            profile.top_k = int(top_k) if top_k and str(top_k).strip() else None

            profile.response_mime_type = request.form.get('response_mime_type', 'text/plain')
            profile.stop_sequences = request.form.get('stop_sequences')
            profile.enable_context_caching = 'enable_context_caching' in request.form

            profile.safety_harassment = request.form.get('safety_harassment', 'BLOCK_NONE')
            profile.safety_hate_speech = request.form.get('safety_hate_speech', 'BLOCK_NONE')
            profile.safety_sexually_explicit = request.form.get('safety_sexually_explicit', 'BLOCK_NONE')
            profile.safety_dangerous_content = request.form.get('safety_dangerous_content', 'BLOCK_NONE')
            profile.safety_civic_integrity = request.form.get('safety_civic_integrity', 'BLOCK_NONE')
            
            if profile.connection_type == GeminiConnectionType.OFFICIAL_API.value:
                profile.api_key = request.form.get('api_key')
                profile.cookie_id = None
            else:
                profile.api_key = None
                cookie_id = request.form.get('cookie_id')
                profile.cookie_id = int(cookie_id) if cookie_id and str(cookie_id).isdigit() else None

            db.session.commit()
            flash(f'Perfil "{profile.name}" atualizado com sucesso.', 'success')
            return redirect(url_for('gemini_ui.list_profiles'))
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao atualizar: {str(e)}', 'danger')

    cookies = GeminiWebCookie.query.all()
    return render_template('web_ui/gemini/profile_edit.html', profile=profile, cookies=cookies, connection_types=GeminiConnectionType)


@gemini_bp.route('/profiles/<int:profile_id>/delete', methods=['POST'])
@login_required
def delete_profile(profile_id):
    """Remove um perfil."""
    profile = GeminiProfile.query.get_or_404(profile_id)
    try:
        db.session.delete(profile)
        db.session.commit()
        flash('Perfil removido com sucesso.', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Não é possível remover este perfil pois ele está em uso nos logs.', 'danger')
    return redirect(url_for('gemini_ui.list_profiles'))


@gemini_bp.route('/list-models', methods=['POST'])
@login_required
def list_models_api():
    """Busca dinamicamente os modelos disponíveis na API Oficial."""
    data = request.json
    api_key = data.get('api_key')
    
    if not api_key:
        return jsonify({'success': False, 'error': 'API Key ausente. Insira a chave para buscar.'})
    
    models = GeminiService.list_available_models(api_key)
    if models:
        return jsonify({'success': True, 'models': models})
    else:
        return jsonify({'success': False, 'error': 'Nenhum modelo encontrado ou a chave é inválida.'})


# ==============================================================================
# 2. Gerenciamento de Cookies Web (Para a API Não Oficial)
# ==============================================================================

@gemini_bp.route('/cookies', methods=['GET', 'POST'])
@login_required
def manage_cookies():
    """Permite cadastrar o JSON de cookies exportado da extensão do navegador."""
    if request.method == 'POST':
        name = request.form.get('name')
        cookies_json = request.form.get('cookies_json')
        
        try:
            json.loads(cookies_json)
            new_cookie = GeminiWebCookie(name=name, cookies_json=cookies_json)
            db.session.add(new_cookie)
            db.session.commit()
            flash('Cookies salvos com sucesso. Agora você pode atrelá-los a um perfil Web.', 'success')
        except json.JSONDecodeError:
            flash('O conteúdo inserido não é um JSON válido.', 'danger')
        except Exception as e:
            db.session.rollback()
            flash(f'Erro interno: {e}', 'danger')
            
        return redirect(url_for('gemini_ui.manage_cookies'))
        
    cookies = GeminiWebCookie.query.order_by(GeminiWebCookie.created_at.desc()).all()
    return render_template('web_ui/gemini/config.html', cookies=cookies)


# ==============================================================================
# 3. Playground / Teste de Chat Interno (Validação de IA)
# ==============================================================================

@gemini_bp.route('/chat', methods=['GET'])
@login_required
def test_chat_interface():
    """Renderiza a interface do Chat de testes."""
    profiles = GeminiProfile.query.filter_by(is_active=True).all()
    sessions = AIChatSession.query.filter_by(client_id=1).order_by(AIChatSession.updated_at.desc()).limit(20).all()
    return render_template('web_ui/ai_chat/chat.html', profiles=profiles, sessions=sessions)


@gemini_bp.route('/chat/send', methods=['POST'])
@login_required
def send_test_message():
    """Processa o envio de mensagens do Playground (agora suporta arquivos/FormData)."""
    # Usando request.form e request.files ao invés de get_json()
    prompt = request.form.get('prompt', '').strip()
    profile_name = request.form.get('profile')
    session_id = request.form.get('session_id')
    file = request.files.get('file')

    if not prompt and not file:
        return jsonify({"success": False, "error": "Prompt ou arquivo vazio"}), 400

    try:
        # Gerencia a Sessão de Chat (Atrelada ao Admin Interno, client_id = 1)
        if session_id:
            chat_session = AIChatSession.query.filter_by(id=session_id).first()
        else:
            profile = GeminiProfile.query.filter_by(name=profile_name).first()
            profile_id = profile.id if profile else None

            chat_session = AIChatSession(
                title=prompt[:50] if prompt else "Anexo via Playground",
                gemini_profile_id=profile_id,
                client_id=1
            )
            db.session.add(chat_session)
            db.session.commit()

        # Processamento do Anexo
        file_content = None
        file_name = None
        file_mime = None
        
        if file:
            file_name = secure_filename(file.filename)
            file_mime = file.content_type
            file_content = file.read()

        # Restauração de Contexto (Web Client IDs)
        context_ids = {}
        if chat_session.google_cid:
            context_ids = {
                "cid": chat_session.google_cid,
                "rid": chat_session.google_rid,
                "rcid": chat_session.google_rcid
            }

        # Aciona o Serviço da IA
        response_data = GeminiService.generate_content(
            profile_name=profile_name,
            prompt=prompt,
            context_ids=context_ids,
            file_content=file_content,
            file_name=file_name,
            file_mime=file_mime
        )

        if response_data.get("success"):
            # Salvar Mensagem do Usuário
            user_msg = AIChatMessage(
                session_id=chat_session.id,
                role="user",
                content=prompt or f"[Arquivo: {file_name}]",
                has_attachment=bool(file),
                attachment_type=file_mime if file else None
            )
            
            # Salvar Resposta da IA
            model_msg = AIChatMessage(
                session_id=chat_session.id,
                role="model",
                content=response_data["text"]
            )
            
            # Atualiza IDs de Contexto para manter a memória na próxima msg
            new_ctx = response_data.get("context_ids", {})
            if new_ctx.get("cid"): chat_session.google_cid = new_ctx.get("cid")
            if new_ctx.get("rid"): chat_session.google_rid = new_ctx.get("rid")
            if new_ctx.get("rcid"): chat_session.google_rcid = new_ctx.get("rcid")
            
            db.session.add(user_msg)
            db.session.add(model_msg)
            chat_session.updated_at = db.func.now()
            db.session.commit()

            return jsonify({
                "success": True,
                "text": response_data["text"],
                "session_id": chat_session.id,
                "usage": response_data.get("usage")
            })
        else:
            return jsonify({
                "success": False, 
                "error": response_data.get("error", "Ocorreu um erro interno na IA.")
            }), 502

    except Exception as e:
        db.session.rollback()
        logger.error(f"Erro Crítico no Playground: {str(e)}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500

# ==============================================================================
# NOVAS ROTAS: EXCLUSÃO DE HISTÓRICO DO PLAYGROUND
# ==============================================================================

@gemini_bp.route('/chat/clear', methods=['POST'])
@login_required
def clear_test_chat():
    """Apaga todo o histórico de testes do playground."""
    try:
        # Busca todas as sessões do cliente interno (client_id = 1)
        sessions = AIChatSession.query.filter_by(client_id=1).all()
        for s in sessions:
            AIChatMessage.query.filter_by(session_id=s.id).delete()
            db.session.delete(s)
        
        db.session.commit()
        flash('Todo o histórico de testes foi limpo com sucesso.', 'success')
    except Exception as e:
        db.session.rollback()
        logger.error(f"Erro ao limpar chat: {e}")
        flash('Ocorreu um erro ao tentar limpar o histórico.', 'danger')
        
    return redirect(url_for('gemini_ui.test_chat_interface'))


@gemini_bp.route('/chat/delete/<int:session_id>', methods=['POST'])
@login_required
def delete_single_test_chat(session_id):
    """Apaga apenas uma sessão de teste específica."""
    try:
        session = AIChatSession.query.get(session_id)
        if session and session.client_id == 1:
            AIChatMessage.query.filter_by(session_id=session.id).delete()
            db.session.delete(session)
            db.session.commit()
            return jsonify({"success": True})
            
        return jsonify({"success": False, "error": "Sessão não encontrada ou permissão negada."}), 404
    except Exception as e:
        db.session.rollback()
        return jsonify({"success": False, "error": str(e)}), 500