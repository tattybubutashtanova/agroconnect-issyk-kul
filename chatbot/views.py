# chatbot/views.py

from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
import json
import uuid
import os
import requests
import traceback
from django.conf import settings

from .models import ChatSession, ChatMessage

# @login_required
# def chat_page(request):
#     """Render the chatbot interface page"""
#     return render(request, 'chatbot/chat.html')



def chat_page(request):
    """Render the chatbot interface page - accessible to all users"""
    return render(request, 'chatbot/chat.html')


@csrf_exempt
def chat_api(request):
    """API endpoint to handle chat messages"""
    print(f"Request method: {request.method}")
    
    if request.method != 'POST':
        return JsonResponse({'error': f'Only POST method is allowed. You sent {request.method}'}, status=405)
    
    try:
        # Parse the JSON data from the request body
        data = json.loads(request.body)
        message = data.get('message', '').strip()
        session_id = data.get('session_id', str(uuid.uuid4()))
        language = data.get('language', 'en')
        
        print(f"Received message: {message}")
        print(f"Session ID: {session_id}")
        print(f"Language: {language}")
        
        if not message:
            return JsonResponse({'error': 'Message cannot be empty'}, status=400)
            
        # Ensure session_id is never None
        if not session_id:
            session_id = str(uuid.uuid4())
            
        # Get or create a chat session using try/except to avoid NULL session_id
        try:
            session = ChatSession.objects.get(session_id=session_id)
        except ChatSession.DoesNotExist:
            session = ChatSession.objects.create(
                session_id=session_id,
                user=request.user if request.user.is_authenticated else None
            )
        
        # Save user message
        ChatMessage.objects.create(
            session=session,
            role='user',
            content=message
        )
        
        # Get API key from settings
        api_key = settings.IO_INTELLIGENCE_API_KEY
        
        # Prepare language-specific system instructions
        if language == 'ky':
            system_message = (
                "Сиз айыл чарба боюнча жардам берүүчү ассистентсиз. "
                "Сиз Ысык-Көл облусундагы айыл чарбасы жөнүндө билимдүүсүз. "
                "Бардык суроолорго кыргызча жооп бериңиз. "
                "Ысык-Көл облусу - Кыргызстандын түндүк-чыгышындагы көлдүн айланасындагы аймак, климаты жумшак, "
                "негизинен жемиш багбанчылыгы (алма, өрүк, чычырканак), картошка, дан эгиндери жана мал чарбачылыгы өнүккөн."
            )
        elif language == 'ru':
            system_message = (
                "Вы ассистент по сельскому хозяйству, обладающий знаниями о сельском хозяйстве "
                "в Иссык-Кульской области Кыргызстана. Пожалуйста, отвечайте на все вопросы на русском языке. "
                "Иссык-Кульская область - регион вокруг озера Иссык-Куль с мягким климатом, "
                "известный садоводством (яблоки, абрикосы, облепиха), картофелем, зерновыми и животноводством."
            )
        else:
            system_message = (
                "You are a helpful farming assistant knowledgeable about agriculture "
                "in Issyk-Kul region of Kyrgyzstan. Please respond in English. "
                "The Issyk-Kul region surrounds Lake Issyk-Kul and has a mild lakeside climate; "
                "it is known for orchards (apples, apricots, sea buckthorn), potatoes, grain and livestock."
            )
        
        # Get previous messages for context (limited to recent messages)
        previous_messages = list(ChatMessage.objects.filter(session=session).order_by('-timestamp')[1:6])
        previous_messages.reverse()  # Reverse to get chronological order
        
        # Format messages for the API
        messages = [
            {"role": "system", "content": system_message}
        ]
        
        # Add previous conversation context if available
        for msg in previous_messages:
            messages.append({"role": msg.role, "content": msg.content})
        
        # Add the current user message
        messages.append({"role": "user", "content": message})
        
        # Set up headers for API request
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        # Define possible endpoints and models to try
        endpoints = [
            "https://api.io.net/v1/chat/completions",
            "https://api.io.net/ai/v1/chat/completions",
            "https://api.io.net/ai/chat/completions"
        ]
        
        models = [
            "llama-3-70b-chat",
            "llama-3",
            "llama-3-8b-chat",
            "claude-3-opus",
            "gpt-4"
        ]
        
        response_received = False
        
        # Try different endpoints and models until one works
        for endpoint in endpoints:
            if response_received:
                break
                
            for model in models:
                if response_received:
                    break
                    
                print(f"Trying endpoint: {endpoint} with model: {model}")
                
                try:
                    api_data = {
                        "model": model,
                        "messages": messages,
                        "temperature": 0.7,
                        "max_tokens": 800
                    }
                    
                    response = requests.post(
                        endpoint,
                        headers=headers,
                        json=api_data,
                        timeout=15
                    )
                    
                    print(f"Response status: {response.status_code}")
                    
                    if response.status_code == 200:
                        response_received = True
                        response_data = response.json()
                        print(f"Response data: {response_data}")
                        
                        # Extract the assistant's message from the response
                        try:
                            assistant_message = response_data['choices'][0]['message']['content']
                        except (KeyError, IndexError):
                            try:
                                # Alternative format
                                assistant_message = response_data.get('response') or response_data.get('output', '')
                            except (KeyError, TypeError):
                                # Just use the whole response as a last resort
                                assistant_message = str(response_data)
                        
                        # Log the successful endpoint and model
                        print(f"✅ Success with endpoint: {endpoint} and model: {model}")
                        
                        # Save assistant message
                        ChatMessage.objects.create(
                            session=session,
                            role='assistant',
                            content=assistant_message
                        )
                        
                        return JsonResponse({
                            'response': assistant_message,
                            'session_id': session_id
                        })
                    else:
                        try:
                            error_data = response.json()
                            error_msg = error_data.get('error', {}).get('message', str(error_data))
                        except:
                            error_msg = response.text
                            
                        print(f"Error with endpoint {endpoint} and model {model}: {error_msg}")
                except Exception as e:
                    print(f"Exception with endpoint {endpoint} and model {model}: {str(e)}")
        
        # If no successful API response was received, fall back to mock response
        print("All API combinations failed, using mock response.")
        assistant_message = mock_ai_response(message, language)
        
        # Save mock assistant message
        ChatMessage.objects.create(
            session=session,
            role='assistant',
            content=assistant_message
        )
        
        return JsonResponse({
            'response': assistant_message,
            'session_id': session_id,
            'mock': True
        })
        
    except Exception as e:
        error_traceback = traceback.format_exc()
        print(f"Exception in chat_api: {str(e)}")
        print(error_traceback)
        
        # Try to use mock response even in case of general error
        try:
            if 'message' in locals() and 'language' in locals():
                assistant_message = mock_ai_response(message, language)
            else:
                assistant_message = "I'm sorry, I encountered an error processing your request."
                
            # Create a new session ID if needed
            if 'session_id' not in locals() or session_id is None:
                session_id = str(uuid.uuid4())
                
            return JsonResponse({
                'response': assistant_message,
                'error': str(e),
                'session_id': session_id,
                'mock': True
            })
        except:
            return JsonResponse({
                'error': str(e),
                'traceback': error_traceback,
                'session_id': session_id if 'session_id' in locals() else None
            }, status=500)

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

def debug_endpoint(request):
    """Debug endpoint to help troubleshooting"""
    return JsonResponse({
        'method': request.method,
        'path': request.path,
        'headers': dict(request.headers),
        'cookies': request.COOKIES,
        'GET': dict(request.GET),
        'POST': dict(request.POST),
        'body': request.body.decode() if request.body else None,
        'user': str(request.user),
        'is_ajax': request.headers.get('x-requested-with') == 'XMLHttpRequest',
        'content_type': request.content_type,
        'language': request.LANGUAGE_CODE,
    })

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