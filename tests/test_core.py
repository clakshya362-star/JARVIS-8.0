import pytest
import jarvis_coding as coding
import jarvis_multiagent as ai
import jarvis_dev as dev
import jarvis_documents as docs
from jarvis_tools import Memory, Organizer
from jarvis_proactive import Proactive

@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(coding, 'BASE', tmp_path)
    return tmp_path

@pytest.mark.parametrize('name', ['../escape', 'CON', 'a/b', 'a b', ''])
def test_invalid_project(workspace, name):
    with pytest.raises(ValueError):
        coding.project(name)

def test_create_project(workspace):
    coding.create('demo', 'python')
    assert (workspace/'demo'/'main.py').is_file()
    with pytest.raises(FileExistsError):
        coding.create('demo', 'python')

@pytest.mark.parametrize('name', ['../main.py', 'CON.py', 'sub/main.py', 'run.exe'])
def test_invalid_target(workspace, name):
    with pytest.raises(ValueError):
        dev.target(workspace, name)

def test_proposal(monkeypatch):
    monkeypatch.setattr(ai, 'generate', lambda *args: '{"main.py":"print(1)"}')
    assert dev.proposal('demo', {}) == {'main.py': 'print(1)'}

def test_invalid_proposal(monkeypatch):
    monkeypatch.setattr(ai, 'generate', lambda *args: '[]')
    with pytest.raises(ValueError):
        dev.proposal('demo', {})

def test_router():
    assert ai.route('Python code') == 'qwen'
    assert ai.route('Explain photosynthesis') == 'llama'

def test_fallback(monkeypatch):
    def generate(model, prompt):
        if model == 'qwen':
            raise RuntimeError('offline')
        return 'answer'
    monkeypatch.setattr(ai, 'generate', generate)
    assert 'fallback llama' in ai.answer('Python code')

def test_document(tmp_path):
    p = tmp_path/'notes.txt'
    p.write_text('Example\n', encoding='utf-8')
    assert '[File 1, Line 1] Example' in docs.context([p])

def test_document_truncation(tmp_path):
    p = tmp_path/'notes.txt'
    p.write_text('x'*25000, encoding='utf-8')
    assert 'TRUNCATED' in docs.context([p])

def test_memory(tmp_path):
    m = Memory(tmp_path/'memory.db')
    n = m.save('fact', 'example')
    assert m.list() == [(n,'fact','example')]
    assert m.forget(n) == 1
    assert m.list() == []

def test_organizer(tmp_path):
    o = Organizer(tmp_path/'tasks.db')
    try:
        n = o.add('task','example')
        assert o.complete(n)
        assert not o.show('task')
        o.add('reminder','test',10)
        assert o.due_reminders(9) == []
        assert o.due_reminders(10) == ['test']
        assert o.due_reminders(11) == []
    finally:
        o.db.close()

def test_schedule(tmp_path):
    p = tmp_path/'schedule.json'
    a = Proactive(p)
    assert a.command('give me my morning briefing at 8 am','',lambda _:None)
    b = Proactive(p)
    assert b.data['schedules'][0]['time'] == '08:00'
    assert not b.enabled
