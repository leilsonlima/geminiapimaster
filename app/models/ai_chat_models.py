# ==============================================================================
# Gemini API Master - Modelos de Chat e Histórico de Contexto
# ==============================================================================

from datetime import datetime
from app.extensions import db

class AIChatSession(db.Model):
    """
    Representa uma sessão de conversa contínua consumida via API.
    Permite que o Gateway gerencie o histórico de contexto automaticamente para 
    o cliente, reduzindo a complexidade no lado de quem consome a API.
    """
    __tablename__ = 'ai_chat_sessions'

    id = db.Column(db.Integer, primary_key=True)
    
    # FK para o Cliente da API (Substitui o antigo User)
    client_id = db.Column(db.Integer, db.ForeignKey('api_clients.id'), nullable=False, index=True)
    
    # Opcional: Rastrear qual perfil do Gemini está ativo nesta sessão
    gemini_profile_id = db.Column(db.Integer, db.ForeignKey('gemini_profiles.id'), nullable=True)

    title = db.Column(db.String(255), nullable=False, default="Nova Conversa")
    is_archived = db.Column(db.Boolean, default=False)
    
    # ==========================================================================
    # Metadados do Google (Essenciais para a API Web/Não Oficial)
    # ==========================================================================
    google_cid = db.Column(db.String(255), nullable=True)  # Conversation ID
    google_rid = db.Column(db.String(255), nullable=True)  # Response ID
    google_rcid = db.Column(db.String(255), nullable=True) # Choice ID
    
    # Auditoria
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relacionamentos
    # Define o relacionamento com o ApiClient (Gateway)
    client = db.relationship('ApiClient', backref=db.backref('chat_sessions', lazy='dynamic', cascade="all, delete-orphan"))
    gemini_profile = db.relationship('GeminiProfile', backref=db.backref('chat_sessions', lazy='dynamic'))
    messages = db.relationship('AIChatMessage', backref='session', lazy='dynamic', cascade="all, delete-orphan", order_by="AIChatMessage.created_at")

    def __repr__(self):
        return f'<AIChatSession {self.id} - "{self.title}" (Client: {self.client_id})>'


class AIChatMessage(db.Model):
    """
    Armazena as mensagens individuais (Prompts do Cliente e Respostas da IA).
    """
    __tablename__ = 'ai_chat_messages'

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('ai_chat_sessions.id'), nullable=False, index=True)
    
    role = db.Column(db.String(20), nullable=False) # 'user' ou 'model'
    
    # db.Text resolve LONGTEXT no MySQL mas mantém compatibilidade com SQLite no dev local
    content = db.Column(db.Text, nullable=True) 
    
    # Suporte a Anexos (Imagens, Documentos enviados no prompt)
    has_attachment = db.Column(db.Boolean, default=False)
    attachment_path = db.Column(db.String(512), nullable=True) 
    attachment_type = db.Column(db.String(50), nullable=True)  
    
    # Controle de Tokens específico desta mensagem (Para faturamento granular)
    tokens_used = db.Column(db.Integer, default=0)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<AIChatMessage {self.id} ({self.role})>'