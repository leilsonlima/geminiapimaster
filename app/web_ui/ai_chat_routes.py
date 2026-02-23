import os
import uuid
from flask import Blueprint, render_template, request, jsonify, current_app
from flask_login import login_required
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models.gemini_models import GeminiProfile
from app.models.gateway_models import ApiClient # CORREÇÃO: Importando o Cliente
from app.models.ai_chat_models import AIChatSession, AIChatMessage
from app.services.gemini_service import GeminiService

gemini_ui_chat_bp = Blueprint('gemini_chat', __name__, url_prefix='/admin/playground')

def get_or_create_internal_client():
    """Cria um cliente interno no Gateway apenas para associar aos testes do Playground."""
    client = ApiClient.query.filter_by(name="Internal_Playground").first()
    if not client:
        client = ApiClient(
            name="Internal_Playground", 
            email="admin@interno.local", 
            is_active=True
        )
        db.session.add(client)
        db.session.commit()
    return client.id

@gemini_ui_chat_bp.route('/')
@login_required
def playground():
    profiles = GeminiProfile.query.filter_by(is_active=True).all()
    
    # Busca sessões apenas do cliente interno do playground
    internal_client_id = get_or_create_internal_client()
    sessions = AIChatSession.query.filter_by(client_id=internal_client_id).order_by(
        AIChatSession.updated_at.desc()
    ).limit(15).all()
    
    return render_template('web_ui/ai_chat/chat.html', profiles=profiles, sessions=sessions)

@gemini_ui_chat_bp.route('/send', methods=['POST'])
@login_required
def send_test_message():
    prompt = request.form.get('prompt', '').strip()
    profile_name = request.form.get('profile')
    session_id = request.form.get('session_id')
    file = request.files.get('file')

    if not prompt and not file:
        return jsonify({"success": False, "error": "Prompt ou arquivo vazio"}), 400

    try:
        internal_client_id = get_or_create_internal_client()

        # 1. Gerenciamento de Sessão de Chat
        if session_id:
            chat_session = AIChatSession.query.filter_by(id=session_id).first()
        else:
            profile = GeminiProfile.query.filter_by(name=profile_name).first()
            profile_id = profile.id if profile else None

            chat_session = AIChatSession(
                title=prompt[:50] if prompt else "Anexo via Playground",
                gemini_profile_id=profile_id,
                client_id=internal_client_id # <-- CORREÇÃO APLICADA: Evita o erro de NULL
            )
            db.session.add(chat_session)
            db.session.commit()

        # 2. Processamento do Anexo
        file_content = None
        file_name = None
        file_mime = None
        
        if file:
            file_name = secure_filename(file.filename)
            file_mime = file.content_type
            file_content = file.read()

        # 3. Restauração de Contexto (Web Client IDs)
        context_ids = {}
        if chat_session.google_cid:
            context_ids = {
                "cid": chat_session.google_cid,
                "rid": chat_session.google_rid,
                "rcid": chat_session.google_rcid
            }

        # 4. Aciona o Serviço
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
            
            # Atualiza IDs de Contexto para a próxima chamada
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
        current_app.logger.error(f"Erro Crítico no Playground: {str(e)}", exc_info=True)
        return jsonify({"success": False, "error": str(e)}), 500