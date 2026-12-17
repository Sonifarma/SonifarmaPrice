import json,tempfile,unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import patch
from app import price_history,positioning,online_prices,coleta_agendada,main

EAN='7891317048297'

def offer(price,when,seller='DROGAL',ean=EAN):
 return {'ean':ean,'produto':'QUELATUS MULHER 60 CPR','preco':price,'preco_regular':price+5,'tipo_preco':'normal','vendedor':seller,'url':'https://www.drogal.com.br/x/p','coletado_em':when}

class HistoryTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'mercado.sqlite3'
 def tearDown(self):self.tmp.cleanup()
 def test_each_collection_is_kept_and_summarized(self):
  now=datetime.now(timezone.utc)
  t1,t2,t3=[(now-timedelta(days=d)).isoformat() for d in (10,5,1)]
  self.assertEqual(price_history.record(self.path,'drogal',[offer(100,t1)]),1)
  self.assertEqual(price_history.record(self.path,'drogal',[offer(100,t1)]),0) # mesma coleta nao duplica
  price_history.record(self.path,'drogal',[offer(90,t2),dict(offer(1,t2),preco='x'),{'ean':'abc','preco':5}])
  price_history.record(self.path,'drogal',[offer(95,t3)])
  data=price_history.history(self.path,EAN,30)
  self.assertEqual([r['preco'] for r in data['coletas']],[100,90,95])
  item=data['resumo'][0]
  self.assertEqual((item['coletas'],item['mudancas'],item['menor'],item['maior'],item['atual']),(3,2,90,100,95))
  self.assertEqual(item['variacao_pct'],-5.0)
  self.assertEqual(len(price_history.history(self.path,EAN,3)['coletas']),1)
 def test_online_query_records_history(self):
  with patch.object(online_prices,'catalog',side_effect=[[offer(50,None)],[offer(45,None)]]):
   online_prices.query_source(self.path,'drogal',EAN,force=True)
   online_prices.query_source(self.path,'drogal',EAN,force=True)
  self.assertEqual([r['preco'] for r in price_history.history(self.path,EAN)['coletas']],[50,45])
 def test_history_failure_never_breaks_query(self):
  with patch.object(online_prices,'catalog',return_value=[offer(50,None)]),patch.object(price_history,'record',side_effect=OSError('disco')):
   result=online_prices.query_source(self.path,'drogal',EAN,force=True)
  self.assertEqual(result['estado'],'consultado')
 def test_history_endpoint_validates_ean(self):
  from fastapi.testclient import TestClient
  with patch.object(main,'LOCAL_DB',self.path):
   client=TestClient(main.app)
   self.assertEqual(client.get('/api/mercado/online/historico?ean=abc').status_code,422)
   self.assertEqual(client.get('/api/mercado/online/historico?ean='+EAN).json()['coletas'],[])

class PositioningTests(unittest.TestCase):
 def test_report_compares_our_price_and_margin_with_lowest(self):
  now=datetime.now(timezone.utc).isoformat()
  offers={EAN:[dict(offer(100,now),fonte='drogal'),dict(offer(120,now,'DROGARIA SAO PAULO'),fonte='dsp')],
   '7890000000001':[dict(offer(10,now,ean='7890000000001'),fonte='drogal')],
   '7890000000002':[dict(offer(10,now,ean='7890000000002'),fonte='drogal')]}
  erp={EAN:{'ean':EAN,'codigo':'25805','descricao':'QUELATUS','preco':'131.79','custo':'60'},
   '7890000000002':{'ean':'7890000000002','codigo':'1','descricao':'=HYPERLINK("x")','preco':'10.1','custo':None}}
  rows=positioning.build(offers,erp)
  first=rows[0]
  self.assertEqual((first['ean'],first['situacao'],first['menor_concorrente'],first['fonte_menor']),(EAN,'Acima do menor',100.0,'Drogal'))
  self.assertEqual((first['diferenca_pct'],first['margem_atual'],first['margem_no_menor'],first['media_concorrentes']),(31.8,54.5,40.0,110.0))
  by=dict((r['ean'],r) for r in rows)
  self.assertEqual(by['7890000000001']['situacao'],'Sem cadastro no Alpha7')
  self.assertEqual(by['7890000000002']['situacao'],'Alinhado');self.assertIsNone(by['7890000000002']['margem_atual'])
  text=positioning.to_csv(rows)
  self.assertTrue(text.startswith('\ufeffEAN;'));self.assertIn('131,79',text);self.assertIn("'=HYPERLINK",text)
 def test_endpoint_uses_history_and_demo_catalog(self):
  from fastapi.testclient import TestClient
  with tempfile.TemporaryDirectory() as tmp,patch.object(main,'LOCAL_DB',Path(tmp)/'m.sqlite3'),patch.object(main,'mode',return_value='demo'):
   price_history.record(main.LOCAL_DB,'drogal',[offer(120,datetime.now(timezone.utc).isoformat())])
   client=TestClient(main.app)
   data=client.get('/api/posicionamento?dias=30').json()
   self.assertEqual(data['itens'][0]['codigo'],'25805');self.assertEqual(data['itens'][0]['situacao'],'Acima do menor')
   csv_response=client.get('/api/posicionamento.csv')
   self.assertEqual(csv_response.status_code,200);self.assertIn('attachment',csv_response.headers['content-disposition'])

class ScheduledCollectionTests(unittest.TestCase):
 def test_collects_known_and_monitored_products_only_from_sources_in_radius(self):
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'mercado.sqlite3';monitor=Path(tmp)/'produtos_monitorados.csv'
   monitor.write_text('ean;descricao\n7890000000009;PRODUTO NOVO\ninvalido;X\n',encoding='utf-8')
   price_history.record(path,'drogal',[offer(50,datetime.now(timezone.utc).isoformat())])
   center={'latitude':0,'longitude':0,'versao':1}
   stores=[{'id':1,'nome':'DROGAL','cnpj':None,'site':None}]
   calls=[]
   def fake_query(p,key,ean,description,force=False):
    calls.append((key,ean,description,force));return {'ofertas':[{'preco':1}] if ean==EAN else [],'estado':'consultado'}
   with patch.object(coleta_agendada,'MONITORED',monitor),patch.object(coleta_agendada,'get_center',return_value=center),\
        patch.object(coleta_agendada,'within_radius',return_value=stores),patch.object(online_prices,'query_source',side_effect=fake_query):
    summary=coleta_agendada.run(path,radius=2,progress=lambda text:None)
  self.assertEqual(summary['fontes'],['drogal'])
  self.assertEqual(sorted(c[1] for c in calls),sorted([EAN,'7890000000009']))
  self.assertTrue(all(c[3] for c in calls))
  self.assertEqual((summary['consultas'],summary['com_preco']),(2,1))
 def test_monitored_file_accepts_comma(self):
  with tempfile.TemporaryDirectory() as tmp:
   f=Path(tmp)/'m.csv';f.write_text('EAN,Descricao\n7891317048297,QUELATUS\n',encoding='utf-8')
   self.assertEqual(coleta_agendada.monitored(f),{EAN:'QUELATUS'})
 def test_task_runs_module_file_with_venv_python(self):
  command=coleta_agendada.task_command(2.0)
  self.assertIn('coleta_agendada.py',command);self.assertIn('executar --raio 2.0',command)
