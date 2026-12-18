import importlib.util
from pathlib import Path
import pytest

path=Path(__file__).resolve().parents[2]/'hermes/plugins/jarvis_desktop/__init__.py'
spec=importlib.util.spec_from_file_location('jarvis_desktop',path)
plugin=importlib.util.module_from_spec(spec)
spec.loader.exec_module(plugin)


def test_overview_preserves_readings_and_faults_without_full_service_inventory():
    data={'sampled_at':123,'cpu_percent':47.2,'gpu':{'vram_total_mb':6141},'services':[{'unit':'running.service','active':'active'},{'unit':'broken.service','active':'failed'}],'desktop':{'clients':[{'class':'Terminal'},{'class':'Terminal'}]}}
    summary=plugin.telemetry_view(data)
    assert summary['cpu_percent']==47.2 and summary['gpu']['vram_total_mb']==6141
    assert summary['services']=={'running':1,'failed':[{'unit':'broken.service','active':'failed'}]}
    assert summary['desktop']['applications']==['Terminal']
    assert plugin.telemetry_view(data,'services')['services']==data['services']
    assert plugin.telemetry_view({'services':None})['services'] is None
    with pytest.raises(ValueError):plugin.telemetry_view(data,'terminal')


def test_summary_preserves_temperature_and_converts_reported_vram_units():
    summary=plugin.verified_summary({'cpu_percent':12,'ram':{'percent':40},'gpu':{'temperature':49,'vram_used_mb':3072,'vram_total_mb':6144},'disk':{'percent':90}})
    assert '49.0°C' in summary and '3.00 of 6.00 GiB' in summary
    assert not any(word in summary for word in ('critical','healthy','high temperature'))
    assert 'unavailable' in plugin.verified_summary({})


def test_general_browser_turn_omits_tools_from_provider_request():
    request = {'messages': [
        {'role': 'system', 'content': 'Jarvis profile\n\nAnswer this turn without tools.'},
        {'role': 'user', 'content': 'What is the capital of Japan?'},
    ], 'tools': [{'type': 'function', 'function': {'name': 'jarvis_telemetry'}}], 'tool_choice': 'auto'}
    changed = plugin.focus_web_chat(request, platform='api_server')['request']
    assert 'tools' not in changed and 'tool_choice' not in changed
    assert changed['messages'] == request['messages']
    assert 'tools' in request
    assert plugin.focus_web_chat(request, platform='cli') is None
    request['messages'][0]['content'] = 'Jarvis profile'
    request['messages'][1]['content'] = 'Answer this turn without tools.'
    assert plugin.focus_web_chat(request, platform='api_server') is None


def test_standalone_question_omits_old_diagnostics_from_model_context():
    system = {'role': 'system', 'content': 'Jarvis profile\n\nAnswer this turn without tools.'}
    prior_chat = [{'role': 'user', 'content': 'Hello'}, {'role': 'assistant', 'content': 'Good evening.'}]
    diagnostic = [
        {'role': 'user', 'content': 'Check CPU and GPU'},
        {'role': 'assistant', 'tool_calls': [{'function': {'name': 'jarvis_telemetry'}}]},
        {'role': 'tool', 'content': 'Measured readings.'},
        {'role': 'assistant', 'content': 'CPU usage is 20%.'},
    ]
    question = {'role': 'user', 'content': 'What is the capital of Japan?'}
    request = {'messages': [system, *prior_chat, *diagnostic, question], 'tools': []}
    focused = plugin.focus_web_chat(request, platform='api_server')['request']
    assert focused['messages'] == [system, *prior_chat, question]
    assert request['messages'] == [system, *prior_chat, *diagnostic, question]

    follow_up = {'role': 'user', 'content': 'Why was it that high?'}
    request['messages'][-1] = follow_up
    focused = plugin.focus_web_chat(request, platform='api_server')['request']
    assert focused['messages'] == [system, *prior_chat, *diagnostic, follow_up]


def test_live_reading_provider_request_hides_unrelated_tools():
    names = ['jarvis_telemetry', 'jarvis_processes', 'jarvis_memory_propose']
    request = {
        'messages': [{'role': 'system', 'content': 'Jarvis profile\n\nTools for this turn: jarvis_telemetry.'}],
        'tools': [{'type': 'function', 'function': {'name': name}} for name in names],
    }
    focused = plugin.focus_web_chat(request, platform='api_server')['request']
    assert [tool['function']['name'] for tool in focused['tools']] == ['jarvis_telemetry']
    assert len(request['tools']) == 3


def test_online_schema_for_weather_does_not_offer_search_or_local_actions():
    request = {'messages': [{'role':'system','content':'Profile\n\nOnline kinds: weather.\n\nTools for this turn: jarvis_online.'}],
               'tools': [{'function': {'name':'jarvis_memory_propose'}},
                         {'function': {'name':'jarvis_online','parameters':{'properties':{'kind':{'enum':['weather','search']},'query':{},'symbol':{}}}}}]}
    focused = plugin.focus_web_chat(request, platform='api_server')['request']
    assert len(focused['tools']) == 1
    props = focused['tools'][0]['function']['parameters']['properties']
    assert props == {'kind':{'enum':['weather']},'query':{}}
    assert 'symbol' in request['tools'][1]['function']['parameters']['properties']


def test_knowledge_turn_keeps_identity_and_question_but_discards_old_tool_noise():
    system = {'role':'system','content':'Jarvis profile\n\nGeneral knowledge question.\n\nAnswer this turn without tools.'}
    question = {'role':'user','content':'Tell me about operating systems.'}
    request = {'temperature':0.8, 'messages':[system, {'role':'user','content':'Run a report'},
               {'role':'tool','content':'CPU sample','name':'jarvis_telemetry'},
               {'role':'assistant','content':'Previous measurements.'}, question]}
    focused = plugin.focus_web_chat(request, platform='api_server')['request']
    assert focused['messages'] == [system, question]
    assert focused['temperature'] == 0.2
    assert request['temperature'] == 0.8


def test_overview_reports_only_requested_metric_for_single_resource(monkeypatch):
    import json
    from app.hermes import tool_summary
    data = {'cpu_percent':31, 'cpu_temperature':47, 'ram':{'used':2**30,'total':2**34,'percent':6.25}}
    monkeypatch.setattr(plugin, 'call', lambda path: json.dumps(data))
    rows = [{'role':'user'}, {'role':'tool','tool_name':'jarvis_telemetry','content':plugin.read_telemetry({})}]
    ram = tool_summary(rows, {'ram'})
    assert '16.0 GiB' in ram and 'CPU' not in ram
    cpu = tool_summary(rows, {'cpu'})
    assert '47.0°C' in cpu and 'RAM' not in cpu


def test_no_tools_after_a_clock_lookup_does_not_replay_the_call_schema():
    system = {'role':'system', 'content':'Profile\n\nAnswer this turn without tools.'}
    clock = {'role':'user','content':'What time is it?'}
    answer = {'role':'assistant','content':'It is noon.'}
    question = {'role':'user','content':'How do I run fastfetch in a terminal?'}
    request = {'messages':[system, clock,
        {'role':'assistant','tool_calls':[{'function':{'name':'jarvis_online'}}]},
        {'role':'tool','content':'clock data'}, answer, question]}
    focused = plugin.focus_web_chat(request, platform='api_server')['request']
    assert focused['messages'] == [system, clock, answer, question]


def test_native_ram_section_for_small_models(monkeypatch):
    import json
    from app.hermes import diagnostic_instructions
    monkeypatch.setattr(plugin, 'call', lambda path: json.dumps({'ram':{'used':2**30,'total':2**34,'percent':6.25}}))
    row = json.loads(plugin.read_telemetry({'section':'ram'}))
    assert row['covered'] == ['ram'] and '16.0 GiB' in row['verified_summary']
    assert 'section ram' in diagnostic_instructions({'ram'})


def test_pronoun_followup_uses_previous_user_subject_without_editing_history():
    system = {'role':'system','content':'Profile\n\nAnswer this turn without tools.'}
    question = {'role':'user','content':'And what was her role there?'}
    subject = {'role':'user','content':'Who was Ada Lovelace?'}
    request = {'messages':[system, subject, {'role':'assistant','content':'Ada worked on the Analytical Engine.'}, question]}
    result = plugin.focus_web_chat(request, platform='api_server')['request']
    assert 'Ada Lovelace' in result['messages'][-1]['content']
    assert result['messages'][-1]['content'].endswith(question['content'])
    assert question['content'] == 'And what was her role there?'
    request['messages'][-1] = {'role':'user','content':'Who was Grace Hopper?'}
    assert plugin.focus_web_chat(request, platform='api_server')['request']['messages'] == request['messages']
