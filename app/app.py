from app import create_app, db
from app.models.user_models import AdminUser
from app.models.gateway_models import ApiClient, ApiKey
from app.models.gemini_models import GeminiProfile, GeminiWebCookie

# Cria a instância da aplicação baseada no ambiente
app = create_app(os.getenv('FLASK_CONFIG') or 'default')

@app.shell_context_processor
def make_shell_context():
    """Permite testar modelos diretamente no terminal via 'flask shell'."""
    return {
        'db': db, 
        'AdminUser': AdminUser, 
        'ApiClient': ApiClient, 
        'GeminiProfile': GeminiProfile
    }

if __name__ == '__main__':
    # Em produção, usaremos Gunicorn. Aqui é apenas para dev local.
    app.run(host='0.0.0.0', port=5000)