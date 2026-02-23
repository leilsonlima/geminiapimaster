# ==============================================================================
# Gemini API Master - Registry de Modelos (SQLAlchemy)
# ==============================================================================
# Este arquivo atua como o ponto central de importação. 
# Ao importar os modelos aqui, garantimos que eles sejam registrados no 
# Base Metadata do SQLAlchemy ANTES da inicialização do Flask-Migrate.

from app.extensions import db

# ==============================================================================
# Importação de Domínios
# (As importações serão descomentadas conforme criamos cada arquivo sequencialmente)
# ==============================================================================

# 1. Gateway & Auth (Gerenciamento de Clientes, Chaves de API e Limites)
from .gateway_models import ApiClient, ApiKey, AccessLog

# 2. Gemini Core (Perfis, Cookies Web e Parâmetros de IA)
from .gemini_models import GeminiProfile, GeminiWebCookie

# 3. Chat & Contexto (Sessões de conversa e histórico de prompts via API)
from .ai_chat_models import AIChatSession, AIChatMessage

# 4. Governança & Segurança (Regras de bloqueio, WAF e orçamentos de tokens)
#from .ai_governance_models import AIGovernanceProfile, AIActionLog

# 5. Soluções & Geração (Templates de prompts e bots geradores)
#from .ai_solution_models import AISolution, BotGenerator

# 6. Autenticação Administrativa
from .user_models import AdminUser