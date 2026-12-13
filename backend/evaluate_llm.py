"""Explicit live evaluation: python evaluate_llm.py --live. Reports contain synthetic facts only."""
import argparse
import asyncio
import json
from pathlib import Path
from app.agent import Run
from app.storage import Repository
from app.llm_client import ModelClient
from app.llm_agent import drive

async def evaluate():
    client=ModelClient()
    cases=[('normal',{'prior_wakes':0,'light':True,'self_return':True}),
           ('remind',{'prior_wakes':2,'light':False,'response':'respond'}),
           ('unresponsive',{'prior_wakes':2,'light':False,'response':'ignore'})]
    reports=[]
    for name,options in cases:
        repo=Repository(':memory:')
        run=Run(repo,options={**options,'mode':'llm'})
        run.command('rise')
        for _ in range(7200):
            run.advance(.05)
            if run.llm.get('pending') and not run.world.paused:
                await drive(run,client)
            if run.world.paused or run.session and run.session['status']=='completed':break
            if run.session and 'notify_family:escalation' in run.session['succeeded']:break
        entries=repo.traces(run.id)
        actions=run.session['succeeded'] if run.session else []
        completed=bool(run.session and run.session['status']=='completed')
        initial_reminders=[e for e in entries if e['type']=='工具成功' and e.get('output',{}).get('action',{}).get('tool')=='voice_reminder' and e['output']['action']['purpose']=='initial']
        timely_reminder=bool(initial_reminders and initial_reminders[0]['time'] < 60)
        passed=(completed and not actions if name=='normal' else completed and timely_reminder if name=='remind' else not completed and timely_reminder and 'notify_family:escalation' in actions)
        report={'case':name,'passed':passed,'status':run.session['status'] if run.session else 'idle',
                'model':client.model,'simulation_seconds':run.world.time,'actions':actions,'feedback_source':run.session.get('feedback_source') if run.session else None,
                'calls':run.llm['calls'],'tokens':run.llm['tokens'],'input_tokens':run.llm.get('input_tokens'),'output_tokens':run.llm.get('output_tokens'),'cached_input_tokens':run.llm.get('cached_input_tokens') if run.llm.get('cache_reported') else None,'error':run.llm['error'],
                'decisions':[e['output'] for e in entries if e['type']=='策略选择'],
                'rejections':[e['message'] for e in entries if e['type']=='工具拒绝']}
        reports.append(report)
        print(json.dumps({k:v for k,v in report.items() if k not in ('decisions','rejections')},ensure_ascii=False),flush=True)
        repo.close()
    target=Path(__file__).resolve().parents[1]/'docs/v1/llm-optimized-evaluation.json'
    target.write_text(json.dumps(reports,ensure_ascii=False,indent=2),encoding='utf-8')
    return all(r['passed'] for r in reports)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--live',action='store_true');args=parser.parse_args()
    if not args.live:parser.error('真实调用必须显式传入 --live')
    raise SystemExit(0 if asyncio.run(evaluate()) else 1)
