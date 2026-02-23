# ==============================================================================
# Gemini API Master - Rotas de API REST (Gateway Frontend)
# ==============================================================================

import time
import logging
from functools import wraps
from flask import Blueprint, request, jsonify, g, current_app

from app.extensions import db, csrf, redis_client
from app.models.gateway_models import ApiKey, AccessLog
from app.models.gemini_models import GeminiProfile
from app.models.ai_chat_models import AIChatSession, AIChatMessage
from app.services.gemini_service import GeminiService

logger = logging.getLogger(__name__)

# Criamos o Blueprint. O prefixo será definido no registro em __init__.py (ex: /api)
api_bp = Blueprint('api', __name__)

# ==============================================================================
# Middlewares e Decorators
# ==============================================================================
def require_api_key(f):
    """
    Decorator para validar o Bearer Token, injetar o Cliente no contexto global (g)
    e aplicar políticas de Rate Limiting via Redis.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({"error": "Autenticação requerida. Formato: 'Authorization: Bearer <seu_token>'"}), 401

        token = auth_header.split(" ")[1]
        
        # 1. Validação de Credenciais no Banco
        api_key = ApiKey.query.filter_by(token=token).first()
        if not api_key or not api_key.is_valid() or not api_key.client.is_active:
            return jsonify({"error": "Chave de API inválida, inativa ou expirada."}), 403

        client = api_key.client

        # 2. Rate Limiting via Redis (Performance O(1))
        if redis_client:
            redis_key = f"rate_limit:client:{client.id}"
            current_requests = redis_client.get(redis_key)
            
            if current_requests and int(current_requests) >= client.requests_per_minute:
                logger.warning(f"[WAF] Rate limit excedido para ClientID {client.id}")
                return jsonify({"error": "Too Many Requests. Limite de requisições excedido."}), 429
            
            # Incrementa o contador ou cria com expiração de 60 segundos
            pipe = redis_client.pipeline()
            pipe.incr(redis_key)
            pipe.expire(redis_key, 60)
            pipe.execute()

        # Injeta os dados na requisição atual
        g.api_key = api_key
        g.client = client
        g.start_time = time.time()
        
        return f(*args, **kwargs)
    return decorated

def log_api_access(response, endpoint, profile_id=None, tokens_used=None):
    """
    Registra a requisição no AccessLog para auditoria e faturamento (Billing).
    É chamado no final de cada rota de API.
    """
    try:
        latency_ms = int((time.time() - getattr(g, 'start_time', time.time())) * 1000)
        
        log_entry = AccessLog(
            client_id=g.client.id,
            api_key_id=g.api_key.id,
            endpoint=endpoint,
            method=request.method,
            status_code=response.status_code,
            ip_address=request.remote_addr,
            response_time_ms=latency_ms,
            gemini_profile_id=profile_id,
            prompt_tokens=tokens_used.get("prompt_tokens", 0) if tokens_used else 0,
            completion_tokens=tokens_used.get("completion_tokens", 0) if tokens_used else 0,
            total_tokens=tokens_used.get("total_tokens", 0) if tokens_used else 0
        )
        
        # Atualiza a data de último uso da chave
        g.api_key.last_used_at = db.func.now()
        
        db.session.add(log_entry)
        db.session.commit()
    except Exception as e:
        logger.error(f"Erro ao salvar AccessLog: {e}")
        db.session.rollback()

# ==============================================================================
# Rotas (Endpoints)
# ==============================================================================

@api_bp.route('/v1/chat/completions', methods=['POST'])
@csrf.exempt # APIs não usam CSRF, usam Bearer Token
@require_api_key
def chat_completions():
    """
    Endpoint principal para geração de texto.
    Aceita parâmetros de qual perfil usar, o prompt e IDs de sessão para histórico.
    """
    data = request.get_json()
    if not data:
        return jsonify({"error": "Payload JSON inválido ou ausente."}), 400

    profile_name = data.get("profile", current_app.config.get("DEFAULT_GEMINI_MODEL", "gemini-1.5-pro"))
    prompt = data.get("prompt")
    session_id = data.get("session_id") # Opcional: para manter contexto
    system_instruction = data.get("system_instruction") # Opcional: sobrescreve a do banco
    
    if not prompt:
        return jsonify({"error": "O campo 'prompt' é obrigatório."}), 400

    # 1. Validação do Perfil
    profile = GeminiProfile.query.filter_by(name=profile_name, is_active=True).first()
    if not profile:
        resp = jsonify({"error": f"Perfil '{profile_name}' não encontrado ou inativo no Gateway."})
        resp.status_code = 404
        log_api_access(resp, "/v1/chat/completions")
        return resp

    # 2. Gerenciamento Automático de Contexto (Sessões)
    context_ids = {}
    session_record = None
    
    if session_id:
        session_record = AIChatSession.query.filter_by(id=session_id, client_id=g.client.id).first()
        if session_record:
            # Se for Web Client, passa os IDs internos do Google
            context_ids = {
                "cid": session_record.google_cid,
                "rid": session_record.google_rid,
                "rcid": session_record.google_rcid
            }
            # Adiciona a mensagem do usuário no histórico local
            user_msg = AIChatMessage(session_id=session_record.id, role='user', content=prompt)
            db.session.add(user_msg)
            db.session.commit()

    # 3. Processamento via Service
    result = GeminiService.generate_content(
        profile_name=profile_name,
        prompt=prompt,
        system_instruction_override=system_instruction,
        context_ids=context_ids
    )

    # 4. Formatação da Resposta e Logs
    if result.get("success"):
        response_data = {
            "id": f"gemini-{int(time.time())}",
            "object": "chat.completion",
            "model": profile_name,
            "choices": [{
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": result.get("text")
                },
                "finish_reason": "stop"
            }],
            "usage": result.get("usage", {})
        }
        
        # Atualiza a sessão com a resposta da IA e metadados do Web Client (se aplicável)
        if session_record:
            ai_msg = AIChatMessage(session_id=session_record.id, role='model', content=result.get("text"), tokens_used=result.get("usage", {}).get("total_tokens", 0))
            
            new_ctx = result.get("context_ids", {})
            if new_ctx.get("cid"): session_record.google_cid = new_ctx.get("cid")
            if new_ctx.get("rid"): session_record.google_rid = new_ctx.get("rid")
            if new_ctx.get("rcid"): session_record.google_rcid = new_ctx.get("rcid")
            
            db.session.add(ai_msg)
            db.session.commit()

        resp = jsonify(response_data)
        resp.status_code = 200
        log_api_access(resp, "/v1/chat/completions", profile.id, result.get("usage"))
        return resp
    else:
        resp = jsonify({"error": result.get("error", "Erro interno no provedor de IA")})
        resp.status_code = 502 # Bad Gateway
        log_api_access(resp, "/v1/chat/completions", profile.id)
        return resp


@api_bp.route('/v1/chat/sessions', methods=['POST'])
@csrf.exempt
@require_api_key
def create_session():
    """Cria uma nova sessão de chat isolada para o cliente manter contexto."""
    data = request.get_json() or {}
    title = data.get("title", "Nova Conversa API")
    profile_name = data.get("profile")

    profile_id = None
    if profile_name:
        profile = GeminiProfile.query.filter_by(name=profile_name).first()
        if profile: profile_id = profile.id

    new_session = AIChatSession(
        client_id=g.client.id,
        title=title,
        gemini_profile_id=profile_id
    )
    db.session.add(new_session)
    db.session.commit()

    resp = jsonify({"success": True, "session_id": new_session.id, "title": title})
    resp.status_code = 201
    log_api_access(resp, "/v1/chat/sessions")
    return resp