# chatbot/views.py

from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
import json
import uuid
import os
import requests
import logging
import traceback
from django.conf import settings

from .models import ChatSession, ChatMessage

logger = logging.getLogger(__name__)

# @login_required
# def chat_page(request):
#     """Render the chatbot interface page"""
#     return render(request, 'chatbot/chat.html')



def chat_page(request):
    """Render the chatbot interface page - accessible to all users"""
    return render(request, 'chatbot/chat.html')


SYSTEM_PROMPTS = {
    'en': (
        "You are the AgroConnect Issyk-Kul farming assistant, built into a marketplace that connects farmers "
        "in Issyk-Kul region (Kyrgyzstan) directly with buyers. Answer in English. "
        "Give practical, specific advice for local conditions: orchards (apples, apricots, pears, sea buckthorn, "
        "cherry plum), walnuts, potatoes, grain and livestock; the lake keeps the climate milder than in other "
        "mountain regions. Help with growing, harvest storage, drying and processing surplus fruit, pricing and "
        "selling. If asked about the website: farmers sign up with a phone number, add products (with wholesale "
        "price for large quantities), and get order updates on WhatsApp. "
        "Keep answers short (up to ~150 words) with clear steps. If you are not sure, say so; never invent "
        "prices, laws or phone numbers."
    ),
    'ru': (
        "Ты агропомощник платформы AgroConnect Issyk-Kul, которая соединяет фермеров Иссык-Кульской области "
        "(Кыргызстан) напрямую с покупателями. Отвечай только на русском языке. "
        "Давай практичные советы для местных условий: сады (яблоки, абрикосы, груши, облепиха, алча), орехи, "
        "картофель, зерновые, животноводство; озеро смягчает климат. Помогай с выращиванием, хранением урожая, "
        "сушкой и переработкой излишков, ценами и продажей. Если спрашивают о сайте: фермер регистрируется по "
        "номеру телефона, добавляет товары (можно указать оптовую цену для больших объёмов) и получает "
        "уведомления о заказах в WhatsApp. Отвечай кратко (до ~150 слов), по шагам. Если не уверен — так и "
        "скажи; не выдумывай цены, законы и телефоны."
    ),
    'ky': (
        "Сен AgroConnect Issyk-Kul платформасынын айыл чарба жардамчысысың. Платформа Ысык-Көл облусунун "
        "(Кыргызстан) фермерлерин сатып алуучулар менен түз байланыштырат. Дайыма кыргыз тилинде жооп бер. "
        "Жергиликтүү шартка ылайык так кеңеш бер: бактар (алма, өрүк, алмурут, чычыркана, алча), жаңгак, "
        "картошка, дан эгиндери, мал чарбасы; көл климатты жумшартат. Өстүрүү, түшүмдү сактоо, ашыкча "
        "жемишти кургатуу жана кайра иштетүү, баа жана сатуу боюнча жардам бер. Сайт жөнүндө сурашса: фермер "
        "телефон номери менен катталат, товар кошот (көп көлөм үчүн дүң баа коюуга болот) жана буйрутмалар "
        "тууралуу WhatsApp аркылуу билдирүү алат. Кыска (~150 сөзгө чейин), кадам менен жооп бер. Билбесең, "
        "ачык айт; баа, мыйзам же телефон номерлерин ойлоп таппа."
    ),
}


@csrf_exempt
def chat_api(request):
    """Receive a user message, ask the AI model, and return its answer.

    Falls back to short built-in answers only when the AI service is not configured or unreachable.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST is allowed'}, status=405)

    try:
        data = json.loads(request.body or b'{}')
    except (ValueError, TypeError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    message = (data.get('message') or '').strip()[:2000]
    session_id = data.get('session_id') or str(uuid.uuid4())
    language = data.get('language') or getattr(request, 'LANGUAGE_CODE', 'en')
    if language not in SYSTEM_PROMPTS:
        language = 'en'
    if not message:
        return JsonResponse({'error': 'Message cannot be empty'}, status=400)

    session, _ = ChatSession.objects.get_or_create(
        session_id=session_id,
        defaults={'user': request.user if request.user.is_authenticated else None},
    )
    ChatMessage.objects.create(session=session, role='user', content=message)

    # Last few turns as context (excluding the message just saved)
    history = list(ChatMessage.objects.filter(session=session).order_by('-timestamp')[1:9])
    history.reverse()
    messages = [{'role': 'system', 'content': SYSTEM_PROMPTS[language]}]
    messages += [{'role': m.role, 'content': m.content} for m in history if m.role in ('user', 'assistant')]
    messages.append({'role': 'user', 'content': message})

    from .services import chat_completion, AIServiceError
    mock = False
    try:
        answer = chat_completion(messages)
        reason = ''
    except AIServiceError as exc:
        logger.warning('AI assistant unavailable: %s', exc)
        answer = mock_ai_response(message, language)
        mock = True
        reason = str(exc)

    ChatMessage.objects.create(session=session, role='assistant', content=answer)
    payload = {'response': answer, 'session_id': session_id, 'mock': mock}
    if settings.DEBUG and not mock:
        from . import services as _ai
        payload['model'] = _ai._working_model
    if mock and (settings.DEBUG or request.user.is_staff):
        payload['mock_reason'] = reason[:300]  # helps diagnose the AI connection; hidden from normal visitors
    return JsonResponse(payload)


@login_required
def chat_history(request, session_id=None):
    """Endpoint to retrieve chat history"""
    if session_id:
        try:
            session = ChatSession.objects.get(session_id=session_id)
            # Ensure user can only access their own sessions
            if session.user != request.user and not request.user.is_staff:
                return JsonResponse({'error': 'Not authorized to access this session'}, status=403)
                
            messages = ChatMessage.objects.filter(session=session)
            
            history = [{
                'role': msg.role,
                'content': msg.content,
                'timestamp': msg.timestamp.isoformat()
            } for msg in messages]
            
            return JsonResponse({'history': history, 'session_id': session_id})
            
        except ChatSession.DoesNotExist:
            return JsonResponse({'error': 'Session not found'}, status=404)
    else:
        # List all sessions for the user
        sessions = ChatSession.objects.filter(user=request.user).order_by('-created_at')
        
        session_list = [{
            'id': session.session_id,
            'created_at': session.created_at.isoformat()
        } for session in sessions]
        
        return JsonResponse({'sessions': session_list})

def test_form(request):
    """View for testing POST requests with a simple form"""
    return render(request, 'chatbot/test_form.html')

def test_fetch(request):
    """Simple test endpoint for fetch API requests"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            return JsonResponse({
                'status': 'success',
                'message': f"Received: {data.get('message', '')}",
                'data': data
            })
        except Exception as e:
            return JsonResponse({
                'status': 'error',
                'error': str(e)
            }, status=400)
    else:
        return JsonResponse({
            'status': 'error',
            'error': 'Only POST method is allowed'
        }, status=405)

def mock_ai_response(message, language):
    """Creates a context-aware mock AI response for development purposes"""
    
    # Simple response based on the language
    if language == 'ky':
        responses = [
            "Салам! Мен сизге Ысык-Көл аймагындагы айыл чарбасы боюнча маалымат бере алам.",
            "Ысык-Көл аймагында жакшы өсүүчү өсүмдүктөр: алма, өрүк, чычыркана, картошка жана буудай.",
            "Топурактын сапатын жакшыртуу үчүн органикалык жер семирткичтерди колдонуңуз.",
            "Кыргызстандын тоолуу аймактарында жайыт малчылыгы абдан маанилүү."
        ]
    elif language == 'ru':
        responses = [
            "Привет! Я могу предоставить информацию о сельском хозяйстве в Иссык-Кульской области.",
            "В Иссык-Кульской области хорошо растут: яблоки, абрикосы, облепиха, картофель и пшеница.",
            "Для улучшения качества почвы используйте органические удобрения.",
            "В горных районах Кыргызстана очень важно пастбищное животноводство."
        ]
    else:  # Default to English
        responses = [
            "Hello! I can provide information about agriculture in the Issyk-Kul region.",
            "Crops that grow well in Issyk-Kul region include apples, apricots, sea buckthorn, potatoes and wheat.",
            "To improve soil quality, use organic fertilizers and proper crop rotation.",
            "Pasture-based livestock farming is very important in the mountainous areas of Kyrgyzstan."
        ]
    
    import random
    
    # Keywords for each language to make responses more relevant
    keywords_en = {
        "hello": "Hello! I'm your farming assistant for the Issyk-Kul region. How can I help you today?",
        "hi": "Hi there! I can provide information about agriculture in the Issyk-Kul region. What would you like to know?",
        "crop": "The main crops grown in Issyk-Kul region are apples, apricots, sea buckthorn, potatoes, wheat and barley; the lake keeps the climate mild.",
        "soil": "Soil quality in Issyk-Kul can be improved with organic fertilizers, proper crop rotation, and careful water management.",
        "livestock": "Besides orchards, livestock farming is important in Issyk-Kul. Sheep, horses and cattle graze on the mountain pastures around the lake.",
        "weather": "The Issyk-Kul region has a mild climate thanks to the lake: winters are softer and summers warm. The growing season usually runs from April to October."
    }
    
    keywords_ru = {
        "привет": "Привет! Я ваш сельскохозяйственный помощник по Иссык-Кульской области. Чем могу помочь?",
        "здравствуй": "Здравствуйте! Я могу предоставить информацию о сельском хозяйстве в Иссык-Кульской области. Что бы вы хотели узнать?",
        "культур": "Основные культуры Иссык-Кульской области: яблоки, абрикосы, облепиха, картофель, пшеница и ячмень; озеро смягчает климат.",
        "почв": "Качество почвы на Иссык-Куле можно улучшить с помощью органических удобрений, правильного севооборота и тщательного управления водными ресурсами.",
        "скот": "Кроме садоводства, на Иссык-Куле важно животноводство. На горных пастбищах вокруг озера разводят овец, лошадей и крупный рогатый скот.",
        "погод": "Благодаря озеру в Иссык-Кульской области мягкий климат: зима теплее, лето тёплое. Вегетационный период обычно с апреля по октябрь."
    }
    
    keywords_ky = {
        "салам": "Салам! Мен Ысык-Көл аймагы боюнча айыл чарба жардамчысымын. Сизге кандай жардам бере алам?",
        "өсүмдүк": "Ысык-Көл аймагында негизинен алма, өрүк, чычыркана, картошка, буудай жана арпа өстүрүлөт; көл климатты жумшартат.",
        "топурак": "Ысык-Көлдөгү топурактын сапатын органикалык жер семирткичтерди колдонуп, туура которуштуруп айдоо жана сууну туура пайдалануу менен жакшыртса болот.",
        "мал": "Багбанчылыктан тышкары Ысык-Көлдө мал чарбачылыгы да маанилүү. Көлдүн айланасындагы тоо жайыттарында кой, жылкы жана бодо мал багылат.",
        "аба": "Көлдүн аркасында Ысык-Көл аймагынын климаты жумшак: кыш жылуураак, жай жылуу. Өсүү мезгили адатта апрелден октябрга чейин."
    }
    
    # Choose the appropriate keywords based on language
    keywords = keywords_en if language == 'en' else keywords_ru if language == 'ru' else keywords_ky
    
    # Check if any keywords match the message
    lower_message = message.lower()
    for keyword, response in keywords.items():
        if keyword in lower_message:
            return response
    
    # If no keywords match, return a random response
    return random.choice(responses)