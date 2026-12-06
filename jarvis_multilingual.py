import json, io, threading, tempfile, asyncio, os, time, re
from pathlib import Path
from faster_whisper import WhisperModel
from langdetect import detect, DetectorFactory
DetectorFactory.seed = 0
model = None
lock = threading.Lock()
language = 'auto'
online = False
last_language = 'en'
voices = {}
settings_path = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'JarvisDesktop' / 'voice.json'
settings = {'voice':'auto', 'rate':-5, 'pitch':-10, 'volume':0, 'gender':'Male'}
cancel_speech = threading.Event()
try:
    saved = json.loads(settings_path.read_text(encoding='utf-8'))
    for key in settings:
        if key in saved and type(saved[key]) is type(settings[key]): settings[key] = saved[key]
except (OSError, ValueError, TypeError): pass

def save_settings():
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = settings_path.with_suffix('.tmp')
    tmp.write_text(json.dumps(settings), encoding='utf-8')
    tmp.replace(settings_path)

def interrupt():
    cancel_speech.set()


def recognize(audio):
    global model, last_language
    with lock:
        if model is None:
            model = WhisperModel('small', device='cpu', compute_type='int8', local_files_only=True)
        segments, info = model.transcribe(io.BytesIO(audio.get_wav_data(convert_rate=16000, convert_width=2)), language=None if language=='auto' else language, beam_size=3, vad_filter=True, initial_prompt='Hey Jarvis. Jarvis.')
        text = ' '.join(s.text.strip() for s in segments).strip()
        if text:
            last_language = info.language
        return text

def prompt(question):
    target = language if language != 'auto' else last_language
    if language == 'auto' and len(question)>15:
        try: target = detect(question)
        except Exception: pass
    return f'Reply in the language of the user (preferred language code {target}). If translation is requested, follow the requested target language. User question: {question}'

async def synthesize(text, path):
    import edge_tts
    import pygame
    code = language if language != 'auto' else last_language
    try:
        if len(text)>20: code=detect(text)
    except Exception: pass
    code = {'zh-cn':'zh','zh-tw':'zh','iw':'he'}.get(code,code)
    if not voices:
        for v in await edge_tts.list_voices():
            voices.setdefault(v['Locale'].split('-')[0], []).append(v)
    options=voices.get(code, [])
    if not options: raise RuntimeError('No online voice for '+code)
    preferred = settings['voice']
    if preferred == 'auto' and code == 'en':
        preferred = 'en-GB-RyanNeural' if settings['gender'] == 'Male' else 'en-GB-SoniaNeural'
    voice = next((v for v in options if v['ShortName'].lower() == preferred.lower()), None)
    voice = voice or next((v for v in options if v['Gender']==settings['gender']), options[0])
    await asyncio.wait_for(edge_tts.Communicate(text, voice['ShortName'], rate=f"{settings['rate']:+d}%", pitch=f"{settings['pitch']:+d}Hz", volume=f"{settings['volume']:+d}%").save(path), timeout=60)
    if cancel_speech.is_set(): return
    if not pygame.mixer.get_init(): pygame.mixer.init()
    pygame.mixer.music.load(path)
    try:
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy() and not cancel_speech.is_set(): await asyncio.sleep(.1)
        pygame.mixer.music.stop()
    finally: pygame.mixer.music.unload()

def speak(text, fallback):
    if cancel_speech.is_set(): return
    if not online:
        return fallback(text)
    fd,path=tempfile.mkstemp(suffix='.mp3'); os.close(fd)
    try: asyncio.run(synthesize(str(text),path))
    except Exception:
        if not cancel_speech.is_set(): fallback(text)
    finally:
        try: os.unlink(path)
        except OSError: pass

def command(text, reply):
    global language, online
    if text == 'voice status':
        reply(f"Voice: {settings['voice']}; {settings['gender']}; speed {settings['rate']} percent; pitch {settings['pitch']} Hz; volume {settings['volume']} percent. Online: {online}."); return True
    if text in ('voice male', 'voice female', 'voice auto'):
        settings['voice'] = 'auto'
        if text != 'voice auto': settings['gender'] = text.split()[1].title()
        save_settings(); reply('Voice preference saved.'); return True
    if text.startswith('voice select '):
        value = text[13:].strip()
        if not re.fullmatch(r'[a-z]{2,3}-[a-z]{2,4}-[a-z0-9]+neural', value, re.I):
            reply('Enter a valid Edge neural voice name.'); return True
        settings['voice'] = value; save_settings(); reply('Voice preference saved.'); return True
    match = re.fullmatch(r'voice (speed|pitch|volume) ([+-]?\d+)', text)
    if match:
        key = {'speed':'rate','pitch':'pitch','volume':'volume'}[match[1]]
        value = int(match[2])
        if not -30 <= value <= 30: reply('Choose a value from minus 30 to plus 30.'); return True
        settings[key] = value; save_settings(); reply('Voice setting saved.'); return True
    if text=='language status':
        reply(f'Recognition: {language}. Last detected: {last_language}. Online voices: {online}.'); return True
    if text in ('online voices on','online voices off'):
        online=text.endswith(' on'); reply('Online voices enabled.' if online else 'Online voices disabled.'); return True
    if text.startswith('language '):
        code=text.split(' ',1)[1].strip()
        aliases={'english':'en','hindi':'hi','punjabi':'pa','spanish':'es','french':'fr','german':'de','japanese':'ja','korean':'ko','arabic':'ar','urdu':'ur','chinese':'zh','russian':'ru'}
        code=aliases.get(code,code)
        from faster_whisper.tokenizer import _LANGUAGE_CODES
        if code=='auto' or code in _LANGUAGE_CODES:
            language=code; reply('Recognition language: '+code)
        else: reply('Unsupported language code. Use language auto or a Whisper language code.')
        return True
    return False

# Only explicit, fixed shortcuts are mapped; AI text is never executed.
def normalize(text):
    text=re.sub(r'^(?:हे\s+)?(?:जार्विस|जारविस|जर्विस)[, .!?।]*','hey jarvis ',text,flags=re.I)
    return text
