import asyncio
import json
import httpx
import pytest
from app.config import Settings
from app.hermes import HermesClient,HermesError,SAFE_TOOLS,live_request,online_kinds

def safe_settings(tmp_path):
    home=tmp_path/'profile'; home.mkdir(exist_ok=True)
    (home/'config.yaml').write_text(json.dumps({'model':{'provider':'custom','base_url':'http://127.0.0.1:11434/v1','default':'local-qwen:latest'},'platform_toolsets':{'api_server':['jarvis_desktop','no_mcp']},'plugins':{'enabled':['jarvis_desktop']},'auxiliary':{'background_review':{'enabled':False}}}))
    return Settings(state_dir=tmp_path,hermes_key='test',hermes_home=home)


def test_safe_tool_discovery_current_envelope(tmp_path):
    def handler(request):
        if request.url.path=='/api/show':
            assert 'authorization' not in request.headers
            return httpx.Response(200,json={'parameters':'num_ctx 64000'})
        if request.url.path=='/v1/capabilities':return httpx.Response(200,json={'features':{'run_stop':True}})
        return httpx.Response(200,json={'object':'list','data':[{'enabled':True,'tools':sorted(SAFE_TOOLS)}]})
    async def run():
        client=HermesClient(safe_settings(tmp_path),httpx.MockTransport(handler))
        try:assert (await client.preflight())['connected']
        finally:await client.close()
    asyncio.run(run())


def test_rejects_ignored_context_override_before_chat(tmp_path):
    def handler(request):
        if request.url.path=='/v1/capabilities':return httpx.Response(200,json={})
        if request.url.path=='/api/show':return httpx.Response(200,json={'parameters':'num_ctx 4096'})
        return httpx.Response(200,json={'data':[{'enabled':True,'tools':sorted(SAFE_TOOLS)}]})
    async def run():
        client=HermesClient(safe_settings(tmp_path),httpx.MockTransport(handler))
        try:
            with pytest.raises(HermesError,match='64,000'):
                await client.preflight()
        finally:await client.close()
    asyncio.run(run())


def test_rejects_unrestricted_hermes(tmp_path):
    def handler(request):
        if request.url.path=='/v1/capabilities':return httpx.Response(200,json={})
        return httpx.Response(200,json={'data':[{'enabled':True,'tools':['jarvis_telemetry','terminal']}]})
    async def run():
        client=HermesClient(safe_settings(tmp_path),httpx.MockTransport(handler))
        try:
            with pytest.raises(HermesError):await client.preflight()
        finally:await client.close()
    asyncio.run(run())


def test_stream_does_not_duplicate_history_or_expose_tool_arguments(tmp_path):
    def handler(request):
        if request.method=='GET':return httpx.Response(200,json={'data':[{'role':'user','content':'Check CPU and GPU'},{'role':'tool','content':json.dumps({'source':'jarvis_desktop/v1','covered':['cpu','gpu'],'verified_summary':'Verified readings.'})}]})
        assert request.headers['x-hermes-session-id']=='session-test'
        body=json.loads(request.content)
        assert body['messages'][-1]=={'role':'user','content':'Check CPU and GPU'}
        assert [m['role'] for m in body['messages']]==['system','user']
        data='event: hermes.tool.progress\ndata: '+json.dumps({'tool_name':'jarvis_telemetry','args':{'secret':'NEVER-EXPOSE'}})+'\n\n'
        data+='data: '+json.dumps({'choices':[{'delta':{'content':'Verified readings.'}}]})+'\n\ndata: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'
        return httpx.Response(200,content=data,headers={'content-type':'text/event-stream'})
    async def run():
        client=HermesClient(Settings(state_dir=tmp_path,hermes_key='test'),httpx.MockTransport(handler))
        try:
            result=[r async for r in client.stream('Check CPU and GPU','session-test','request-test')]
            assert result[-1]['type']=='done'
            assert 'NEVER-EXPOSE' not in json.dumps(result)
            assert any(r['type']=='tool' for r in result)
        finally:await client.close()
    asyncio.run(run())


@pytest.mark.parametrize('prompt', [
    'How do I check CPU temperature on Linux?',
    'What is normal GPU temperature when gaming?',
    'Explain the difference between RAM and disk usage.',
    'Tell me a joke about a laptop health report.',
    'Translate "check my CPU usage" into Cebuano.',
    'What does this report say about the healthcare system?',
])
def test_general_questions_are_not_live_diagnostics(prompt):
    assert not live_request(prompt)


@pytest.mark.parametrize('prompt', [
    'Check the system.', 'How is my laptop doing?', 'Why is my laptop slow?',
    'What is my system status?', 'What is the status of my computer?',
    'Tell me about my CPU usage.', 'How hot is my GPU?', 'How much RAM do I have?',
    'What is the temperature of my CPU?', 'What is my battery at?',
    'What is my CPU temperature?', 'GPU temperature?', 'How much RAM am I using?',
    'Show me which apps are open.', 'Check CPU and GPU',
    'What are the CPU and GPU temperatures?',
    'Use your telemetry tool and give me a brief CPU, GPU temperature and battery report.',
    'Identify yourself. Then call jarvis_telemetry and jarvis_processes.',
])
def test_live_diagnostics_still_require_readings(prompt):
    assert live_request(prompt)


def test_general_weather_question_is_not_a_forecast():
    assert not online_kinds('Explain how weather forecasts work.')
    assert online_kinds('What is the weather today?') == {'weather'}
    assert online_kinds('Summarize the latest news about Cebu.') == {'news'}


@pytest.mark.parametrize(('prompt','tool_guidance'), [
    ('What is the capital of Japan?', 'Answer this turn without tools.'),
    ('How do I check CPU temperature on Linux?', 'Answer this turn without tools.'),
    ('Check the current GPU temperature', 'Tools for this turn: jarvis_telemetry.'),
    ('Give me a system status report', 'Tools for this turn: jarvis_telemetry.'),
    ('Check current CPU usage and running processes', 'Tools for this turn: jarvis_telemetry, jarvis_processes.'),
    ('What is the weather today?', 'jarvis_online calls'),
])
def test_turn_instructions_match_the_question(tmp_path, prompt, tool_guidance):
    def handler(request):
        if request.method == 'GET':
            return httpx.Response(200, json={'data': []})
        instructions = json.loads(request.content)['messages'][0]['content']
        assert tool_guidance in instructions
        if tool_guidance == 'Answer this turn without tools.':
            assert 'jarvis_telemetry' not in instructions
        if tool_guidance.startswith('Tools for this turn:'):
            assert 'jarvis_memory_propose' not in instructions
        return httpx.Response(200, text='data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n')

    async def run():
        client = HermesClient(Settings(state_dir=tmp_path), httpx.MockTransport(handler))
        try:
            events = [event async for event in client.stream(prompt, 'session', 'request')]
            assert events[-1]['type'] == 'done'
        except HermesError as exc:
            assert 'unverified' in str(exc)
        finally:
            await client.close()

    asyncio.run(run())


def test_live_claim_without_tool_execution_is_not_shown(tmp_path):
    async def run():
        transport=httpx.MockTransport(lambda request:httpx.Response(200,json={'data':[]}) if request.method=='GET' else httpx.Response(200,text='data: {"choices":[{"delta":{"content":"CPU is 15%"}}]}\n\ndata: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'))
        client=HermesClient(Settings(state_dir=tmp_path,hermes_key='test'),transport)
        received=[]
        try:
            with pytest.raises(HermesError,match='unverified'):
                async for item in client.stream('Give me a system status report','session','request'):received.append(item)
            assert not any(item['type']=='delta' for item in received)
        finally:await client.close()
    asyncio.run(run())


def test_system_report_uses_current_tool_result_in_stream_and_history(tmp_path):
    verified='CPU usage is 12.0%; RAM usage is 40.0%. GPU temperature is 49.0°C.'
    rows=[{'role':'user','content':'Give me a system status report'},{'role':'tool','content':json.dumps({'source':'jarvis_desktop/v1','covered':['cpu','ram','gpu','battery','disk'],'verified_summary':verified})},{'role':'assistant','content':'Invented capacity is 8 GB.'}]
    def handler(request):
        if request.method=='GET':return httpx.Response(200,json={'data':rows})
        return httpx.Response(200,text='event: hermes.tool.progress\ndata: {"tool_name":"jarvis_telemetry"}\n\ndata: {"choices":[{"delta":{"content":"Invented capacity is 8 GB."}}]}\n\ndata: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n')
    async def run():
        client=HermesClient(Settings(state_dir=tmp_path,hermes_key='test'),httpx.MockTransport(handler))
        try:
            result=[e async for e in client.stream(rows[0]['content'],'session','request')]
            assert [e['text'] for e in result if e['type']=='delta']==[verified]
            assert (await client.history('session'))[-1]['text']==verified
        finally:await client.close()
    asyncio.run(run())


def test_overlapping_tool_reports_are_not_repeated():
    from app.hermes import tool_summary
    def receipt(covered,text):return {'role':'tool','content':json.dumps({'source':'jarvis_desktop/v1','covered':covered,'verified_summary':text})}
    rows=[{'role':'user','content':'Check CPU and GPU'},receipt(['cpu','gpu','ram'],'CPU and GPU report.'),receipt(['gpu'],'GPU duplicate.')]
    assert tool_summary(rows,{'cpu','gpu'})=='CPU and GPU report.'


def test_unrelated_or_only_running_tool_cannot_authorize_gpu_claim(tmp_path):
    def handler(request):
        if request.method=='GET':return httpx.Response(200,json={'data':[{'role':'user','content':'Check the current GPU temperature'},{'role':'tool','content':json.dumps({'source':'jarvis_desktop/v1','covered':['processes'],'verified_summary':'Process data only.'})}]})
        return httpx.Response(200,text='event: hermes.tool.progress\ndata: {"tool_name":"jarvis_processes","status":"running"}\n\ndata: {"choices":[{"delta":{"content":"GPU temperature is 17 degrees Celsius."}}]}\n\ndata: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n')
    async def run():
        client=HermesClient(Settings(state_dir=tmp_path,hermes_key='test'),httpx.MockTransport(handler))
        try:
            with pytest.raises(HermesError,match='relevant'):
                [e async for e in client.stream('Check the current GPU temperature','session','request')]
        finally:await client.close()
    asyncio.run(run())


def test_incomplete_stream_is_error(tmp_path):
    async def run():
        client=HermesClient(Settings(state_dir=tmp_path,hermes_key='test'),httpx.MockTransport(lambda r:httpx.Response(200,text='data: {"choices": [{"delta": {"content": "partial"}}]}\n\n')))
        try:
            with pytest.raises(HermesError): [r async for r in client.stream('hi','session-test','req-test')]
        finally:await client.close()
    asyncio.run(run())


@pytest.mark.parametrize('question', [
    'Tell me about the Windows operating system.', 'What is time dilation?',
    'What is a stock?', 'How do I run fastfetch in a terminal?',
    '17 times 23', 'and what was his role at Pixar?', 'tell me about RAM',
    'What is the difference between weather and climate?', 'How does a battery work?',
    'Is my idea for a short story interesting?', 'Compare stock and bond markets.',
    'What is the weather like on Mars?', 'Explain how to search for files in my home directory.',
])
def test_ordinary_turns_offer_no_desktop_or_internet_tools(question):
    from app.hermes import turn_tools, chat_online_kinds
    assert not chat_online_kinds(question)
    assert not turn_tools(question)


@pytest.mark.parametrize(('question','names'), [
    ('What time is it?', {'jarvis_online'}),
    ('What is the weather in Cebu?', {'jarvis_online'}),
    ('Open Firefox', {'jarvis_applications','jarvis_launch_application'}),
    ('Run fastfetch', {'jarvis_terminal_commands','jarvis_run_terminal'}),
    ('Remember that I prefer brief replies', {'jarvis_memory_read','jarvis_memory_propose'}),
    ('Set an alarm for 7am', {'jarvis_shortcuts'}),
    ('List my home directory', {'jarvis_home_files'}),
    ('Switch to workspace 4', {'jarvis_propose_action'}),
    ('Show the logs for my service', {'jarvis_journal'}),
    ('Check CPU usage and running processes', {'jarvis_processes','jarvis_telemetry'}),
])
def test_tools_are_scoped_to_the_request(question, names):
    from app.hermes import turn_tools
    assert turn_tools(question) == names


@pytest.mark.parametrize(('prompt', 'answer'), [
    ('17 times 23', '391'), ('What is 7.5 × 2?', '15'), ('calculate -3 minus 5', '-8'),
    ('1 divided by 3', '1/3'), ('1 / 0', 'undefined'), ('How much is 1.2 + 3.45?', '4.65'),
    ('23*19', '437'), ('What is 8 - 3?', '5'),
    ('Explain why 1+2=3', None), ('2000-01-01', None), ('2**32', None),
    ('2*3 and open Kitty', None), ('2+__import__("os")', None),
])
def test_exact_arithmetic_is_limited_to_a_single_expression(prompt, answer):
    from app.conversation_style import arithmetic_reply
    reply = arithmetic_reply(prompt)
    if answer is None:
        assert reply is None
    else:
        assert answer in reply


def test_arithmetic_uses_the_same_checked_result_in_chat_and_history(tmp_path):
    def handler(request):
        if request.method == 'GET':
            return httpx.Response(200, json={'data':[
                {'role':'user','content':'17 times 23'}, {'role':'assistant','content':'511.'}]})
        assert '391' in json.loads(request.content)['messages'][0]['content']
        return httpx.Response(200, text='data: {"choices":[{"delta":{"content":"511."},"finish_reason":"stop"}]}\n\n')

    async def run():
        agent = HermesClient(Settings(state_dir=tmp_path), httpx.MockTransport(handler))
        try:
            events = [event async for event in agent.stream('17 times 23', 'session', 'request')]
            answer = next(event['text'] for event in events if event['type']=='delta')
            assert '391' in answer and answer == (await agent.history('session'))[-1]['text']
        finally:
            await agent.close()
    asyncio.run(run())


def test_short_identification_respects_names_and_detail_requests():
    from app.conversation_style import concise_identification
    reply = 'Dr. Jane Doe founded Example Inc. She later became a pilot.'
    assert concise_identification('Who is Jane Doe?', reply) == 'Dr. Jane Doe founded Example Inc.'
    assert concise_identification('Who is Jane Doe? Give details.', reply) == reply
    assert concise_identification('Who is Jane Doe and what did she do?', reply) == reply
    assert concise_identification('Describe Jane Doe.', reply) == reply


def test_tool_markup_never_reaches_general_answer_or_history(tmp_path):
    question = 'How do I use the terminal?'
    bad = '<tool_call>\n<function=jarvis_search>\n<parameter=query>\nexample'
    def handler(request):
        if request.method == 'GET':
            return httpx.Response(200, json={'data':[{'role':'user','content':question},
                                                      {'role':'assistant','content':bad}]})
        chunks = ['<tool', '_call>', '\n', bad]
        data = ''.join('data: '+json.dumps({'choices':[{'delta':{'content':chunk}}]})+'\n\n' for chunk in chunks)
        return httpx.Response(200, text=data+'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n')

    async def run():
        agent = HermesClient(Settings(state_dir=tmp_path), httpx.MockTransport(handler))
        events = []
        try:
            with pytest.raises(HermesError, match='tool syntax'):
                async for event in agent.stream(question, 'session', 'request'):
                    events.append(event)
            assert not any(event['type']=='delta' for event in events)
            assert '<tool_call>' not in (await agent.history('session'))[-1]['text']
        finally:
            await agent.close()
    asyncio.run(run())
