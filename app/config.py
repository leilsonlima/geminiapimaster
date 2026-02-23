import os
import sys
from dotenv import load_dotenv
from datetime import timedelta
from celery.schedules import crontab

# Carrega o .env da raiz do projeto
basedir = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))
dotenv_path = os.path.join(basedir, '.env')

print(f"--- DEBUG [config.py] --- Tentando carregar .env de: {dotenv_path}", file=sys.stderr)
loaded_dotenv = load_dotenv(dotenv_path, override=False)
print(f"--- DEBUG [config.py] --- load_dotenv retornou: {loaded_dotenv}", file=sys.stderr)

class Config:
    # ==========================================================
    # Configurações Básicas do Flask
    # ==========================================================
    PROJECT_NAME = os.environ.get('PROJECT_NAME', 'Gemini API Master')
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'sua_chave_secreta_super_segura_aqui'
    TIMEZONE = os.environ.get('TIMEZONE') or 'America/Sao_Paulo'
    
    # ==========================================================
    # Diretórios e Arquivos
    # ==========================================================
    # CORREÇÃO: Definição obrigatória do diretório de uploads
    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER', os.path.join(basedir, 'uploads'))
    
    # ==========================================================
    # Configurações do Banco de Dados (SQLAlchemy)
    # ==========================================================
    SQLALCHEMY_DATABASE_URI = os.environ.get('SQLALCHEMY_DATABASE_URI') or 'sqlite:///gemini_master.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Lógica validada do projeto original: Otimizações de pool para produção
    SQLALCHEMY_POOL_RECYCLE = int(os.environ.get('SQLALCHEMY_POOL_RECYCLE', 120))
    SQLALCHEMY_POOL_TIMEOUT = int(os.environ.get('SQLALCHEMY_POOL_TIMEOUT', 20))
    SQLALCHEMY_POOL_SIZE = int(os.environ.get('SQLALCHEMY_POOL_SIZE', 20))
    SQLALCHEMY_MAX_OVERFLOW = int(os.environ.get('SQLALCHEMY_MAX_OVERFLOW', 10))
    
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
        'pool_recycle': SQLALCHEMY_POOL_RECYCLE,
    }

    # ==========================================================
    # Configurações do Google Gemini Gateway
    # ==========================================================
    # Chave principal de Fallback, caso o banco de dados falhe
    GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')
    DEFAULT_GEMINI_MODEL = os.environ.get('DEFAULT_GEMINI_MODEL') or 'gemini-1.5-pro'

    # ==========================================================
    # Segurança e Criptografia
    # ==========================================================
    MASTER_ENCRYPTION_KEY = os.environ.get('MASTER_ENCRYPTION_KEY')
    ENCRYPTION_SALT = os.environ.get('ENCRYPTION_SALT')
    WTF_CSRF_SSL_STRICT = False 

    # ==========================================================
    # Configurações do Celery e Redis
    # ==========================================================
    broker_url = os.environ.get('CELERY_BROKER_URL') or 'redis://redis:6379/0'
    result_backend = os.environ.get('CELERY_RESULT_BACKEND') or 'redis://redis:6379/0'
    
    # Agendamento de Tarefas Assíncronas (Celery Beat) específicas do Master
    CELERY_BEAT_SCHEDULE = {
        'check-api-keys-health-every-15-min': {
            'task': 'app.tasks.gemini_tasks.check_keys_health_task',
            'schedule': crontab(minute='*/15'),
        },
        'access-log-retention-hourly': {
            'task': 'app.tasks.cleanup_tasks.run_access_log_retention',
            'schedule': crontab(minute=0), 
        },
        'daily-clear-logs': {
            'task': 'app.tasks.cleanup_tasks.enforce_log_retention_policies',
            'schedule': crontab(hour=3, minute=0),
        }
    }

    # ==========================================================
    # Configurações de Regras do Master / WAF
    # ==========================================================
    LOG_RETENTION_DAYS = int(os.environ.get('LOG_RETENTION_DAYS', 30))
    MAX_REQUESTS_PER_MINUTE = int(os.environ.get('MAX_REQUESTS_PER_MINUTE', 60))