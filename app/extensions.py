import os
import redis
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_migrate import Migrate
from celery import Celery
from flask_wtf.csrf import CSRFProtect
from flask_login import LoginManager

# Importação local da classe Config para parâmetros iniciais do Celery/Redis
from .config import Config

# ==============================================================================
# Instâncias Limpas das Extensões (O app será atrelado a elas na Factory)
# ==============================================================================
db = SQLAlchemy()
bcrypt = Bcrypt()
migrate = Migrate()
csrf = CSRFProtect()

# ==============================================================================
# Configuração do Gerenciador de Sessões (Painel Administrativo)
# ==============================================================================
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Por favor, faça login para acessar o painel de controle.'
login_manager.login_message_category = 'info'

# ==============================================================================
# Inicialização do Celery (Workers e Beat)
# ==============================================================================
# Registramos apenas as tasks pertinentes ao novo projeto
celery = Celery(
    __name__,
    broker=getattr(Config, 'broker_url', 'redis://redis:6379/0'),
    backend=getattr(Config, 'result_backend', 'redis://redis:6379/0'),
    include=[
        'app.tasks.gemini_tasks',
        'app.tasks.cleanup_tasks'
    ]
)

# ==============================================================================
# Conexão Nativa do Redis (Para Rate Limiting, WAF e Cache Rápido)
# ==============================================================================
try:
    redis_url_to_use = getattr(Config, 'broker_url', os.environ.get('CELERY_BROKER_URL', 'redis://redis:6379/0'))
    # decode_responses=True garante que os retornos venham como string e não bytes
    redis_client = redis.from_url(redis_url_to_use, decode_responses=True)
    
    # Teste de conexão silencioso (evita crash se o redis demorar a subir)
    try:
        redis_client.ping()
        print('--- DEBUG [extensions.py] --- Cliente Redis conectado com sucesso para Cache/WAF.')
    except Exception:
        pass
except Exception as e:
    print(f'--- ERRO [extensions.py] --- Falha crítica ao inicializar Redis: {e}')
    redis_client = None