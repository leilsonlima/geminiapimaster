# ==============================================================================
# Gemini API Master - Modelos do Gateway (Clientes, Chaves e Logs)
# ==============================================================================

import uuid
from datetime import datetime
from app.extensions import db

# ==============================================================================
# 1. Clientes do Gateway (Aplicações/Usuários que consumirão a API)
# ==============================================================================
class ApiClient(db.Model):
    """
    Representa uma aplicação, empresa ou desenvolvedor que consome a API Master.
    Substitui a antiga tabela de 'Users' no contexto das integrações.
    """
    __tablename__ = 'api_clients'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False, unique=True)
    email = db.Column(db.String(150), nullable=True) # Contato técnico
    is_active = db.Column(db.Boolean, default=True)
    
    # Limites e Cotas (Rate Limiting e Billing)
    requests_per_minute = db.Column(db.Integer, default=60) # Limite de requisições por minuto
    max_monthly_tokens = db.Column(db.Integer, nullable=True) # Limite máximo de tokens/mês (None = Ilimitado)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relacionamentos
    keys = db.relationship('ApiKey', backref='client', lazy='dynamic', cascade="all, delete-orphan")
    logs = db.relationship('AccessLog', backref='client', lazy='dynamic', cascade="all, delete-orphan")

    def __repr__(self):
        return f"<ApiClient {self.name} (Active: {self.is_active})>"

# ==============================================================================
# 2. Chaves de API (Credenciais de Acesso)
# ==============================================================================
class ApiKey(db.Model):
    """
    Credenciais usadas pelos ApiClients para autenticar requisições no Gateway.
    Um cliente pode ter múltiplas chaves (ex: Produção, Homologação).
    """
    __tablename__ = 'api_keys'

    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey('api_clients.id'), nullable=False, index=True)
    
    # Token real usado no Header 'Authorization: Bearer <token>'
    # Indexado para busca rápida (O(1)) no banco de dados durante a validação da rota
    token = db.Column(db.String(128), unique=True, nullable=False, index=True, default=lambda: f"gm_{uuid.uuid4().hex}")
    
    name = db.Column(db.String(100), default="Chave Principal")
    is_active = db.Column(db.Boolean, default=True)
    expires_at = db.Column(db.DateTime, nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_used_at = db.Column(db.DateTime, nullable=True)

    def is_valid(self):
        """Verifica se a chave está ativa e dentro da validade."""
        if not self.is_active:
            return False
        if self.expires_at and datetime.utcnow() > self.expires_at:
            return False
        return True

    def __repr__(self):
        return f"<ApiKey {self.name} for ClientID {self.client_id}>"

# ==============================================================================
# 3. Logs de Acesso e Auditoria (WAF & Billing)
# ==============================================================================
class AccessLog(db.Model):
    """
    Registro detalhado de cada requisição que passa pelo Gateway.
    Essencial para rastreio de erros, consumo de tokens e painel de analytics.
    """
    __tablename__ = 'access_logs'

    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey('api_clients.id'), nullable=False, index=True)
    api_key_id = db.Column(db.Integer, db.ForeignKey('api_keys.id'), nullable=True, index=True)
    
    # Dados da Requisição (WAF)
    endpoint = db.Column(db.String(255), nullable=False)
    method = db.Column(db.String(10), nullable=False)
    status_code = db.Column(db.Integer, nullable=False)
    ip_address = db.Column(db.String(45), nullable=True)
    
    # Performance
    response_time_ms = db.Column(db.Integer, nullable=True)
    
    # Consumo (Billing)
    prompt_tokens = db.Column(db.Integer, default=0)
    completion_tokens = db.Column(db.Integer, default=0)
    total_tokens = db.Column(db.Integer, default=0)
    
    # Rastreabilidade Interna (Qual perfil do Gemini processou isso?)
    gemini_profile_id = db.Column(db.Integer, db.ForeignKey('gemini_profiles.id'), nullable=True)
    
    # Rastreabilidade Externa (ID da requisição devolvida pelo Google)
    google_request_id = db.Column(db.String(255), nullable=True)

    # Indexado pela data para permitir rotinas de limpeza (log rotation) rápidas
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def __repr__(self):
        return f"<AccessLog {self.method} {self.endpoint} [{self.status_code}]>"