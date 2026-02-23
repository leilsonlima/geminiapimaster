# ==============================================================================
# Gemini API Master - Formulários de Interface UI (WTForms)
# ==============================================================================

from flask_wtf import FlaskForm
from wtforms import StringField, BooleanField, FloatField, IntegerField, TextAreaField, SelectField, PasswordField
from wtforms.validators import DataRequired, Length, Optional, NumberRange, ValidationError
import json

from app.models.gemini_models import GeminiModelEnum, GeminiSafetyLevel, GeminiConnectionType

class GeminiWebCookieForm(FlaskForm):
    """
    Formulário para o cadastro de cookies do navegador.
    A validação garante que o JSON injetado é parseável.
    """
    name = StringField('Nome da Sessão de Cookie', validators=[
        DataRequired(message="O nome é obrigatório."),
        Length(max=100, message="O nome deve ter no máximo 100 caracteres.")
    ], description="Ex: Sessão Web Chrome 01")
    
    cookies_json = TextAreaField('JSON de Cookies (Exportado do Navegador)', validators=[
        DataRequired(message="O conteúdo do cookie é obrigatório.")
    ], description="Cole aqui o array JSON com os cookies de sessão.")

    def validate_cookies_json(self, field):
        """Validador customizado: impede o salvamento se não for um JSON válido."""
        try:
            parsed = json.loads(field.data)
            if not isinstance(parsed, (list, dict)):
                raise ValidationError("O JSON deve ser um array ou um objeto válido.")
        except ValueError:
            raise ValidationError("Formato JSON inválido. Verifique a sintaxe.")

class GeminiProfileForm(FlaskForm):
    """
    Formulário central para criação e edição de Perfis de IA (API Master Gateway).
    """
    # Dados Básicos
    name = StringField('Nome do Perfil', validators=[
        DataRequired(message="O nome do perfil é obrigatório."),
        Length(max=100)
    ], description="Nome único para ser chamado na API (ex: gemini-1.5-pro)")
    
    description = StringField('Descrição Interna', validators=[Optional(), Length(max=255)])
    is_active = BooleanField('Perfil Ativo', default=True)

    # Tipo de Conexão e Credenciais
    connection_type = SelectField('Tipo de Conexão', choices=[
        (GeminiConnectionType.OFFICIAL_API.value, 'API Oficial (Google Cloud / AI Studio)'),
        (GeminiConnectionType.WEB_CLIENT.value, 'Web Client (Não Oficial / gemini.google.com)')
    ], validators=[DataRequired()])
    
    # Campo tipo Password para ofuscar a chave ao digitar/editar
    api_key = PasswordField('Google API Key (Para API Oficial)', validators=[Optional(), Length(max=255)])
    
    # Será populado na view com os IDs dos cookies do banco
    cookie_id = SelectField('Vincular Cookie Web (Para Web Client)', coerce=int, choices=[], validators=[Optional()])

    # Configurações do Modelo
    model_name = SelectField('Modelo Gemini', choices=[
        (GeminiModelEnum.GEMINI_1_5_PRO.value, 'Gemini 1.5 Pro'),
        (GeminiModelEnum.GEMINI_1_5_FLASH.value, 'Gemini 1.5 Flash'),
        (GeminiModelEnum.GEMINI_1_5_FLASH_8B.value, 'Gemini 1.5 Flash 8B'),
        (GeminiModelEnum.GEMINI_2_0_FLASH_EXP.value, 'Gemini 2.0 Flash (Exp)')
    ], default=GeminiModelEnum.GEMINI_1_5_FLASH.value, validators=[DataRequired()])
    
    temperature = FloatField('Temperatura', default=1.0, validators=[
        Optional(), NumberRange(min=0.0, max=2.0, message="Deve estar entre 0.0 e 2.0")
    ], description="0: Respostas robóticas/exatas. 2: Máxima criatividade.")
    
    top_p = FloatField('Top-P', default=0.95, validators=[Optional(), NumberRange(min=0.0, max=1.0)])
    top_k = IntegerField('Top-K', default=40, validators=[Optional(), NumberRange(min=1)])
    max_output_tokens = IntegerField('Tokens Máximos de Saída', default=8192, validators=[Optional()])
    stop_sequences = StringField('Sequências de Parada (Stop Sequences)', validators=[Optional(), Length(max=255)], description="Separe as palavras por vírgula")
    response_mime_type = SelectField('Formato de Saída (MIME Type)', choices=[
        ('text/plain', 'Texto Simples'),
        ('application/json', 'Forçar JSON')
    ], default='text/plain')

    # Sistema
    system_instruction = TextAreaField('System Prompt (Instrução de Sistema)', validators=[Optional()], 
                                     description="Define a personalidade global que este perfil adotará.")
    enable_context_caching = BooleanField('Habilitar Context Caching', default=False)
    cached_content_name = StringField('ID do Cache do Google', validators=[Optional(), Length(max=255)])

    # Níveis de Segurança (Safety Rails)
    safety_harassment = SelectField('Assédio', choices=[(s.value, s.name) for s in GeminiSafetyLevel], default=GeminiSafetyLevel.BLOCK_NONE.value)
    safety_hate_speech = SelectField('Discurso de Ódio', choices=[(s.value, s.name) for s in GeminiSafetyLevel], default=GeminiSafetyLevel.BLOCK_NONE.value)
    safety_sexually_explicit = SelectField('Conteúdo Explícito', choices=[(s.value, s.name) for s in GeminiSafetyLevel], default=GeminiSafetyLevel.BLOCK_NONE.value)
    safety_dangerous_content = SelectField('Conteúdo Perigoso', choices=[(s.value, s.name) for s in GeminiSafetyLevel], default=GeminiSafetyLevel.BLOCK_NONE.value)
    safety_civic_integrity = SelectField('Integridade Cívica', choices=[(s.value, s.name) for s in GeminiSafetyLevel], default=GeminiSafetyLevel.BLOCK_NONE.value)

    def validate(self, extra_validators=None):
        """
        Validação de negócio cruzada.
        Garante que as dependências do tipo de conexão sejam respeitadas.
        """
        initial_validation = super(GeminiProfileForm, self).validate()
        if not initial_validation:
            return False

        # Validação específica da API Oficial
        if self.connection_type.data == GeminiConnectionType.OFFICIAL_API.value:
            # Se for criação (sem API Key prévia), obriga digitar a chave
            # (Em um fluxo de atualização real, trataríamos se o campo veio vazio para manter a antiga)
            if not self.api_key.data:
                self.api_key.errors.append('API Key é obrigatória para conexão Oficial.')
                return False

        # Validação específica do Web Client
        if self.connection_type.data == GeminiConnectionType.WEB_CLIENT.value:
            if not self.cookie_id.data or self.cookie_id.data <= 0:
                self.cookie_id.errors.append('Vincular um Cookie é obrigatório para a conexão Web Client.')
                return False

        return True