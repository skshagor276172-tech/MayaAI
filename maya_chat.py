"""MAYA AI • বাংলা / English text chat, adapted from the PC engine.

Run: py maya_chat.py
Offline example: py maya_chat.py --demo
Choose your provider and enter a compatible chat model ID and API key.
Your prompts and recent conversation go to that provider and may incur fees.
No local chat log or key file. Type /clear to reset or /exit to quit.
"""
import getpass
import json
import re
import sys
import urllib.error
import urllib.request
import warnings
from urllib.parse import quote

BASE = {
    'Gemini': 'https://generativelanguage.googleapis.com/v1beta',
    'Groq': 'https://api.groq.com/openai/v1',
    'OpenRouter': 'https://openrouter.ai/api/v1',
    'OpenAI': 'https://api.openai.com/v1',
}
SYSTEM = ('You are MAYA, a conversational assistant. Understand Bengali, '
          'Banglish and English. Reply in the requested language, defaulting '
          'to Bengali for Banglish. You cannot perform device actions.')


class Problem(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):

    def redirect_request(self, *args):
        return None


def request(p, k, path, body=None):
    headers = {'x-goog-api-key': k} if p == 'Gemini' else {'Authorization': 'Bearer ' + k}
    headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(BASE[p] + path, None if body is None else json.dumps(body).encode(), headers)
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=45) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        msg = {400: 'Key, মডেল বা ইনপুট যাচাই করো।', 401: 'Key গ্রহণ করা হয়নি।', 402: 'ক্রেডিট পরীক্ষা করো।', 403: 'অনুমতি নেই।', 404: 'অন্য মডেল বাছাই করো।', 429: 'কোটা বা গতিসীমা পরীক্ষা করো।'}
        raise Problem(p + ' ' + str(e.code) + ' · ' + msg.get(e.code, 'পরে আবার চেষ্টা করো।')) from None
    except (OSError, ValueError):
        raise Problem('ইন্টারনেট বা সেবার সংযোগ পরীক্ষা করো।') from None


def chat(p, k, m, turns, system=SYSTEM):
    if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_./:-]{0,180}', m) or '..' in m:
        raise Problem('সঠিক Model ID দাও।')
    if p == 'Gemini':
        rows = [dict(role=r, parts=[dict(text=t)]) for r, t in turns]
        out = request(p, k, '/models/' + quote(m, safe='') + ':generateContent', dict(contents=rows, systemInstruction={'parts': [{'text': system}]}))
        answer = '\n'.join((part['text'] for c in out.get('candidates', [])[:1] for part in c.get('content', {}).get('parts', []) if 'text' in part and (not part.get('thought'))))
    else:
        rows = [dict(role='system', content=system)] + [dict(role='assistant' if r == 'model' else 'user', content=t) for r, t in turns]
        payload = dict(model=m, messages=rows)
        out = request(p, k, '/chat/completions', payload)
        answer = (out.get('choices') or [{}])[0].get('message', {}).get('content')
    if not isinstance(answer, str) or not answer.strip():
        raise Problem('উত্তর আসেনি। অন্য মডেল চেষ্টা করো।')
    return answer


def main():
    if sys.argv[1:] == ['--demo']:
        print('Offline demo • নমুনা কথোপকথন')
        print('You: Hello MAYA!\nMAYA: হ্যালো! কীভাবে সাহায্য করতে পারি?')
        return
    print('Messages and recent context go to your provider. API charges may apply.')
    providers = list(BASE)
    for i, name in enumerate(providers, 1):
        print(i, name)
    option = input('Provider [1-4]: ').strip()
    if option not in ('1', '2', '3', '4'):
        raise Problem('Choose a number from 1 to 4.')
    provider = providers[int(option) - 1]
    model = input('Chat model ID: ').strip()
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        key = getpass.getpass(provider + ' API key (hidden): ').strip()
    if not key or not key.isascii() or not key.isprintable():
        raise Problem('Invalid API key format.')
    history = []
    print('/clear clears context • /exit quits')
    while True:
        prompt = input('You: ').strip()
        if prompt == '/exit':
            return
        if prompt == '/clear':
            history.clear()
            print('Context cleared.')
            continue
        if not prompt:
            continue
        turns = history + [('user', prompt)]
        try:
            reply = chat(provider, key, model, turns)
        except Problem as error:
            print(error)
            continue
        print('MAYA:', ''.join(c for c in reply if c.isprintable() or c in '\n\t\u200c\u200d'))
        history = (turns + [('model', reply)])[-12:]


if __name__ == '__main__':
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print()
    except getpass.GetPassWarning:
        sys.exit('Use a terminal that supports hidden input.')
    except Problem as error:
        sys.exit(str(error))
    except (ValueError, TypeError, AttributeError, KeyError, IndexError):
        sys.exit('Unexpected input or response. Check your model and provider.')
