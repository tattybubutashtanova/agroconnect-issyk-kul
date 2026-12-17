import json
from unittest import mock

from django.test import TestCase, override_settings

from . import services


def _resp(status, payload):
    r = mock.Mock()
    r.status_code = status
    r.json.return_value = payload
    r.text = json.dumps(payload)
    return r


@override_settings(IO_INTELLIGENCE_API_KEY='test-key')
class ChatApiTests(TestCase):
    def setUp(self):
        services._working_model = None

    def send(self, text, lang='ru'):
        return self.client.post('/ru/chat/api/send/', json.dumps({'message': text, 'language': lang}),
                                content_type='application/json').json()

    def test_real_answer_from_model(self):
        with mock.patch('chatbot.services.requests.post', return_value=_resp(200, {
                'choices': [{'message': {'content': '<think>hmm</think>Обрезайте яблони в марте.'}}]})) as post:
            data = self.send('Когда обрезать яблони?')
        self.assertEqual(data['response'], 'Обрезайте яблони в марте.')
        self.assertFalse(data['mock'])
        body = post.call_args.kwargs['json']
        self.assertEqual(body['model'], 'nvidia/nemotron-3.5-super-vl')
        self.assertIn('русском', body['messages'][0]['content'])
        self.assertTrue(post.call_args.args[0].startswith('https://api.intelligence.io.solutions/api/v1/'))

    def test_retired_model_falls_back_to_listed_model(self):
        posts = [_resp(404, {'detail': 'model not found'}),
                 _resp(200, {'choices': [{'message': {'content': 'ok'}}]})]
        models = _resp(200, {'data': [{'id': 'BAAI/bge-embed'}, {'id': 'meta-llama/Llama-3.3-70B-Instruct-v2'}]})  # noqa
        models.raise_for_status = lambda: None
        with mock.patch('chatbot.services.requests.post', side_effect=posts) as post, \
                mock.patch('chatbot.services.requests.get', return_value=models):
            data = self.send('hi', 'en')
        self.assertEqual(data['response'], 'ok')
        self.assertEqual(post.call_args.kwargs['json']['model'], 'meta-llama/Llama-3.3-70B-Instruct-v2')

    def test_bad_key_uses_offline_answer(self):
        with mock.patch('chatbot.services.requests.post', return_value=_resp(401, {'error': 'bad key'})):
            data = self.send('салам', 'ky')
        self.assertTrue(data['mock'])
        self.assertTrue(data['response'])

    @override_settings(IO_INTELLIGENCE_API_KEY='')
    def test_no_key_uses_offline_answer(self):
        data = self.send('привет')
        self.assertTrue(data['mock'])

    def test_conversation_context_is_sent(self):
        with mock.patch('chatbot.services.requests.post', return_value=_resp(200, {
                'choices': [{'message': {'content': 'a1'}}]})) as post:
            r1 = self.client.post('/en/chat/api/send/', json.dumps({'message': 'q1', 'language': 'en'}),
                                  content_type='application/json').json()
            self.client.post('/en/chat/api/send/', json.dumps({'message': 'q2', 'language': 'en', 'session_id': r1['session_id']}),
                             content_type='application/json')
        roles = [m['role'] for m in post.call_args.kwargs['json']['messages']]
        self.assertEqual(roles, ['system', 'user', 'assistant', 'user'])


@override_settings(IO_INTELLIGENCE_API_KEY='test-key')
class TierTests(TestCase):
    def test_paid_model_falls_back_to_free_model(self):
        services._working_model = None
        posts = [_resp(402, {'detail': 'requires a higher tier'}),
                 _resp(200, {'choices': [{'message': {'content': 'free answer'}}]})]
        models = _resp(200, {'data': [{'id': 'big/Model-405B-Instruct'}, {'id': 'mistralai/Mistral-Small-24B-Instruct'}]})
        models.raise_for_status = lambda: None
        with mock.patch('chatbot.services.requests.post', side_effect=posts) as post, \
                mock.patch('chatbot.services.requests.get', return_value=models):
            r = self.client.post('/en/chat/api/send/', json.dumps({'message': 'hi', 'language': 'en'}),
                                 content_type='application/json').json()
        self.assertEqual(r['response'], 'free answer')
        self.assertEqual(post.call_args.kwargs['json']['model'], 'mistralai/Mistral-Small-24B-Instruct')
