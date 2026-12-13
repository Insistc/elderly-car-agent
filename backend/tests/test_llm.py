import asyncio
import json
import unittest
from app.agent import Run
from app.storage import Repository
from app.llm_agent import ToolSession, drive, observed_context, TOOLS, available_tools
from app.llm_client import ModelError


class LLMTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.repo = Repository(':memory:')
        self.run = Run(self.repo, options={'mode':'llm', 'response':'ignore'})
        self.run.command('rise')
        for _ in range(80): self.run.advance(.05)

    def tearDown(self):
        self.repo.close()

    def session(self):
        tools = ToolSession(self.run)
        ids = [tools.invoke(n, {})['evidence_id'] for n in ('get_current_state','query_night_history','get_environment','evaluate_risk')]
        return tools, {'reason':'依据已查询数据进行处理', 'evidence_ids':ids}

    def test_model_boundary_excludes_simulation_answers(self):
        sent = json.dumps(observed_context(self.run)) + json.dumps(TOOLS)
        for forbidden in ('self_return', 'fail_light', 'response_at', 'prior_wakes', 'ignore'):
            self.assertNotIn(forbidden, sent)

    def test_guard_rejects_early_finish_unknown_tool_and_bad_evidence(self):
        tools, args = self.session()
        self.assertIn('error', tools.invoke('finish_episode',args))
        self.assertIn('error', tools.invoke('set_actor',{}))
        self.assertIn('error', tools.invoke('send_reminder',{**args,'evidence_ids':[9999]}))
        self.assertIn('error', tools.invoke('schedule_followup',{**args,'seconds':0}))
        self.assertIn('error', tools.invoke('notify_caregiver',{**args,'purpose':'escalation'}))

    def test_actions_idempotent_and_followup_driven_by_model(self):
        tools, args = self.session()
        self.assertEqual(tools.invoke('turn_on_light',args)['status'],'succeeded')
        self.assertEqual(tools.invoke('turn_on_light',args)['status'],'already_succeeded')
        tools.invoke('send_reminder',args)
        tools.invoke('schedule_followup',{**args,'seconds':45})
        self.assertEqual(self.run.next_check,self.run.world.time+45)
        self.assertEqual(self.repo.db.execute('SELECT COUNT(*) FROM actions').fetchone()[0],2)

    def test_world_held_while_deciding_and_restores_pending(self):
        before = self.run.world.time
        self.run.advance(100)
        self.assertEqual(self.run.world.time,before)
        state = self.run.state();state['llm']['status']='thinking'
        restored = Run(self.repo,saved=state)
        self.assertEqual(restored.llm['status'],'queued')

    def test_cannot_skip_initial_reminder_or_timeout_notification(self):
        tools,args=self.session()
        self.assertIn('error',tools.invoke('schedule_followup',{**args,'seconds':60}))
        tools.invoke('send_reminder',args)
        self.run.world.time = 304
        later,args=self.session()
        self.assertIn('error',later.invoke('schedule_followup',{**args,'seconds':60}))
        later.invoke('notify_caregiver',{**args,'purpose':'escalation'})
        self.assertEqual(later.invoke('schedule_followup',{**args,'seconds':60})['status'],'scheduled')

    async def test_model_error_visible_no_silent_rule_execution(self):
        class Broken:
            model='fake'
            async def complete(self,*args):raise ModelError('连接失败')
        await drive(self.run,Broken())
        self.assertTrue(self.run.world.paused)
        self.assertEqual(self.run.llm['status'],'error')
        self.assertEqual(self.run.options['mode'],'llm')
        self.assertEqual(self.run.session['succeeded'],[])
        self.run.command('use_rules')
        self.assertFalse(self.run.is_llm)
        self.assertEqual(self.run.options['mode'],'llm')
        self.assertIn('turn_on_light:initial',self.run.session['succeeded'])

    async def test_reset_or_pause_invalidates_inflight_model_result(self):
        started, release = asyncio.Event(), asyncio.Event()
        class Delayed:
            model='fake'
            async def complete(self,*args):
                started.set();await release.wait()
                return {'role':'assistant','content':None,'tool_calls':[{'id':'x','function':{'name':'get_current_state','arguments':'{}'}}]},{}
        task=asyncio.create_task(drive(self.run,Delayed()))
        await started.wait();self.run.command('pause');release.set();await task
        self.assertFalse(any(e['type']=='状态查询' and e['message'].startswith('智能体调用') for e in self.repo.traces(self.run.id)))
        self.assertTrue(self.run.llm['pending'])

    async def test_actual_tool_loop_and_token_accounting(self):
        self.run = Run(self.repo, options={'mode':'llm','prior_wakes':0,'light':True})
        self.run.command('rise')
        for _ in range(80): self.run.advance(.05)
        class Fake:
            model='fake'
            async def complete(self,messages,tools):
                results=[json.loads(m['content']) for m in messages if m['role']=='tool']
                if not results:
                    names=['get_current_state','query_night_history','get_environment','evaluate_risk']
                    calls=[{'id':str(i),'type':'function','function':{'name':n,'arguments':'{}'}} for i,n in enumerate(names)]
                else:
                    args={'reason':'先观察反馈','evidence_ids':[r['evidence_id'] for r in results],'seconds':60}
                    calls=[{'id':'wait','type':'function','function':{'name':'schedule_followup','arguments':json.dumps(args)}}]
                return {'role':'assistant','content':None,'tool_calls':calls},{'total_tokens':10}
        await drive(self.run,Fake())
        self.assertEqual(self.run.llm['status'],'waiting')
        self.assertEqual(self.run.llm['calls'],2)
        self.assertEqual(self.run.llm['tokens'],20)

    async def test_malformed_arguments_are_returned_for_model_repair(self):
        class Repair:
            model='fake'
            def __init__(self):self.count=0
            async def complete(self,messages,tools):
                self.count+=1
                if self.count == 1:
                    return {'role':'assistant','content':None,'tool_calls':[{'id':'bad','function':{'name':'get_current_state','arguments':'{'}}]},{}
                assert '合法JSON' in messages[-1]['content']
                raise ModelError('测试停止')
        model=Repair()
        await drive(self.run,model)
        self.assertEqual(model.count,2)
        self.assertTrue(any(e['type']=='工具拒绝' for e in self.repo.traces(self.run.id)))

    def test_pause_resume_does_not_bypass_model_error(self):
        self.run.llm.update(status='error',pending=False,error='连接异常')
        self.run.world.paused=True
        with self.assertRaises(ValueError):self.run.command('resume')
        self.run.command('retry_llm')
        self.assertTrue(self.run.llm['pending'])
        self.assertFalse(self.run.world.paused)

    def test_finish_requires_real_return_and_fresh_assessment(self):
        tools,args=self.session()
        self.run.llm['pending']=False
        self.run.world.return_to_bed()
        for _ in range(100):
            self.run.llm['pending']=False
            self.run.advance(.05)
        fresh,args=self.session()
        self.assertEqual(fresh.invoke('finish_episode',args)['status'],'completed')

    def test_prepared_summary_is_fresh_and_contains_no_scenario_answers(self):
        tools=ToolSession(self.run)
        packet=tools.prepare()
        self.assertEqual(packet['risk'],65)
        self.assertEqual(packet['wake_count'],3)
        self.assertIn(packet['evidence_id'],tools.evidence)
        for key in ('response','self_return','fail_light','targets','last_decision'):
            self.assertNotIn(key,packet)
        self.assertNotIn('evidence',packet)
        self.run.world.light=True
        self.assertTrue(ToolSession(self.run).prepare()['light'])

    def test_phase_tools_and_followup_deadline(self):
        names=lambda:{t['function']['name'] for t in available_tools(self.run)}
        self.assertNotIn('finish_episode',names())
        tools,args=self.session();tools.invoke('send_reminder',args)
        self.run.world.time=244
        self.assertEqual(tools.invoke('schedule_followup',{**args,'seconds':120})['status'],'scheduled')
        self.assertEqual(self.run.next_check,304)
        self.run.world.actor['state']='lying'
        self.assertIn('finish_episode',names())
        self.assertNotIn('turn_on_light',names())

    async def test_summary_allows_one_request_and_records_usage_breakdown(self):
        self.run=Run(self.repo,options={'mode':'llm','prior_wakes':0,'light':True})
        self.run.command('rise')
        for _ in range(80):self.run.advance(.05)
        class SummaryModel:
            model='fake'
            async def complete(self,messages,tools):
                packet=json.loads(messages[1]['content'])
                args={'reason':'低风险观察','evidence_ids':[packet['evidence_id']],'seconds':120}
                return {'role':'assistant','tool_calls':[{'id':'wait','function':{'name':'schedule_followup','arguments':json.dumps(args)}}]},{'prompt_tokens':500,'completion_tokens':50,'total_tokens':550,'prompt_tokens_details':{'cached_tokens':100}}
        await drive(self.run,SummaryModel())
        self.assertEqual(self.run.llm['calls'],1)
        self.assertEqual((self.run.llm['input_tokens'],self.run.llm['output_tokens'],self.run.llm['cached_input_tokens']),(500,50,100))
        self.assertFalse(self.run.llm['usage_partial'])

if __name__=='__main__':unittest.main()
