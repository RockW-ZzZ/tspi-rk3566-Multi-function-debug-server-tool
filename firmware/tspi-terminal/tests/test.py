#!/usr/bin/python3
import sys,os,pty,tempfile,unittest,struct,time,threading,importlib.util,pathlib,types
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'linux'))
import disk,hub,serial,control,usbnet,backup,upgrade,errno,hashlib,json,isp
from unittest.mock import Mock
import netcheck,wireless,tailnet,share,otg,browser,modbus
class Checks(unittest.TestCase):
 def test_browser(self):
    with tempfile.TemporaryDirectory() as tmp:
        root=pathlib.Path(tmp)
        h=browser.History(root/'history.json')
        for i in range(105):h.visit(f'example.com/{i}',str(i))
        h.visit('example.com/88','recent')
        self.assertEqual(len(h.items),100)
        self.assertEqual(h.items[0][0],'https://example.com/88')
        self.assertEqual(browser.History(h.path).items,h.items)
        h.clear()
        self.assertEqual(browser.History(h.path).items,[])
        payload=root/'tmp'
        payload.write_bytes(b'example')
        (root/'test.bin').write_bytes(b'existing')
        self.assertEqual(browser.publish(payload,root,'test.bin'),'test (1).bin')
        self.assertEqual((root/'test.bin').read_bytes(),b'existing')
        self.assertNotIn('/',browser.filename('../../tmp/f'))
        self.assertEqual(browser.address('zcj.world'),'https://zcj.world')
        for bad in ('file:///etc/hosts','http://user:pass@invalid','https://','javascript:alert(1)','data:text/plain,test','http://bad\\path'):
            with self.assertRaises(ValueError):browser.address(bad)
 def test_rtu_frames(self):
    tx=modbus.request(1,3,0,10,'uint16',0,'')
    self.assertEqual(tx.hex(),'01030000000ac5cd')
    bank=modbus.Registers()
    self.assertEqual(modbus.parse(tx,'uint16',0),(1,3,0,['N = 10']))
    self.assertEqual(modbus.reply(tx,bank.serve(tx,1),'uint16',0),['0']*10)
    with self.assertRaisesRegex(ValueError,'crc'):modbus.parse(tx[:-1]+b'X','uint16',0)
    with self.assertRaisesRegex(ValueError,'exception 02'):
        modbus.reply(tx,modbus.packet(bytes.fromhex('018302')),'uint16',0)
    for raw,exception in [('0105deadbeef','018501'),('0103ffff0002','018302'),('011000000003020123','019003')]:
        self.assertEqual(modbus.checked(bank.serve(modbus.packet(bytes.fromhex(raw)),1)).hex(),exception)
    self.assertIsNone(bank.serve(tx,2))
    broad=modbus.request(0,6,65535,1,'int16',0,'-1')
    self.assertIsNone(bank.serve(broad,1))
    self.assertEqual(bank.holding[-2:],b'\xff\xff')
    for args in [(0,3,0,1),(1,4,0,126),(248,6,0,1),(1,16,0,124),(1,6,0,2),(1,3,65535,2)]:
        with self.assertRaises(ValueError):modbus.request(*args,'uint16',0,'0')
    with self.assertRaisesRegex(ValueError,'echo'):
        modbus.reply(broad,modbus.packet(bytes.fromhex('0006ffff0000')),'int16',0)
    for n in ('-1','65536','abc','1.5'):
        with self.assertRaises(ValueError):modbus.encode(n,'uint16',0)
 def test_rtu_types(self):
    for order,hexval in enumerate(['12345678','34127856','56781234','78563412']):
        self.assertEqual(modbus.encode('0x12345678','uint32',order).hex(),hexval)
    for order,hexval in enumerate(['0102030405060708','0201040306050807','0708050603040102','0807060504030201']):
        self.assertEqual(modbus.encode('0x0102030405060708','long',order).hex(),hexval)
    for kind,value in [('uint16','65535'),('int16','-32768'),('int32','-2147483648'),('uint32','4294967295'),('float','1.25'),('long','-9223372036854775808'),('double','-12345.25')]:
        for order in range(4):
            n=modbus.width(kind)*2
            bank=modbus.Registers()
            data=value+','+value
            w=modbus.request(7,16,300,n,kind,order,data)
            self.assertEqual(modbus.parse(w,kind,order)[3],[value,value])
            self.assertEqual(modbus.reply(w,bank.serve(w,7),kind,order),[value,value])
            r=modbus.request(7,3,300,n,kind,order,'')
            self.assertEqual(modbus.reply(r,bank.serve(r,7),kind,order),[value,value])
    with self.assertRaisesRegex(ValueError,'alignment'):modbus.request(1,3,0,1,'double',0,'')
    with self.assertRaisesRegex(ValueError,'mismatch'):modbus.request(1,16,0,2,'uint16',0,'8')
 def test_panel_opencode(self):
    import agent,io
    with patch.object(agent.sys.stdin,'isatty',return_value=True),patch.object(agent.sys.stdout,'isatty',return_value=True):
        for group,expected in [('tspi-work.service',True),('sshd.service',False),('tspi-work.service-other',False)]:
            with patch.object(pathlib.Path,'read_text',return_value='0::/system.slice/'+group+'\n'):
                self.assertEqual(agent.panel_terminal(),expected)
    def answer(self,job,data,terminal=False):
        calls.append((job['session'],terminal))
        self.last=dict(id='ses_example',state='done',answer='demo\x1b[2J\nreply')
    calls=[]
    with patch('sys.argv',['opencode']),patch.object(agent,'panel_terminal',return_value=True),\
         patch('sys.stdout',new_callable=io.StringIO) as buf,patch.object(agent.signal,'signal'),\
         patch.object(agent,'load',return_value={'mode':'custom','profiles':{'custom':{'model':'tiny'}}}),\
         patch('builtins.input',side_effect=['/status','one','two','/new','three','/exit']),\
         patch.object(agent.Runner,'start',answer):
        agent.main()
        self.assertIn('OpenCode',buf.getvalue())
        self.assertIn('reply',buf.getvalue())
        self.assertNotIn('\x1b',buf.getvalue())
        self.assertEqual(calls,[('',True),('ses_example',True),('',True)])
    with patch('sys.argv',['opencode','--tui']),patch.object(agent,'load',return_value={'mode':'opencode','profiles':{}}),\
         patch.object(agent.os,'execve') as native:
        agent.main()
        self.assertEqual(native.call_args.args[1],['opencode','--standalone'])
 def test_panel_paging(self):
    import agent,io
    with patch('sys.stdout',new_callable=io.StringIO) as out,patch('shutil.get_terminal_size',return_value=(20,5)),\
         patch('builtins.input',return_value='q') as more:
        agent.show_answer('中'*40+'\nend')
        self.assertEqual(out.getvalue().splitlines(),['中'*9]*3)
        more.assert_called_once()
 def test_agent(self):
    import agent
    with tempfile.TemporaryDirectory() as tmp:
        home=pathlib.Path(tmp)
        auth=home/'.local/share/opencode/auth.json'
        auth.parent.mkdir(parents=True)
        auth.write_text('{"openai":{"type":"oauth"},"opencode":{"type":"api"}}')
        before=auth.read_bytes()
        with patch.multiple(agent,HOME=home,STATE=home/'profile',PROFILE=home/'profile/saved.json'):
            app=agent.Runner()
            req=dict(op='save',mode='custom',url='https://provider.invalid',model='sample',key='example-value',
                     context=32000,max=4096,input=['text','image'],output=['text'],effort='high')
            state=app.handle(req)
            self.assertEqual(state['auth']['openai'],'oauth')
            self.assertNotIn(req['key'],json.dumps(state))
            self.assertNotIn(req['key'],agent.PROFILE.read_text())
            profile=agent.load()['profiles']['custom']
            self.assertEqual((agent.STATE/profile['ref']).stat().st_mode&0o777,0o600)
            self.assertEqual(profile['key'],req['key'])
            cfg=json.loads(agent.environment(agent.load(),True)['OPENCODE_CONFIG_CONTENT'])
            self.assertEqual(cfg['provider']['tspi']['models']['sample']['options']['reasoningEffort'],'high')
            self.assertEqual(cfg['permission']['*'],'deny')
            with self.assertRaises(agent.Invalid):app.handle(dict(req,key='',url='https://other.invalid'))
            for mode in agent.OFFICIAL:
                self.assertEqual(app.handle(dict(op='switch',mode=mode))['mode'],mode)
            self.assertEqual(auth.read_bytes(),before)
            app.handle(dict(op='forget'))
            self.assertFalse((agent.STATE/profile['ref']).exists())
 def test_endpoint_inventory(self):
    import agent
    with tempfile.TemporaryDirectory() as tmp:
        root=pathlib.Path(tmp)
        with patch.multiple(agent,HOME=root,STATE=root/'s',PROFILE=root/'s/profiles.json'),\
             patch.object(agent.cloud_asr,'load',return_value={'model':'speech','url':'https://voice.invalid','key':'voice-test'}),\
             patch.object(agent.balances,'load',return_value={'fan':{'key':'balance-test'}}):
            api=agent.Runner()
            a=dict(op='save',uid='new',mode='custom',url='https://one.invalid',model='one',key='first-test',
                   name='test one',context=65536,max=4096,input=['text'],output=['text'])
            api.handle(a)
            first=agent.load()['profiles']['custom']
            b=dict(a,url='https://two.invalid',model='two',key='second-test')
            status=api.handle(b)
            for raw in ('first-test','second-test','voice-test','balance-test'):
                self.assertNotIn(raw,json.dumps(status))
                self.assertNotIn(raw,agent.PROFILE.read_text())
                self.assertIn(raw,json.dumps(agent.inventory(agent.load())))
            selected=api.handle(dict(op='activate',uid=first['uid']))
            self.assertEqual(selected['profiles']['custom']['model'],'one')
            with self.assertRaises(agent.Invalid):api.handle(dict(b,uid=first['uid'],key=''))
            with self.assertRaises(agent.Invalid):api.handle(dict(a,key=''))
            api.handle(dict(a,uid=first['uid'],model='one-edited',key=''))
            self.assertEqual(agent.load()['profiles']['custom']['ref'],first['ref'])
            self.assertEqual(len(agent.inventory(agent.load())['records']),2)
            api.handle(dict(op='forget',uid=first['uid']))
            with self.assertRaises(agent.Invalid):api.handle(dict(op='activate',uid=first['uid']))
            self.assertEqual(agent.inventory(agent.load())['records'][0]['key'],'second-test')
            self.assertFalse((agent.STATE/first['ref']).exists())
 def test_legacy_shared_ref(self):
    import agent
    with tempfile.TemporaryDirectory() as tmp:
        root=pathlib.Path(tmp)
        with patch.multiple(agent,HOME=root,STATE=root/'s',PROFILE=root/'s/profiles.json'):
            state=agent.STATE
            state.mkdir()
            ref='1'*24
            (state/ref).write_text('shared-test')
            agent.persist({'mode':'custom','profiles':{'custom':dict(model='old',url='https://one.invalid/v1',ref=ref)}})
            (root/'.codex').mkdir()
            (root/'.codex/config.toml').write_text('model_provider="tspi"\nmodel="old"\n[model_providers.tspi]\nbase_url="https://one.invalid/v1"\n[model_providers.tspi.auth]\nargs = ["'+str(state/ref)+'"]\n')
            self.assertEqual(agent.inventory(agent.load())['records'][0]['uid'],'original')
            agent.forget_custom(agent.load(),'original')
            self.assertEqual(agent.inventory(agent.load())['codex']['key'],'shared-test')
            self.assertTrue((state/ref).exists())
 def test_private_login_detail(self):
    import agent
    with tempfile.TemporaryDirectory() as tmp,patch.object(agent,'HOME',pathlib.Path(tmp)):
        base=agent.HOME/'.local/share/opencode'
        base.mkdir(parents=True)
        (base/'auth.json').write_text(json.dumps({'openai':{'type':'oauth','access':'access-test','refresh':'hidden'}}))
        self.assertEqual(agent.login_detail('openai'),{'login':'access-test'})
        with self.assertRaises(agent.Invalid):agent.login_detail('../other')
        self.assertEqual(agent.login_detail('codex'),{'login':''})
        (agent.HOME/'.codex').mkdir()
        (agent.HOME/'.codex/auth.json').write_text(json.dumps({'tokens':{'access_token':'sample-token','refresh_token':'hidden'}}))
        self.assertEqual(agent.login_detail('codex'),{'login':'sample-token'})
        self.assertNotIn('access-test',json.dumps(agent.public({'mode':'openai','profiles':{}})))
 def test_agent_v2_launch(self):
    import agent
    data={'mode':'openai','profiles':{'openai':{'model':'example','effort':'high'}}}
    with patch.object(agent,'load',return_value=data),patch.object(agent,'panel_terminal',return_value=False),\
         patch.object(agent.os,'execve') as native:
        for argv,expected in [([],['--standalone']),(['--tui'],['--standalone']),
                 (['auth','login','-p','openai'],['auth','login','openai','--standalone']),
                 (['--version'],['--version']),(['run','--standalone'],['run','--standalone'])]:
            with patch('sys.argv',['opencode',*argv]):
                agent.main()
                self.assertEqual(native.call_args.args[1],['opencode',*expected])
    cfg=json.loads(agent.environment(data,True)['OPENCODE_CONFIG_CONTENT'])
    self.assertEqual(cfg['model'],'openai/example#high')
 def test_agent_v2_history(self):
    import agent,sqlite3
    with sqlite3.connect(':memory:') as c:
        fields='id text primary key,time_updated,tokens_input,tokens_output,tokens_reasoning,tokens_cache_read,time_archived,parent_id'
        c.execute(f'create table session_v2 ({fields},time_busy,time_idle,idle_outcome)')
        c.execute('create table session_message(session_id,type,seq,data)')
        c.execute("insert into session_v2 values ('ses_ready',23,11,4,2,1,null,null,21,22,'succeeded')")
        c.execute("insert into session_v2 values ('ses_stop',24,0,0,0,0,null,null,21,22,'cancelled')")
        c.execute("insert into session_v2 values ('ses_archive',23,11,4,2,1,24,null,21,22,'succeeded')")
        c.execute("insert into session_v2 values ('ses_import',23,11,4,2,1,null,null,null,null,null)")
        c.execute("insert into session_message values ('ses_import','assistant',1,?)",(json.dumps({'time':{'completed':3}}),))
        c.execute("insert into session_v2 values ('ses_busy',?,0,0,0,0,null,null,30,22,null)",(int(time.time()*1000),))
        def rows():return {r['id']:r for r in agent.session_rows(c,'custom')}
        self.assertEqual({k:v['state'] for k,v in rows().items()},{'ses_ready':'done','ses_stop':'stopped','ses_busy':'running','ses_import':'done'})
        c.execute(f'create table session ({fields})')
        c.execute('create table message(session_id,data,time_created)')
        for sid in ('ses_ready','ses_old','ses_archive'):
            c.execute("insert into session values (?,19,5,5,5,5,null,null)",(sid,))
        items=list(agent.session_rows(c,'custom'))
        self.assertEqual(len(items),5)
        self.assertEqual(rows()['ses_ready']['input'],11)
        self.assertIn('ses_old',rows())
        self.assertNotIn('ses_archive',rows())
 def test_agent_v2_credentials(self):
    import agent,sqlite3
    with tempfile.TemporaryDirectory() as t,patch.object(agent,'HOME',pathlib.Path(t)):
        base=agent.HOME/'.local/share/opencode'
        base.mkdir(parents=True)
        with sqlite3.connect(base/'opencode.db') as c:
            c.execute("create table credential (integration_id,active,value,time_updated)")
            c.execute("insert into credential values ('openai',null,?,1)",(json.dumps({'type':'oauth','access':'private-test'}),))
        status=agent.official()
        self.assertEqual(agent.login_detail('openai'),{'login':'private-test'})
        self.assertEqual(status['openai'],'oauth')
        self.assertNotIn('private-test',str(status))
 def test_codex_summary(self):
    import sqlite3,ledger
    with tempfile.TemporaryDirectory() as tmp:
        home=pathlib.Path(tmp).resolve()
        base=home/'.codex'
        folder=base/'sessions'/'2027'
        folder.mkdir(parents=True)
        sid='12345678-1234-1234-1234-123456789abc'
        file=folder/('rollout-2027-'+sid+'.jsonl')
        c=sqlite3.connect(base/'state_5.sqlite')
        c.execute('create table threads(id,rollout_path,updated_at,updated_at_ms,archived)')
        c.execute('insert into threads values (?,?,1,2,0)',(sid,str(file)))
        c.commit()
        def append(kind,**values):
            with file.open('a') as f:
                f.write(json.dumps(dict(type='event_msg',payload=dict(type=kind,**values)))+'\n')
        append('task_started')
        row=ledger.sessions(home)[0]
        self.assertEqual(row['state'],'running')
        self.assertIsNone(row['input'])
        for value in (7,18):
            append('token_count',info={'total_token_usage':{'input_tokens':value,'output_tokens':3,
                   'cached_input_tokens':4,'reasoning_output_tokens':2}})
        append('task_complete',last_agent_message='sensitive-content')
        row=ledger.sessions(home)[0]
        self.assertEqual([row[k] for k in ('state','input','output','reasoning','cache')],['done',18,3,2,4])
        self.assertNotIn('sensitive-content',str(row))
        append('turn_aborted')
        self.assertEqual(ledger.sessions(home)[0]['state'],'stopped')
        append('error')
        self.assertEqual(ledger.sessions(home)[0]['state'],'failed')
        c.execute('update threads set archived=1')
        c.commit()
        self.assertEqual(ledger.sessions(home),[])
        c.close()
 def test_codex_tail_limits(self):
    import ledger
    with tempfile.TemporaryDirectory() as tmp:
        log=pathlib.Path(tmp)/'log'
        log.write_text('{"type":"event_msg","payload":{"type":"task_complete"}}\n'+'x'*300000+'\n{broken')
        st=log.stat()
        self.assertEqual(ledger.tail(log,st.st_ino,st.st_size,st.st_mtime_ns),('done',None))
 def test_panel_send(self):
    import agent
    def reply(raw):
        obj=json.loads(raw)
        self.assertEqual(obj,{'engine':'codex','op':'screen','action':'send','prompt':'中 en','session':''})
        return {'task':{'state':'running','id':'','answer':'','question':obj['prompt']},'sessions':[]}
    with patch.object(agent,'call',side_effect=reply):
        self.assertEqual(agent.panel('codex','send','-','中 en'.encode().hex()).splitlines(),['ok','running','-','-','中 en'])
 def test_screen_catalog(self):
    import agent
    data={'mode':'custom','profiles':{'custom':{'model':'default','url':'https://example.com/v1'}}}
    catalog=agent.ModelCatalog()
    rows=[dict(id=f'a-{i}') for i in range(12)]+[dict(id='audio',input=['audio']),dict(id='invalid id')]
    with patch.object(agent,'screen_models',return_value=rows) as fetch:
        self.assertEqual(catalog.page('opencode',data,{},dict(action='meta'))['state'],'idle')
        fetch.assert_not_called()
        self.assertEqual(catalog.page('opencode',data,{},dict(action='list'))['state'],'loading')
        for _ in range(100):
            page=catalog.page('opencode',data,{},dict(action='list',offset=6))
            if page['state']!='loading':break
            time.sleep(.01)
        self.assertEqual((page['total'],page['names'][0]),(13,'a-5'))
        found=catalog.page('opencode',data,{},dict(action='list',filter='A-1'))
        self.assertEqual(found['names'],['a-1','a-10','a-11'])
        fetch.assert_called_once()
    data['profiles']['custom']['url']='https://example.org'
    self.assertEqual(catalog.page('opencode',data,{},dict(action='meta'))['names'],['default'])
 def test_screen_custom_provider(self):
    import agent
    data=dict(mode='custom',profiles={'custom':dict(model='base',context=10000,max=8000,url='https://example.com/v1',key='dummy')})
    selected=agent.for_model(data,'a/b',dict(context=4096))['profiles']['custom']
    self.assertEqual((selected['model'],selected['max']),('a/b',4095))
    self.assertEqual(data['profiles']['custom']['model'],'base')
    with tempfile.TemporaryDirectory() as tmp,patch.object(agent,'HOME',pathlib.Path(tmp)),patch.object(agent,'models') as fetch:
        root=pathlib.Path(tmp)/'.codex'
        root.mkdir()
        path=root/'config.toml'
        conf='model_provider = "tspi"\nmodel = "from-config"\n[model_providers.tspi]\nbase_url = "https://example.org/v1/"'
        path.write_text(conf)
        source,name=agent.screen_source('codex',data)
        self.assertEqual(name,'from-config')
        with self.assertRaises(agent.Invalid):agent.screen_models(source,data)
        fetch.assert_not_called()
        path.write_text(conf.replace('example.org','example.com'))
        agent.screen_models(agent.screen_source('codex',data)[0],data)
        fetch.assert_called_once_with('https://example.com/v1','dummy')
 def test_screen_ref(self):
    import agent
    with tempfile.TemporaryDirectory() as tmp,patch.object(agent,'STATE',pathlib.Path(tmp)),patch.object(agent.ledger,'sessions') as sessions:
        sessions.return_value=[dict(id='one')]
        agent.screen_ref('codex',dict(id='one',mode='codex',model='new',state='done',question='private',answer='private'))
        saved=json.loads((pathlib.Path(tmp)/'panel-codex.json').read_text())
        self.assertEqual(set(saved),{'mode','state','id','model'})
        self.assertEqual(agent.Runner('codex').last['model'],'new')
        self.assertEqual(agent.Runner('opencode').last['state'],'idle')
        sessions.return_value=[]
        self.assertEqual(agent.Runner('codex').last['state'],'idle')
 def test_screen_switch(self):
    import agent
    with patch.object(agent,'call',return_value=dict(task=dict(state='running',id='session',answer=''),sessions=[])) as call:
        agent.panel('opencode','send','session','41','new/model-1')
        self.assertEqual(json.loads(call.call_args[0][0]),dict(op='screen',engine='opencode',action='send',session='session',prompt='A',model='new/model-1'))
        for model in ('--help','a b','../model','model\n','a'*160):
            with self.assertRaises(agent.Invalid):agent.panel('opencode','send','session','41',model)
        call.assert_called_once()
 def test_microphone_selection(self):
    import voice
    with tempfile.TemporaryDirectory() as tmp:
        folder=pathlib.Path(tmp)
        with self.assertRaises(OSError):voice.device(folder,folder)
        (folder/'pcmC0D0c').touch()
        self.assertEqual(voice.device(folder,folder),'plughw:0,0')
        (folder/'pcmC2D1c').touch()
        (folder/'card2').mkdir()
        (folder/'card2/usbid').touch()
        self.assertEqual(voice.device(folder,folder),'plughw:2,1')
    self.assertEqual(voice.decode(b'\0'*32000,'zh'),'')
    with self.assertRaises(ValueError):voice.decode(b'','other')
 def test_serial_unicode(self):
    h=hub.Hub()
    for encoding in ('utf8','gb2312'):
        for b in '关于几个问题，PUA 和 Sunday。\r\n'.encode(encoding):
            h.serial_input(bytes([b]))
        self.assertEqual(h.lines[-1],'关于几个问题，PUA 和 Sunday。')
    h.serial_input('𠮷\n'.encode())
    self.assertEqual(h.lines[-1],'𠮷')
 def test_voice_state(self):
    import voice
    v=voice.Voice()
    def blocks(q):
        q.extend(b'fixture')
        v.finish.wait(1)
        v.record_state='ok'
    with patch.object(v,'record',side_effect=blocks),patch.object(voice,'decode',return_value='local transcript'):
        self.assertEqual(v.request('zh'),'recording\n')
        self.assertEqual(v.request('en'),'busy')
        task=v.worker
        v.request('stop')
        task.join(2)
        self.assertEqual(v.request('poll'),'ready\nlocal transcript')
        v.request('en')
        task=v.worker
        v.request('cancel')
        task.join(2)
        self.assertEqual(v.request('poll'),'idle\n')
    self.assertEqual(v.request('upload'),'failed')
 def test_asr_endpoint(self):
    import cloud_asr as a,io,wave,base64
    with tempfile.TemporaryDirectory() as d,patch.object(a,'FILE',pathlib.Path(d)/'a'):
        cfg=dict(op='asr_save',url='https://unit.invalid',key='fixture-secret',auth='api-key',model='asr')
        a.configure(cfg)
        self.assertEqual(a.FILE.stat().st_mode&0o777,0o600)
        self.assertNotIn('fixture-secret',str(a.public()))
        self.assertEqual(a.public()['url'],'https://unit.invalid/v1/chat/completions')
        for url in ('http://unit.invalid','https://test:123@unit.invalid','https://unit.invalid/?q=a'):
            with self.assertRaises(ValueError):a.configure(dict(cfg,url=url))
        with self.assertRaises(ValueError):a.configure(dict(cfg,key='',url='https://changed.invalid'))
        self.assertEqual(a.respond(io.BytesIO(b'send old 8100\n')),'')
        result=io.BytesIO(json.dumps({'choices':[{'message':{'content':'PUA 是什么意思？'}}]}).encode())
        opener=Mock()
        opener.open.return_value=result
        pcm=b'\1\2'*4100
        with patch.object(a.urllib.request,'build_opener',return_value=opener):
            self.assertEqual(a.respond(io.BytesIO(('send '+a.load()['id']+' 8200\n').encode()+pcm)),'PUA 是什么意思？')
        req=opener.open.call_args.args[0]
        self.assertEqual(req.get_header('Api-key'),'fixture-secret')
        b64=json.loads(req.data)['messages'][0]['content'][0]['input_audio']['data']
        self.assertTrue(b64.startswith('data:audio/wav;base64,'))
        with wave.open(io.BytesIO(base64.b64decode(b64.split(',')[1]))) as w:
            self.assertEqual(w.getframerate(),16000)
            self.assertEqual(w.readframes(4100),pcm)
        a.configure(dict(op='asr_remove'))
        self.assertFalse(a.load())
 def test_speech_fallback(self):
    import voice
    v=voice.Voice()
    pcm=b'\1\2'*4800
    def record(buf):
        buf.extend(pcm)
        v.record_state='ok'
    with patch.object(v,'record',side_effect=record),patch.object(voice,'decode',return_value='Sunday') as local,patch.object(voice,'proxy',return_value='PUA') as cloud:
        v.capture('zh','0123456789abcdef')
        self.assertEqual(v.request('poll'),'cloud\nPUA')
        local.assert_not_called()
        cloud.return_value=''
        v.capture('zh','0123456789abcdef')
        self.assertEqual(v.request('poll'),'recovered\nSunday')
        local.assert_called_once_with(pcm,'zh')
        cloud.reset_mock()
        v.capture('zh','')
        self.assertEqual(v.request('poll'),'ready\nSunday')
        cloud.assert_not_called()
 def test_balances(self):
    import balances as b
    self.assertEqual(b.parse('fan',{'code':0,'data':{'balance':'17.31','display_currency':'CNY'}},{}),'17.31 CNY')
    self.assertEqual(b.parse('deepseek',{'balance_infos':[{'total_balance':'5.00','currency':'USD'}]},{}),'5.00 USD')
    self.assertEqual(b.parse('mimo',{'balance_infos':[{'total_available':'17.30','frozen_balance':'0.12','currency':'CNY'}]},{}),'17.18 CNY')
    self.assertEqual(b.parse('custom',{'data':[{'amount':0}]},{'path':'data.0.amount','unit':'CNY'}),'0 CNY')
    with self.assertRaises(ValueError):b.parse('fan',{'code':403},{})
    with tempfile.TemporaryDirectory() as d,patch.object(b,'FILE',pathlib.Path(d)/'b'):
        job=dict(provider='custom',op='balance_save',url='https://balance.invalid/wallet',key='fixture-secret')
        b.action(job)
        with self.assertRaises(ValueError):b.action(dict(job,url='https://changed.invalid/foo',key=''))
        self.assertNotIn('fixture-secret',str(b.public()))
        self.assertFalse(b.public()['deepseek']['saved'])
        b.action(dict(job,provider='fan'))
        self.assertEqual(b.public()['fan']['url'],b.URL['fan'])
        import io
        reply=io.BytesIO(b'{"code":0,"data":{"balance":"17.31","display_currency":"CNY"}}')
        with patch.object(b.urllib.request,'build_opener') as build:
            build.return_value.open.return_value=reply
            b.fetch('fan',b.load()['fan'])
            req=build.return_value.open.call_args.args[0]
            self.assertEqual(req.get_method(),'GET')
            self.assertEqual(req.get_header('Accept'),'application/json')
            self.assertEqual(req.get_header('User-agent'),'tspi-balance/1.2')
            self.assertEqual(req.get_header('Authorization'),'Bearer fixture-secret')
            self.assertEqual(b.public()['fan']['amount'],'17.31 CNY')
            b.cache.pop('fan')
        b.action(dict(job,op='balance_remove'))
        self.assertFalse(b.public()['custom']['saved'])
 def test_agent_limits(self):
    import agent
    for url in ('file:///var','https://x:y@example.invalid','https://example.invalid#x','http://example.invalid'):
        with self.assertRaises(agent.Invalid):agent.endpoint(url)
    self.assertEqual(agent.endpoint('http://127.0.0.1:8000'),'http://127.0.0.1:8000/v1')
    for kwargs in (dict(context=100),dict(input=[]),dict(effort='bad'),dict(model='')):
        req=dict(mode='custom',url='https://provider.invalid',model='sample',noKey=True,context=8192,max=100,
                 input=['text'],output=['text'])
        with self.assertRaises(agent.Invalid):agent.validate({**req,**kwargs},{})
 def test_rtu_cockpit(self):
    engine=modbus.Service()
    common=dict(baud=9600,mode='N1',unit=1,reg=7,count=4,kind='long',order=3,fc=3,dev='ttyUSB0')
    def send(op,**kw):
        return engine.web({**common,'op':op,**kw})
    self.assertEqual(send('seed',data='-9223372036854775808')['values'],['-9223372036854775808'])
    self.assertEqual(send('peek',fc=4)['values'],['0'])
    self.assertEqual(send('peek')['values'],['-9223372036854775808'])
    self.assertEqual(send('parse',data='01 03 00 00 00 0a c5 cd')['values'],['N = 10'])
    self.assertEqual(send('parse',data='01030000000a0000')['state'],'crc')
    self.assertEqual(send('status')['values'],['-9223372036854775808'])
    self.assertEqual(send('write',fc=16,unit=0,confirm='write',data='1')['state'],'confirm')
    self.assertEqual(send('write',fc=16,data='1')['state'],'confirm')
    self.assertEqual(send('peek',reg=65535)['state'],'address')
    self.assertEqual(send('read',dev='../ttyS0')['state'],'port')
    self.assertEqual(send('seed',data='5\\nstop')['state'],'value')
    self.assertEqual(send('parse',order=5)['state'],'order')
    self.assertEqual(engine.web([])['state'],'invalid')
    self.assertEqual(send('read',kind='uint16',order=0,count=1.5)['state'],'invalid')
    self.assertEqual(send('read',unit=0)['state'],'unit')
    self.assertEqual(send('shell')['state'],'invalid')
    engine.running=True
    self.assertEqual(send('read')['state'],'occupied')
    self.assertEqual(send('parse',data='01030000000ac5cd')['state'],'ok')
    self.assertEqual(send('stop')['state'],'stopping')
 def test_rtu_pty(self):
    import select
    main,slave=pty.openpty()
    name=os.ttyname(slave)
    sim,master=modbus.Service(),modbus.Service()
    def fake(*args):return serial.Serial(name,9600,timeout=.1,exclusive=True)
    def wait_result(node):
        for i in range(160):
            if not node.busy:return node.handle('status').splitlines()
            time.sleep(.015)
        self.fail('RTU action still running')
    try:
        with patch.object(modbus,'connect',side_effect=fake):
            sim.handle('seed - 9600 N1 1 4 8 2 float 1 1.25')
            sim.handle('slave ttyUSB0 9600 N1 1 3 0 1 uint16 0 -')
            self.assertTrue(sim.running)
            self.assertRaises(OSError,fake)
            for fc,start,count,kind,order,value,expected in [
                 (4,8,2,'float',1,'',['1.25']),(6,8,1,'int16',0,'-9',['-9']),
                 (3,8,1,'int16',0,'',['-9']),(16,20,4,'double',3,'12.5',['12.5']),
                 (3,20,4,'double',3,'',['12.5']),(3,0,125,'uint16',0,'',None)]:
                frame=modbus.request(1,fc,start,count,kind,order,value)
                os.write(main,frame)
                self.assertTrue(select.select([main],[],[],1)[0])
                rx=os.read(main,512)
                results=modbus.reply(frame,rx,kind,order)
                if expected:self.assertEqual(results,expected)
                else:self.assertEqual(len(results),125)
            os.write(main,bytes.fromhex('01030000000a0000'))
            self.assertFalse(select.select([main],[],[],.15)[0])
            self.assertEqual(sim.bad,1)
            sim.handle('stop')
            for _ in range(50):
                if not sim.running:break
                time.sleep(.01)
            self.assertFalse(sim.running)
            master.handle('read ttyUSB0 9600 N1 7 3 0 1 int16 0 -')
            self.assertTrue(select.select([main],[],[],1)[0])
            self.assertEqual(os.read(main,512),modbus.request(7,3,0,1,'int16',0,''))
            os.write(main,modbus.packet(bytes.fromhex('070302fffe')))
            self.assertEqual(wait_result(master)[8:],['-2'])
            remote=modbus.Registers()
            for fc,count,kind,val in [(6,1,'uint16','60000'),(16,2,'float','1.25')]:
                job=dict(op='write',confirm='write',fc=fc,count=count,kind=kind,data=val,unit=7,
                         reg=10,order=1,dev='ttyUSB0',baud=9600,mode='N1')
                self.assertTrue(master.web(job)['busy'])
                self.assertTrue(select.select([main],[],[],1)[0])
                tx=os.read(main,512)
                self.assertEqual(tx,modbus.request(7,fc,10,count,kind,1,val))
                os.write(main,remote.serve(tx,7))
                self.assertEqual(wait_result(master)[8:],[val])
                self.assertEqual(master.web({'op':'status'})['values'],[val])
            for op,fc,count,kind,order,val,expected in [
                ('write',6,1,'int16',0,'-11','-11'),('read',3,1,'int16',0,'-','-11'),
                ('write',16,4,'double',2,'12.5','12.5'),('read',3,4,'double',2,'-','12.5'),
                ('read',4,2,'float',3,'-','0')]:
                master.handle(f'{op} ttyUSB0 9600 N1 7 {fc} 10 {count} {kind} {order} {val}')
                self.assertTrue(select.select([main],[],[],1)[0])
                tx=os.read(main,512)
                self.assertEqual(tx,modbus.request(7,fc,10,count,kind,order,val))
                os.write(main,remote.serve(tx,7))
                self.assertEqual(wait_result(master)[8:],[expected])
            master.handle('read ttyUSB0 9600 N1 7 3 0 1 int16 0 -')
            self.assertEqual(wait_result(master)[0],'timeout')
    finally:
        sim.stop.set()
        os.close(main);os.close(slave)
 def test_samba_pin_migration(self):
    with tempfile.TemporaryDirectory() as tmp:
        path=pathlib.Path(tmp)/'state'/'initial-password'
        path.parent.mkdir()
        path.write_text('previous-password\n')
        with patch.object(share,'Path',return_value=path),patch.object(share.os,'chown'),patch.object(share.os,'umask'), \
             patch.object(share.grp,'getgrnam',return_value=Mock(gr_gid=1)),patch.object(share.subprocess,'run') as run, \
             patch.object(share.secrets,'randbelow',side_effect=[1,0,99999999,12345]) as rng:
            run.side_effect=OSError('smbpasswd failed')
            with self.assertRaises(OSError):share.provision()
            self.assertEqual(list(path.parent.iterdir()),[path])
            self.assertEqual(path.read_text(),'previous-password\n')
            run.side_effect=None
            run.return_value=Mock(returncode=0)
            share.provision()
            rng.assert_called_with(100_000_000)
            self.assertEqual(path.read_text(),'00000000\n')
            self.assertEqual(path.stat().st_mode&0o777,0o640)
            run.assert_called_with(['smbpasswd','-s','-a','nas'],input=path.read_text()*2,text=True,check=True)
            share.provision()
            self.assertEqual(rng.call_count,2)
            share.provision(True)
            self.assertEqual(path.read_text(),'99999999\n')
            path.unlink()
            share.provision()
            self.assertFalse(path.exists())
            (path.parent/'pin8-v1').unlink()
            share.provision()
            self.assertEqual(path.read_text(),'00012345\n')
 def test_otg_inputs(self):
    with tempfile.TemporaryDirectory() as tmp:
        root=pathlib.Path(tmp)
        (root/'functions').mkdir()
        cfg=root/'config'
        cfg.mkdir()
        with patch.object(otg,'G',root),patch.object(otg,'C',cfg),patch.object(otg.subprocess,'run'):
            otg.setup_inputs()
            for name,proto,n in [('keyboard',1,8),('mouse',0,4)]:
                node=cfg/name
                self.assertTrue(node.is_symlink())
                self.assertEqual(int((node/'report_length').read_text()),n)
                self.assertEqual(int((node/'protocol').read_text()),proto)
                self.assertEqual(int((node/'no_out_endpoint').read_text()),1)
                self.assertEqual((node/'report_desc').read_bytes(),otg.HID[name][-1])
 def test_release_inputs(self):
    with tempfile.TemporaryDirectory() as tmp:
        base=pathlib.Path(tmp)
        for name in otg.HID:
            (base/name).touch()
        with patch.object(otg,'RUNTIME',base):otg.release()
        self.assertEqual((base/'keyboard').read_bytes(),bytes(8))
        self.assertEqual((base/'mouse').read_bytes(),bytes(4))
 def test_otg_fallback(self):
    with tempfile.TemporaryDirectory() as tmp:
        root=pathlib.Path(tmp)
        with patch.object(otg,'MODE',root/'mode'),patch.object(otg,'configure') as configure:
            configure.side_effect=[OSError('HID unavailable'),None]
            with patch('sys.stderr'):otg.start()
            self.assertEqual([c.args[0] for c in configure.call_args_list],[True,False])
            (root/'network-only').touch()
            configure.reset_mock(side_effect=True)
            otg.start()
            configure.assert_called_once_with(False)
 def test_storage(self):
    row=dict(kind='SD',disk='mmcblk0',size=63864569856,busy=False,cid='a'*32,parts=[('mmcblk0p1','exfat','EEDF-F04A')])
    good=disk.select([row],None)
    self.assertTrue(good)
    for change in ({'kind':'MMC'},{'busy':True},{'size':16*1024**3},{'cid':'b'*32},{'parts':row['parts']*2},{'parts':[('mmcblk2p1','exfat','EEDF-F04A')]},{'parts':[('mmcblk0p1','swap','EEDF-F04A')]}):
        self.assertIsNone(disk.select([dict(row,**change)],good[1]))
    self.assertIsNone(disk.select([row,row],None))
 def sample(self):
    return dict(kind='SD',disk='mmcblk1',size=16*1024**3,busy=False,cid='a'*32,
                parts=[('mmcblk1p1','exfat','EEDF-F04A')],ro=False,mounted=False,
                seq='3',number='179:1',volume=15*1024**3,start=2048)
 def test_manual_binding(self):
    r=self.sample()
    dev,bound=disk.select([r],None,True)
    self.assertEqual(disk.select([r],None),(dev,bound))
    large=dict(r,size=255748702720)
    self.assertTrue(disk.select([large],None))
    self.assertIsNone(disk.select([large],bound))
    self.assertIsNone(disk.select([dict(large,mounted=True)],None))
    self.assertEqual(disk.select([r],bound),(dev,bound))
    old=dict(bound);old.pop('size')
    self.assertIsNone(disk.select([r],old))
    self.assertTrue(disk.select([dict(r,size=63864569856)],old))
 def test_format_guards(self):
    r=self.sample()
    self.assertTrue(disk.can_format(r))
    for change in (dict(kind='MMC'),dict(busy=True),dict(disk='sda'),dict(ro=True),
                   dict(parts=r['parts']*2),dict(parts=[('mmcblk1p1','swap','')]),
                   dict(parts=[('mmcblk0p1','','')]),dict(cid=''),dict(volume=0)):
        self.assertFalse(disk.can_format(dict(r,**change)))
    for change in (dict(seq='4'),dict(cid='b'*32),dict(number='179:4'),dict(start=1024)):
        with patch.object(disk,'rows',return_value=[dict(r,**change)]),patch.object(disk.subprocess,'run') as run:
            with self.assertRaises(ValueError):disk.format_card(disk.token(r))
            run.assert_not_called()
 def test_control(self):
    with patch.object(control.disk,'manage') as manage,patch.object(control.subprocess,'run') as run:
        for line in ('otg-on; reboot','mount /dev/mmcblk0','format '+'a'*24,'format '+'a'*24+' erase'):
            with self.assertRaises(ValueError):control.execute(line)
        manage.assert_not_called();run.assert_not_called()
        control.execute('format '+'a'*24+' ERASE')
        manage.assert_called_once_with('format','a'*24)
 def test_panel(self):
    h=hub.Hub()
    h.status['otg']=dict(enabled=True,state='connected',address='192.168.7.2',peer='192.168.7.1',mode='rndis')
    with patch.object(disk,'rows',return_value=[self.sample()]):h.status['card']=disk.info()
    for n in range(8):
        h.lines.append(str(n))
        fields=hub.panel(h.cmd(['status'])).splitlines()
        self.assertEqual(len(fields),82)
        self.assertEqual(fields[32:37],['connected','192.168.7.2','192.168.7.1','rndis','1'])
        self.assertEqual(fields[42:45], [disk.token(self.sample()),'1','1'])
        self.assertRegex(fields[45],r'^\d{4}-\d\d-\d\d$')
    h.log=True
    for args in (['format',fields[42],'ERASE'],['format',fields[42]],['mount','bad'],['otg','start']):
        with self.assertRaises(ValueError):h.cmd(args)
 def test_lease(self):
    reply=hub.json.dumps({'data':[[2,[],[192,168,7,1],[],[],100]]})
    self.assertEqual(usbnet.lease(reply,99),'192.168.7.1')
    self.assertFalse(usbnet.lease(reply,101))
    self.assertFalse(usbnet.lease('{"data":[]}',0))
 def test_labels(self):
    self.assertEqual(hub.chip_name('1a86','55D3','','cdc_acm'),'CH343')
    self.assertEqual(hub.chip_name('1a86','55d4','','cdc_acm'),'CH9102')
    self.assertEqual(hub.chip_name('0403','6001','FT232R USB UART','ftdi_sio'),'FT232')
    with patch.object(hub,'chip_name',side_effect=['CH343','FT232','CH9102']):
        table=hub.labels(['ttyACM0','ttyUSB1','ttyUSB0'])
    self.assertEqual(table,{'ttyUSB0':'usb0 CH343','ttyUSB1':'usb1 FT232','ttyACM0':'usb2 CH9102'})
    h=hub.Hub()
    h.status.update(ports=list(table),labels=table)
    p=hub.panel(h.cmd(['status'])).splitlines()
    self.assertEqual(p[22],'ttyUSB0,ttyUSB1,ttyACM0')
    self.assertEqual(p[49],'usb0 CH343,usb1 FT232,usb2 CH9102')
 def test_debug(self):
    h=hub.Hub()
    self.assertIn(1500000,hub.BAUD)
    h.kernel.append('mmc: test')
    h.lines.append('serial test')
    self.assertEqual(h.cmd(['logs','kernel','panel'])['lines'],['mmc: test'])
    self.assertEqual(h.cmd(['logs','serial'])['lines'],['serial test'])
    with self.assertRaises(ValueError):h.cmd(['logs','bad'])
 def test_update_guard(self):
    h=hub.Hub()
    with patch.object(hub,'media',return_value={'state':'mounted'}):
        for args in (['upgrade','0'*64,'APPLY'],['verify','path'],['upgrade','ERASE']):
            with self.assertRaises(ValueError):h.cmd(args)
    with patch.object(hub,'media',return_value={'state':'missing'}):
        with self.assertRaises(ValueError):h.cmd(['verify'])
 def test_backup_capacity(self):
    g=1024**3
    self.assertEqual(backup.capacity(600<<20,2*g,2*g,'exfat'),g)
    for args in ((g,g,5*g,'ext4'),(g,5*g,g,'exfat'),(4*g,10*g,10*g,'vfat')):
        with self.assertRaises(OSError) as error:backup.capacity(*args)
        self.assertEqual(error.exception.errno,errno.ENOSPC)
 def test_backup_requests(self):
    h=hub.Hub()
    with patch.object(hub,'media',return_value={'state':'mounted'}):
        for args in (['backup'],['backup','full'],['backup','system','ERASE'],['verify','../x']):
            with self.assertRaises(ValueError):h.cmd(args)
        h.log=True
        with self.assertRaises(ValueError):h.cmd(['backup','full','SAVE'])
    with patch.object(hub.socket,'socket') as sock:
        sock.return_value.__enter__.return_value.makefile.return_value.readline.return_value=b'NOSPACE'
        h.work('backup','system','SAVE')
    self.assertGreater(h.status['space_alert'],0)
    self.assertFalse(h.status['busy'])
 def test_local_receipt(self):
    with tempfile.TemporaryDirectory() as tmp:
        p=pathlib.Path(tmp)
        name='backup-20270101123456-s-1234abcd'
        media=['a'*32,'b'*32]
        img=p/(name+'.img')
        img.write_bytes(b'abc')
        with patch.object(upgrade,'DATA',p),patch.object(upgrade,'STATE',p),patch.object(upgrade,'state_dir'):
            with self.assertRaises(FileNotFoundError):upgrade.rollback(name,media)
            m=dict(media=media,name=name,bytes=3,sha256=hashlib.sha256(b'abc').hexdigest())
            (p/(name+'.json')).write_text(json.dumps(m))
            self.assertEqual(upgrade.rollback(name,media),m)
            with self.assertRaises(ValueError):upgrade.rollback(name,media[::-1])
            img.write_bytes(b'xyz')
            with self.assertRaises(ValueError):upgrade.rollback(name,media)
            with self.assertRaises(ValueError):upgrade.rollback('../'+name,media)
 def test_clock_zone(self):
    s=hub.stats()
    self.assertRegex(s['clock'],r'^\d\d:\d\d:\d\d$')
    self.assertRegex(s['utc_offset'],r'^[+-]\d{4}$')
    for zone in ['../Asia/Shanghai','/etc/passwd','right/UTC','-h']:
        with self.assertRaises(ValueError):control.execute('timezone '+zone)
    with patch.object(control.subprocess,'run') as sub:
        control.execute('timezone Asia/Shanghai')
        self.assertEqual(sub.call_args.args[0],['timedatectl','set-timezone','Asia/Shanghai'])
 def test_manual_sync(self):
    with patch.object(control.subprocess,'run') as sub, patch.object(control.time,'sleep'):
        with patch.object(control,'sync_stamp',side_effect=[123,None,123,124]):
            self.assertEqual(control.execute('timesync'),'OK')
        sub.assert_called_once()
        self.assertEqual(sub.call_args.args[0],['systemctl','restart','systemd-timesyncd.service'])
        for stamp in (None,123):
            with patch.object(control,'sync_stamp',return_value=stamp):
                self.assertEqual(control.execute('timesync'),'校时失败，请检查网络')
        with self.assertRaises(ValueError):control.execute('timesync server')
 def test_sync_guard(self):
    h=hub.Hub()
    with self.assertRaises(ValueError):h.cmd(['timesync','server'])
    with patch.object(hub.threading,'Thread') as worker:
        d=h.cmd(['timesync'])
        worker.return_value.start.assert_called_once()
        self.assertEqual((d['busy'],d['notice']),('timesync','正在校时'))
        with self.assertRaises(ValueError):h.cmd(['timesync'])
        with self.assertRaises(ValueError):h.cmd(['timezone','Asia/Shanghai'])
    with patch.object(hub.socket,'socket') as sock:
        client=sock.return_value.__enter__.return_value
        client.makefile.return_value.readline.return_value=b'OK\n'
        h.work('timesync')
        self.assertEqual(h.status['notice'],'校时成功')
        self.assertFalse(h.status['busy'])
        client.makefile.return_value.readline.return_value=b'FAILED\n'
        h.work('timesync')
        self.assertEqual(h.status['notice'],'校时失败，请检查网络')
 def test_isp_guard(self):
    h=hub.Hub()
    with patch.object(hub,'media',return_value={'state':'mounted'}),patch.object(hub,'ports',return_value=['ttyUSB0']):
        for args in (['isp-write','0'*24,'BURN'],['isp-check','ch584m','ttyUSB1'],['isp-check','bad','ttyUSB0']):
            with self.assertRaises(ValueError):h.cmd(args)
        h.status['busy']='isp-write'
        with self.assertRaises(ValueError):h.cmd(['open','ttyUSB0','115200'])
 def test_wch_uart(self):
    class Rom:
        def __init__(self,pid):
            self.pid=pid
            self.ops=[]
            self.rx=b''
        def write(self,packet):
            self.ops.append(packet[2])
            if packet[:2]!=b'\x57\xab' or (sum(packet[2:-1])&255)!=packet[-1]:raise AssertionError()
            if int.from_bytes(packet[3:5],'little')!=len(packet)-6:raise AssertionError()
            code=packet[2]
            reply={0xa1:bytes([self.pid,0x16]),0xa7:bytes(15)+bytes([2,1,0])+bytes(8),
                   0xa3:bytes([self.pid])}.get(code,b'\0')
            body=struct.pack('<BBH',code,0,len(reply))+reply
            self.rx=b'\x55\xaa'+body+bytes([sum(body)&255])
            return len(packet)
        def read(self,n):
            res,self.rx=self.rx[:n],self.rx[n:]
            return res
        def flush(self):pass
    for chip,pid in [('ch584m',0x84),('ch585',0x85)]:
        rom=Rom(pid)
        progress=[]
        isp.wch(rom,chip,bytes(range(253))*5,progress.append)
        self.assertEqual(progress[-1],100)
        self.assertEqual(rom.ops.count(0xa4),1)
        self.assertEqual(rom.ops.count(0xa5),rom.ops.count(0xa6)+1)
        wrong=Rom(pid^1)
        with self.assertRaises(isp.Error):isp.wch(wrong,chip,b'x',progress.append)
        self.assertNotIn(0xa4,wrong.ops)
 def test_esp_loader(self):
    loader=Mock(secure_download_mode=False,FLASH_WRITE_SIZE=1024)
    loader.get_secure_boot_enabled.return_value=False
    loader.get_flash_encryption_enabled.return_value=False
    loader.get_security_info.return_value={'chip_id':9}
    loader.flash_id.return_value=0x1640ef
    data=b'abc'*513
    loader.flash_md5sum.return_value=hashlib.md5(data).hexdigest()
    module=types.SimpleNamespace(ESP32S3ROM=Mock(return_value=loader))
    with patch.dict(sys.modules,{'esptool.targets.esp32s3':module}):
        isp.esp(None,[(0,data)],lambda n:None)
        self.assertEqual(loader.flash_block.call_count,2)
        loader.flash_md5sum.assert_called_once_with(0,len(data))
        loader.get_security_info.return_value={'chip_id':0}
        with self.assertRaises(isp.Error):isp.esp(None,[(0,data)],lambda n:None)
        self.assertEqual(loader.flash_begin.call_count,1)
 def test_isp_files(self):
    with tempfile.TemporaryDirectory() as tmp:
        p=pathlib.Path(tmp)
        (p/'ch584m.bin').write_bytes(bytes(range(32)))
        self.assertEqual(isp.plan(p,'ch584m')[0],'ch584m.bin')
        (p/'ch585.bin').symlink_to(p/'ch584m.bin')
        with self.assertRaises(OSError):isp.plan(p,'ch585')
        with self.assertRaises(isp.Error):isp.read_file(p,'../x',512)
        (p/'esp32s3.bin').write_bytes(b'\xe9'+bytes(11)+b'\x09'+bytes(80))
        self.assertEqual(isp.plan(p,'esp32s3')[1][0][0],0)
        (p/'esp32s3.bin').write_bytes(b'\xe9'+bytes(90))
        with self.assertRaises(isp.Error):isp.plan(p,'esp32s3')
 def test_stream(self):
    h=hub.Hub()
    master,slave=pty.openpty()
    h.port=serial.Serial(os.ttyname(slave),115200,timeout=0)
    threading.Thread(target=h.receive,daemon=True).start()
    os.write(master,b'SERIAL-IN\n')
    for i in range(30):
        if h.lines:break
        time.sleep(.06)
    self.assertIn("SERIAL-IN",h.cmd(['status'])['serial']['lines'])
    for bad in (['hex','0'],['hex','GG'],['hex','FF','ttyUSB99']):
        with self.assertRaises(ValueError):h.cmd(bad)
    h.cmd(['hex','00AF1B',pathlib.Path(h.port.port).name])
    self.assertEqual(os.read(master,3),b'\0\xaf\x1b')
    for op,data,expected in [('tx','abc',b'abc'),('hex','01 00 FF',b'\1\0\xff')]:
        h.cmd([op,data]);self.assertEqual(os.read(master,len(expected)),expected)
    with self.assertRaises(ValueError):h.cmd(['files','../../etc'])
    with self.assertRaises(ValueError):h.cmd(['up'])
    with self.assertRaises(ValueError):h.cmd(['log','on'])
    h.close();os.close(master);os.close(slave)
 def test_pick_network(self):
    eth=dict(name='eth0',up=True,address='192.0.2.1')
    wifi=dict(name='wlan0',up=True,address='192.0.2.2')
    self.assertEqual(netcheck.choose(eth,[wifi]),eth)
    self.assertEqual(netcheck.choose(dict(eth,up=False),[wifi]),wifi)
    for name in ('otg0','wwan0','tailscale0','docker0','lo'):
        with self.assertRaises(ValueError):netcheck.checked(dict(eth,name=name))
    with self.assertRaises(ValueError):netcheck.checked(netcheck.choose(dict(eth,up=False),[]))
 def test_host_rules(self):
    for target in ('127.0.0.1','--help','host;foo','-I','bad address','192.0.2.400','host/name','::1','224.0.0.1'):
        with self.assertRaises(ValueError):netcheck.normalized(target)
    self.assertEqual(netcheck.normalized('ExAmPlE.com.'),'example.com')
    self.assertEqual(netcheck.normalized('2001:db8::1'),'2001:db8::1')
    self.assertEqual(set(netcheck.TARGETS),{'baidu','google','github','aliyun'})
 def test_ping_loss(self):
    none=netcheck.parse_ping('5 packets transmitted, 0 received, 100% packet loss, time 1640ms')
    self.assertNotIn('avg',none)
    self.assertEqual(none['loss'],'100%')
    partial=b'5 packets transmitted, 4 received, 20% packet loss, time 1660ms\nrtt min/avg/max/mdev = 1.00/2.00/4.00/1.10 ms'
    with patch.object(netcheck,'query',return_value=Mock(stdout=partial)) as q:
        p=netcheck.ping(dict(name='eth0',up=True,address='192.0.2.1'),'192.0.2.2')
        self.assertEqual((p['avg'],p['received'],p['loss']),('2.00','4/5','20%'))
        args=q.call_args[0][0]
        self.assertNotIn('-w',args)
        self.assertEqual(args[args.index('-I')+1],'eth0')
 def test_regional_sample(self):
    link=dict(name='wlan0',up=True,address='192.0.2.1')
    self.assertEqual(set(netcheck.SERVERS),{'cloudflare','shanghai','kunshan','nanjing'})
    with patch.object(netcheck,'query',return_value=Mock(returncode=28,stdout=b'200 192.0.2.1 250000 0 0.5 1.5 image/jpeg')) as q:
        self.assertEqual(netcheck.internet(link,'192.0.2.3',True,netcheck.SERVERS['shanghai']),'2.00')
        self.assertIn('if!wlan0',q.call_args.args[0])
    with patch.object(netcheck,'query',return_value=Mock(returncode=28,stdout=b'200 192.0.2.1 1024 0 0.5 1.5 image/jpeg')):
        with self.assertRaises(ValueError):netcheck.internet(link,'192.0.2.3',True,netcheck.SERVERS['kunshan'])
 def test_speed_bounds(self):
    with patch.object(netcheck,'transfer',return_value=(.01,0)) as t:
        for down in (True,False):netcheck.internet({},'192.0.2.10',down)
        self.assertEqual(sum(c.args[-1] for c in t.call_args_list),12<<20)
    link=dict(name='eth0',up=True,address='192.0.2.1')
    with patch.object(netcheck,'query',return_value=Mock(stdout=b'[{"dev":"eth0","gateway":"192.0.2.3"}]',returncode=0)):
        with self.assertRaises(ValueError):netcheck.lan(link,'192.0.2.3',True)
    with patch.object(netcheck,'lan',return_value='10.00') as m:
        progress={}
        with self.assertRaises(ValueError):
            netcheck.speed(link,'192.0.2.5',progress.update,Mock(side_effect=[None,ValueError()]))
        self.assertEqual(m.call_count,1)
        self.assertNotIn('down',progress)
 def test_wifi(self):
    ap=dict(RsnFlags=0x100,WpaFlags=0,Flags=1)
    self.assertEqual(wireless.security(ap),'WPA-PSK')
    self.assertEqual(wireless.security(dict(ap,RsnFlags=0x400)),'SAE')
    self.assertEqual(wireless.security(dict(ap,RsnFlags=0x200)),'OTHER')
    self.assertEqual(wireless.security(dict(ap,RsnFlags=0,Flags=0)),'OPEN')
    with self.assertRaises(ValueError):wireless.validate('WPA-PSK','short',None)
    wireless.validate('WPA-PSK','',True)
    wireless.validate('WPA-PSK','ValidTestKey',None)
    row=wireless.public_rows({1:dict(ssid=b'a\tb\n',active=True,strength=86,mode='OPEN',token='f'*24,saved='/secret/profile')})[0]
    self.assertEqual(row.split('\t')[1],'a?b?')
    self.assertNotIn('secret',row)
    with self.assertRaises(ValueError):wireless.Wifi().handle('wifi join wrong 0')
 def test_remote_controls(self):
    mesh=tailnet.Mesh()
    for url in ('https://login.tailscale.com.evil.invalid/a/abcdef','http://login.tailscale.com/a/abcdef','https://login.tailscale.com/a/abcde?send=1'):
        self.assertFalse(tailnet.clean_url(url))
    with self.assertRaises(ValueError):mesh.handle('up --advertise-exit-node')
    with patch.object(tailnet,'service') as svc,patch.object(tailnet,'run') as cli,patch.object(tailnet,'status',return_value={'state':'NeedsLogin','url':''}),patch.object(tailnet.subprocess,'Popen') as start:
        mesh.update('connect')
        self.assertIn('--shields-up',start.call_args.args[0])
        self.assertIn('--accept-routes=false',start.call_args.args[0])
        self.assertIn('--accept-dns=false',start.call_args.args[0])
        mesh.login=None
        mesh.update('down')
        cli.assert_called_once_with('down',timeout=12)
        svc.assert_called_with('disable')
        self.assertFalse(mesh.info['url'])
 def test_restrict_ping(self):
    with patch.object(hub,'wired',return_value={}),patch.object(hub.netcheck,'connected',return_value={'up':False}),patch.object(hub,'run') as r:
        h=hub.Hub();h.work('ping');r.assert_not_called()
 def test_ec20(self):
    with patch.object(hub,'run',side_effect=['/org/freedesktop/ModemManager1/Modem/2 [Quectel] EC20','{"modem":{"generic":{"state":"registered","signal-quality":{"value":73}}}}']):
        m=hub.modem();self.assertTrue(m['present']);self.assertFalse(m['online']);self.assertEqual(m['signal'],73)
 def test_ec20_traffic(self):
    data={'ifindex':'4','rx_bytes':'1048576','tx_bytes':'1024'}
    h=hub.Hub()
    with patch.object(hub,'ec20',return_value={'state':'connected','ports':['ttyUSB2 (at)','wwan0 (net)']}):
        cell=hub.modem()
    meter=hub.CellTraffic()
    def sample(t):
        with patch.object(hub,'read',side_effect=lambda path:data.get(path.name,'')),patch.object(hub.time,'monotonic',return_value=t):
            return meter.snapshot(cell)
    a=sample(1)
    self.assertEqual(a['interface'],'wwan0')
    self.assertEqual(a['bytes'],1049600)
    self.assertIsNone(a['rx_bps'])
    data.update(rx_bytes='1050624',tx_bytes='2048')
    b=sample(3)
    self.assertEqual((b['rx_bps'],b['tx_bps']),(1024,512))
    self.assertEqual(sample(3.1)['rx_bps'],1024)
    data['ifindex']='7'
    self.assertIsNone(sample(4)['rx_bps'])
    data['rx_bytes']='0'
    self.assertIsNone(sample(5)['rx_bps'])
    self.assertEqual(sample(6)['rx_bps'],0)
    data.clear()
    self.assertIsNone(sample(7)['bytes'])
    h.status['cell']=cell
    d=h.cmd(['status'])
    d['cell']=b
    self.assertEqual(hub.panel(d).splitlines()[-6:],['wwan0','1050624','2048','1052672','1024','512'])
 def test_ec20_qmi(self):
    listing='/org/freedesktop/ModemManager1/Modem/0 [QUALCOMM INCORPORATED] QUECTEL Mobile Broadband Module'
    for revision,expected in [('EC20CEFILGR08A03M1G',True),('EC25ABC',False),('EC200U',False),('',False)]:
        desc=hub.json.dumps({'modem':{'generic':{'plugin':'quectel','revision':revision,'primary-port':'cdc-wdm0','state':'registered'}}})
        with patch.object(hub,'run',side_effect=[listing,desc]):
            self.assertEqual(hub.modem()['present'],expected)
    with patch.object(hub,'run',side_effect=[listing+'\n'+listing.replace('/0','/1'),desc.replace('""','"EC20"'),desc.replace('""','"EC20"')]):
        self.assertFalse(hub.modem()['present'])
class WorkspaceChecks(unittest.TestCase):
 def setUp(self):
    import workfiles
    tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
    self.root=pathlib.Path(tmp.name)/'os';self.root.mkdir()
    self.tf=self.root.parent/'data';self.tf.mkdir()
    self.fs=workfiles.Browser(self.root,self.tf)
    self.src=self.root/'folder'
    self.src.mkdir()
    (self.src/'msg').write_bytes(b'\x00\x01\xff')
    mount=patch('workfiles.os.path.ismount',return_value=True)
    mount.start();self.addCleanup(mount.stop)
 def cmd(self,op='list',key=''):
    return self.fs.handle(3,op,key).splitlines()
 def join(self):
    for _ in range(100):
        r=self.cmd()
        if r[0]!='busy':return r
        time.sleep(.01)
    self.fail('file job timeout')
 def test_viewer_descriptor(self):
    import viewer
    f=self.root/'a.txt';f.write_text('hello')
    (self.root/'b.txt').symlink_to(f)
    self.cmd()
    keys={v[1]:k for k,v in self.fs.items.items()}
    fd,ext=viewer.get_file(self.fs,keys['a.txt'])
    try:self.assertEqual((ext,os.read(fd,5)),('txt',b'hello'))
    finally:os.close(fd)
    with self.assertRaises(ValueError):viewer.get_file(self.fs,keys['b.txt'])
    f.write_text('changed')
    with self.assertRaises(FileNotFoundError):viewer.get_file(self.fs,keys['a.txt'])
    self.assertEqual(viewer.wrap('中文ABC',4),['中文','ABC'])
 def test_folder_copy(self):
    key=self.cmd()[7].split('\t')[1]
    self.cmd('copy',key);self.cmd('tf');self.cmd('paste')
    self.assertEqual(self.join()[6],'pasted')
    self.assertEqual((self.tf/'folder/msg').read_bytes(),b'\x00\x01\xff')
    self.cmd('paste');self.assertEqual(self.join()[1],'exists')
    key=self.cmd()[7].split('\t')[1]
    with self.assertRaises(PermissionError):self.cmd('remove',key)
    self.assertEqual(self.cmd('ask',key),['confirm'])
    self.cmd('remove',key)
    self.assertEqual(self.join()[6],'deleted')
    self.assertTrue(self.src.is_dir());self.assertFalse((self.tf/'folder').exists())
 def test_stale_delete(self):
    key=self.cmd()[7].split('\t')[1]
    self.cmd('ask',key)
    (self.src/'new').touch()
    with self.assertRaises(FileNotFoundError):self.cmd('remove',key)
    self.assertTrue(self.src.exists())
 def test_no_symlinks_and_offline(self):
    import workfiles
    (self.root/'aaa').symlink_to(self.src)
    key=self.cmd()[7].split('\t')[1]
    for cmd in ('open','ask','copy'):
        with self.assertRaises(ValueError):self.cmd(cmd,key)
    with patch.object(workfiles.os.path,'ismount',return_value=False):
        with self.assertRaises(FileNotFoundError):self.cmd('tf')
    self.assertEqual(workfiles.code(PermissionError()),'denied')
 def test_usb_browser(self):
    import usbdrive
    folder=self.root.parent/'usb';folder.mkdir()
    fd=os.open(folder,os.O_DIRECTORY)
    try:
        mid=next(l.split()[1] for l in pathlib.Path(f'/proc/self/fdinfo/{fd}').read_text().splitlines() if l.startswith('mnt_id:'))
    finally:os.close(fd)
    key='1'*20
    entry=dict(name='sda1',label='My USB',size=2048,path=str(folder),kind='u',fs='VFAT',mid=mid)
    with patch.object(usbdrive,'volumes',return_value={key:entry}) as scan:
        self.assertEqual(self.cmd('emmc')[6].split('\t')[1:],['u',key,'2048','sda1','VFAT','My USB'])
        with self.assertRaises(ValueError):self.cmd('eject',key)
        self.cmd('copy',self.cmd()[7].split('\t')[1])
        with self.assertRaises(FileNotFoundError):self.cmd('volume','../../')
        self.assertEqual(self.cmd('volume',key)[1],'sda1')
        self.cmd('paste');self.assertTrue(self.join()[6].startswith('pasted'))
        self.assertEqual((folder/'folder/msg').read_bytes(),b'\x00\x01\xff')
        self.assertEqual(self.cmd('up')[1],'sda1')
        row=self.cmd('volume',key)[7].split('\t')
        self.cmd('copy',row[1])
        entry['mid']='99999999'
        with self.assertRaises(FileNotFoundError):self.cmd('open',row[1])
        entry['mid']=mid
        scan.return_value={'2'*20:entry}
        gone=self.cmd()
        self.assertEqual(gone[1],'emmc')
        self.assertEqual(gone[6].split('\t')[0],'gone')
        self.assertIsNone(self.fs.clip)
        with self.assertRaises(FileNotFoundError):self.cmd('eject',key)
        scan.return_value={}
        self.assertEqual(self.cmd()[6],'-')
 def test_usb_only_and_mount_options(self):
    import usbdrive
    for dev in ('mmcblk0p6','mmcblk1p1','sda1/..','../sda','nvme0n1','loop0','dm-0'):
        with self.assertRaises(ValueError):usbdrive.identify(dev)
    with patch.object(usbdrive,'BLOCK',self.root):
        (self.root/'sdb1').mkdir()
        with self.assertRaises(ValueError):usbdrive.identify('sdb1')
    with patch.object(usbdrive.pwd,'getpwnam',return_value=Mock(pw_uid=1000)),patch.object(usbdrive.grp,'getgrnam',return_value=Mock(gr_gid=999)):
        for fs in usbdrive.TYPES:
            opts=usbdrive.options(fs,False).split(',')
            self.assertTrue({'nodev','nosuid','noexec'}.issubset(opts))
            self.assertIn('ro' if fs=='ntfs' else 'rw',opts)
            self.assertIn('ro',usbdrive.options(fs,True).split(','))
        with self.assertRaises(ValueError):usbdrive.options('unknown',False)
 def test_usb_fat_names(self):
    import usbdrive
    with patch.object(usbdrive.Path,'read_bytes',return_value=b'E:ID_FS_VERSION=FAT32\nE:ID_FS_LABEL_ENC=My\\x20USB\\x09Drive\nE:ID_MODEL=Backup'):
        self.assertEqual(usbdrive.details('vfat','8:1','sda1'),dict(fs='FAT32',label='My USB Drive'))
    with patch.object(usbdrive.Path,'read_bytes',return_value='E:ID_MODEL_ENC=移动硬盘\\x20Pro'.encode()):
        self.assertEqual(usbdrive.details('ntfs','8:1','sda1')['label'],'移动硬盘 Pro')
    with patch.object(usbdrive.Path,'read_bytes',side_effect=PermissionError()):
        self.assertEqual(usbdrive.details('vfat','8:1','sda1'),dict(fs='VFAT',label='sda1'))
 def test_usb_mount_filter(self):
    import usbdrive
    base=self.root/'usb';base.mkdir()
    for k in ('sda1','sdb1','sdc'):
        p=self.root/k;p.mkdir();(p/'size').write_text('20')
    rows=[('16','8:1',str(base/'sda1-12'),['noexec','nosuid','nodev','rw'],'vfat','/dev/sda1'),
          ('17','8:1',str(base/'sdb1-12'),['noexec','nosuid','nodev','ro'],'ntfs','/dev/sdb1'),
          ('18','8:1','/data',['noexec','nosuid','nodev'],'exfat','/dev/mmcblk1p1'),
          ('19','8:1',str(base/'sdc-11'),['noexec','nosuid','nodev'],'ext4','/dev/sdc')]
    with patch.object(usbdrive,'mounts',return_value=rows),patch.object(usbdrive,'BASE',base),patch.object(usbdrive,'BLOCK',self.root),patch.object(usbdrive,'identify',return_value=('12','8:1')):
        found=usbdrive.volumes()
        self.assertEqual([(v['name'],v['kind']) for v in found.values()],[('sda1','u'),('sdb1','r')])
        with patch.object(usbdrive.subprocess,'run') as um:
            with self.assertRaises(ValueError):control.execute('usb-eject /data')
            with self.assertRaises(ValueError):control.execute('usb-eject '+'0'*20)
            um.assert_not_called()
            control.execute('usb-eject '+next(iter(found)))
            self.assertEqual(um.call_args[0][0],['umount',str(base/'sda1-12')])
 def test_engine_access(self):
    import engine
    with patch.object(engine,'request',return_value={'status':200,'data':[]}) as rpc:
        for command in ('docker delete bad','docker restart '+('a'*63),'docker run shell','docker stop bad'):
            with self.assertRaises(ValueError):control.execute(command)
        rpc.assert_not_called()
        rpc.side_effect=[{'status':200,'data':{'Version':'test'}},{'status':200,'data':[]}]
        self.assertEqual(control.execute('docker list'),'ok\ntest\n0\n0')
    for path in ('https://example.org/', '/info\r\nX: 1', '/info bad'):
        with self.assertRaises(ValueError):engine.request('GET',path)

if __name__=='__main__':unittest.main()
