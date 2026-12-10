"""The files a role is told to read are the files the required-read check enforces. Made-up files only.

On 2026-12-07 a Strategy Manager was shown role_files, which names the three drafts, while the check required each
author's checked output as well. It read each draft twice and no output, and the run stopped before the report.
"""
import ast
from contextlib import redirect_stdout
from datetime import datetime
import io
import json
from pathlib import Path
import re
import sys
import tempfile
from types import SimpleNamespace
from typing import Any
import unittest
from unittest.mock import Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import desk_files
from desk_files import AssignedFiles,MissingAssignedReads,reply_with_required_reads
from desk_role_contracts import AUTHORS,READS,author_files,given_drafts,latest
from desk_sources import write_json
from desk_timing import timed_role
from desk_claims import parse_response
import model_calls

SOURCE=Path(__file__).resolve().parents[1]/'equity_research_agent_team.py'
CONTRACTS={'investment_advisor.md':'Investment Advisor','strategy_manager.md':'Strategy Manager','verifier.md':'Verifier'}
REPLY={'claims':[],'failures':[],'sections':{},'draft':'Made-up draft'}


def method(owner,name):
    tree=ast.parse(SOURCE.read_text(encoding='utf-8'))
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name==owner)
    return next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name==name)


def flat(pairs):
    return [name for pair in pairs.values() for name in (pair['output'],pair['draft'])]


class ManagerReadListTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.run=Path(self.tmp.name).resolve()
        for author in AUTHORS:self.save(author,1)
        (self.run/'report.md').write_text('Made-up report\n',encoding='utf-8')
        write_json(self.run/'verifier_input.json',{'made_up':True})
        (self.run/'earnings_release_Ex99-1.txt').write_text('A made-up release.\n',encoding='utf-8')

    def save(self,author,number):
        folder=self.run/'nodes'/f'{author.replace(" ","_")}_{number}';folder.mkdir(parents=True)
        write_json(folder/'output.json',{'draft':'Made-up draft'})
        (folder/'draft.md').write_text('Made-up draft',encoding='utf-8')

    def role_call(self,role,file_name,reader,skill_files=(),drop_on=None):
        """Runtime.role_call as written, with a made-up crew. reader(store, packet) plays the model's tool calls."""
        seen={'packets':[],'goals':[]}
        class FakeCrew:
            def __init__(self,**kwargs):pass
            def kickoff(self,inputs):
                packet=json.loads(inputs['payload']);seen['packets'].append(packet);seen['goals'].append(inputs['role_task'])
                if len(seen['goals'])==drop_on:raise ConnectionResetError(10054,'made-up dropped connection')
                reader(seen['store'],packet)
                return SimpleNamespace(raw=json.dumps(REPLY))
        def tool(store):seen['store']=store;return store
        scope={'Any':Any,'Path':Path,'json':json,'re':re,'AssignedFiles':AssignedFiles,
               'reply_with_required_reads':reply_with_required_reads,'file_tool':tool,'timed_role':timed_role,
               'CLAIMS_ROLES':set(CONTRACTS),'ROLE_CONTRACTS':CONTRACTS,'author_files':author_files,'latest':latest,
               'manager_contract':lambda run:'made-up contract','load_sources':lambda run:({},{}),
               'with_repairs':lambda attempt,texts,facts,on_attempt,validator:(attempt(None),[{}]),
               'validate_role':None,'within_time_limit':model_calls.within_time_limit,
               'retry_reason':model_calls.retry_reason,'CALL_TIME_LIMIT_SECONDS':model_calls.CALL_TIME_LIMIT_SECONDS,
               'RETRY_WAIT_SECONDS':0,'RATE_LIMIT_WAIT_SECONDS':0,'datetime':datetime,'time':SimpleNamespace(sleep=lambda seconds:None),'Agent':lambda **k:None,'Task':lambda **k:None,
               'Crew':FakeCrew,'Process':SimpleNamespace(sequential='sequential'),'parse_response':parse_response}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[method('Runtime','role_call')],type_ignores=[])),str(SOURCE),'exec'),scope)
        (self.run/'team_report.json').write_text('{}',encoding='utf-8')
        stub=SimpleNamespace(output_dir=self.run,nodes_dir=self.run/'nodes',skill_files=list(skill_files),role_call_counts={},
                             llm=object(),instructions=lambda name:'Role instructions',save_node=Mock())
        envelope={'task':'Made-up task.','context':{},'expected_output':'JSON'}
        seen['stub']=stub
        with redirect_stdout(io.StringIO()):seen['output']=scope['role_call'](stub,role,file_name,envelope)
        return seen

    def manager_envelope(self):
        """EquityResearchFlow._manager_call as written: the envelope it hands to the role call."""
        scope={'Any':Any,'author_files':author_files,'latest':latest,'SECTIONS':('Overview',),'numbered_lines':lambda path:'release'}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[method('EquityResearchFlow','_manager_call')],type_ignores=[])),str(SOURCE),'exec'),scope)
        captured={}
        runtime=SimpleNamespace(output_dir=self.run,envelope=lambda task,context,expected:{'task':task,'context':context,'expected_output':expected},
                                save_node=Mock(),role_call=lambda role,file_name,envelope:captured.update(envelope) or {})
        scope['_manager_call'](SimpleNamespace(runtime=runtime,role_outputs=dict.fromkeys(AUTHORS,'')),'Review and compile')
        return captured

    def test_each_author_is_one_pair_of_output_and_draft(self):
        pairs=author_files(self.run,'Strategy Manager')
        self.assertEqual(list(pairs),list(AUTHORS))
        for author,pair in pairs.items():
            folder='nodes/'+author.replace(' ','_')+'_1/'
            self.assertEqual(pair,{'output':folder+'output.json','draft':folder+'draft.md'})
        self.assertEqual(list(author_files(self.run,'Investment Advisor')),list(AUTHORS[:2]))
        self.assertEqual(list(author_files(self.run,'Verifier')),list(AUTHORS))
        self.assertEqual(author_files(self.run,'Research Analyst'),{})

    def test_a_corrected_author_is_paired_from_its_second_folder(self):
        self.save('Financial Analyst',2)
        pair=author_files(self.run,'Strategy Manager')['Financial Analyst']
        self.assertEqual(pair,{'output':'nodes/Financial_Analyst_2/output.json','draft':'nodes/Financial_Analyst_2/draft.md'})

    def test_the_manager_is_shown_the_six_files_the_check_requires(self):
        context=self.manager_envelope()['context']
        shown=flat(context['assigned_role_files'])
        self.assertEqual(len(shown),6)
        seen=self.role_call('Strategy Manager','strategy_manager.md',lambda store,packet:[store.read(f) for f in store.files])
        self.assertEqual(sorted(shown),sorted(seen['store'].files))
        # role_files keeps its saved shape: the drafts the sections are selected from.
        self.assertEqual(context['role_files'],{a:p['draft'] for a,p in context['assigned_role_files'].items()})
        write_json(self.run/'nodes/Strategy_Manager_1/input.json',{'task':'t','context':{'assigned_context':context,'skill_output_files':[]},'expected_output':''})
        self.assertEqual(given_drafts(self.run,'Strategy_Manager_1'),context['role_files'])

    def test_the_manager_task_points_at_the_paired_list(self):
        task=self.manager_envelope()['task']
        self.assertIn('assigned_role_files',task)
        self.assertIn('both files of every role',task)

    def test_a_manager_that_reads_what_it_is_shown_is_accepted(self):
        context=self.manager_envelope()['context']
        def reader(store,packet):
            for name in flat(context['assigned_role_files']):store.read(name)
        seen=self.role_call('Strategy Manager','strategy_manager.md',reader)
        self.assertEqual(len(seen['packets']),1)
        reads=json.loads((self.run/'nodes/Strategy_Manager_1/files_read.json').read_text(encoding='utf-8'))['reads']
        self.assertEqual(len({r['file'] for r in reads}),6)

    def test_the_task_names_every_file_the_check_requires(self):
        calc=self.run/'calculated_facts.json';write_json(calc,{'made_up':True})
        for role,file_name,skills,count in (('Investment Advisor','investment_advisor.md',(),4),
                                            ('Strategy Manager','strategy_manager.md',(),6),
                                            ('Verifier','verifier.md',(calc,),9)):
            with self.subTest(role=role):
                seen=self.role_call(role,file_name,lambda store,packet:[store.read(f) for f in store.files],skills)
                packet=seen['packets'][0];required=sorted(seen['store'].files)
                self.assertEqual(len(required),count)
                self.assertIn(f'There are {count} assigned files',packet['task'])
                for name in required:self.assertIn(name,packet['task'])
                self.assertEqual(sorted(item['file'] for item in packet['context']['skill_output_files']),required)
                self.assertIn('Never recompute',packet['task'])

    def test_reading_each_draft_twice_and_no_output_still_stops_the_run(self):
        # The run of 2026-12-07, with made-up files. The check is as strict as it was.
        def drafts_only(store,packet):
            for name in store.files:
                if name.endswith('draft.md'):store.read(name)
        with self.assertRaises(MissingAssignedReads) as stopped:
            self.role_call('Strategy Manager','strategy_manager.md',drafts_only)
        self.assertEqual(stopped.exception.missing,sorted(p['output'] for p in author_files(self.run,'Strategy Manager').values()))

    def test_the_correction_names_the_missing_files_and_the_reads_already_recorded(self):
        packets=[]
        def reader(store,packet):
            packets.append(packet)
            for name in store.files:
                if name.endswith('draft.md') or len(packets)==2:store.read(name)
        seen=self.role_call('Strategy Manager','strategy_manager.md',reader)
        self.assertEqual(len(packets),2)
        correction=packets[1]['task'].split('Your reply is not accepted.')[1]
        missing,recorded=correction.split('These reads are already recorded')
        for pair in author_files(self.run,'Strategy Manager').values():
            self.assertIn(pair['output'],missing);self.assertNotIn(pair['draft'],missing)
            self.assertIn(pair['draft'],recorded);self.assertNotIn(pair['output'],recorded.split('Then return')[0])
        # The correction leads the packet and is part of the role's goal, not only text after the task.
        self.assertEqual(list(packets[1])[0],'read_correction')
        self.assertIn(packets[1]['read_correction'],packets[1]['task'])
        self.assertNotIn('read_correction',packets[0])
        self.assertNotIn('Your reply is not accepted',seen['goals'][0])
        self.assertTrue(seen['goals'][1].endswith(packets[1]['read_correction']))
        self.assertTrue(seen['goals'][1].startswith(seen['goals'][0]))
        for pair in author_files(self.run,'Strategy Manager').values():self.assertIn(pair['output'],seen['goals'][0])
        failures=seen['stub'].save_node.call_args_list
        saved=[c.args[2] for c in failures if c.args[1]=='read_failures']
        self.assertEqual([f['attempt'] for f in saved[-1]],[1])
        self.assertIn('Call the tool once for each of these exact names.',correction)
        self.assertIn('You may read a recorded file again',recorded)

    def test_a_correction_sent_again_after_a_dropped_connection_keeps_its_goal(self):
        # The second call is the correction; its connection drops once, and the call made again is the same call.
        def reader(store,packet):
            for name in store.files:
                if name.endswith('draft.md') or 'read_correction' in packet:store.read(name)
        seen=self.role_call('Strategy Manager','strategy_manager.md',reader,drop_on=2)
        self.assertEqual(len(seen['goals']),3)
        self.assertIn('Your reply is not accepted',seen['goals'][1])
        self.assertEqual(seen['goals'][2],seen['goals'][1])
        self.assertEqual(seen['packets'][2],seen['packets'][1])

    def test_the_first_correction_names_no_recorded_reads_when_nothing_was_read(self):
        store=AssignedFiles(self.run,[self.run/'report.md'],self.run/'reads.json');feedback=[]
        def request(text):
            feedback.append(text)
            if text is not None:store.read('report.md')
            return 'reply'
        self.assertEqual(desk_files.reply_with_required_reads(store,request),'reply')
        self.assertIn('report.md',feedback[1]);self.assertNotIn('already recorded',feedback[1])

    def test_only_the_advisor_is_told_to_put_the_rating_on_a_line_of_its_own(self):
        # A practice run of 2026-12-10 ended its thesis paragraph with "Rating: Hold." The page and the portfolio
        # check read a rating only from a line that opens with "Rating", so both found none.
        asked="Write the rating on a line of its own, exactly as 'Rating: Buy', 'Rating: Hold' or 'Rating: Sell'"
        everything=lambda store,packet:[store.read(f) for f in store.files]
        self.assertIn(asked,self.role_call('Investment Advisor','investment_advisor.md',everything)['packets'][0]['task'])
        for role,file_name in (('Strategy Manager','strategy_manager.md'),('Verifier','verifier.md')):
            with self.subTest(role=role):
                self.assertNotIn('Rating:',self.role_call(role,file_name,everything)['packets'][0]['task'])

    def test_one_table_names_the_readers(self):
        self.assertEqual(READS,{'Investment Advisor':AUTHORS[:2],'Strategy Manager':AUTHORS,'Verifier':AUTHORS})


if __name__=='__main__':unittest.main()
