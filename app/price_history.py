"""Historico de precos online: cada coleta nova e gravada, sem apagar as anteriores."""
from contextlib import closing,contextmanager
from datetime import datetime,timedelta,timezone
import math
import re
import sqlite3
from fastapi import APIRouter,HTTPException,Query


@contextmanager
def database(path):
 path.parent.mkdir(parents=True,exist_ok=True)
 with closing(sqlite3.connect(path,timeout=10)) as con:
  con.row_factory=sqlite3.Row
  con.execute('''CREATE TABLE IF NOT EXISTS precos_historico(
   id INTEGER PRIMARY KEY,fonte TEXT NOT NULL,ean TEXT NOT NULL,vendedor TEXT NOT NULL DEFAULT '',
   produto TEXT NOT NULL DEFAULT '',preco REAL NOT NULL,preco_regular REAL,tipo_preco TEXT,url TEXT,
   coletado_em TEXT NOT NULL,registrado_em TEXT NOT NULL,
   UNIQUE(fonte,ean,vendedor,coletado_em))''')
  con.execute('CREATE INDEX IF NOT EXISTS precos_historico_ean ON precos_historico(ean,coletado_em)')
  with con:yield con


def valid_price(value):
 return isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value) and 0<value<100000


def record(path,fonte,offers,coletado_em=None):
 """Grava ofertas com EAN e preco validos. A mesma coleta nao e duplicada."""
 rows=[]
 registered=datetime.now(timezone.utc).isoformat()
 for offer in offers or []:
  if not isinstance(offer,dict):continue
  ean=str(offer.get('ean') or '')
  if not re.fullmatch(r'[0-9]{8,14}',ean) or not valid_price(offer.get('preco')):continue
  regular=offer.get('preco_regular')
  rows.append((fonte,ean,str(offer.get('vendedor') or '')[:100],str(offer.get('produto') or '')[:300],round(float(offer['preco']),2),
   round(float(regular),2) if valid_price(regular) else None,str(offer.get('tipo_preco') or '')[:20] or None,str(offer.get('url') or '')[:2048] or None,
   str(offer.get('coletado_em') or coletado_em or registered),registered))
 if not rows:return 0
 with database(path) as con:
  before=con.total_changes
  con.executemany('INSERT OR IGNORE INTO precos_historico(fonte,ean,vendedor,produto,preco,preco_regular,tipo_preco,url,coletado_em,registrado_em) VALUES(?,?,?,?,?,?,?,?,?,?)',rows)
  return con.total_changes-before


def history(path,ean,days=90,now=None):
 since=((now or datetime.now(timezone.utc))-timedelta(days=days)).isoformat()
 with database(path) as con:
  rows=[dict(r) for r in con.execute('SELECT fonte,vendedor,produto,preco,preco_regular,tipo_preco,url,coletado_em FROM precos_historico WHERE ean=? AND coletado_em>=? ORDER BY coletado_em,fonte,vendedor',(ean,since))]
 summary={}
 for row in rows:
  key=(row['fonte'],row['vendedor'])
  item=summary.setdefault(key,{'fonte':row['fonte'],'vendedor':row['vendedor'],'coletas':0,'mudancas':0,'menor':row['preco'],'maior':row['preco'],
   'primeiro':row['preco'],'primeira_coleta':row['coletado_em'],'atual':row['preco'],'ultima_coleta':row['coletado_em'],'url':row['url']})
  if item['coletas'] and row['preco']!=item['atual']:item['mudancas']+=1
  item['coletas']+=1;item['menor']=min(item['menor'],row['preco']);item['maior']=max(item['maior'],row['preco'])
  item['atual']=row['preco'];item['ultima_coleta']=row['coletado_em'];item['url']=row['url'] or item['url']
 for item in summary.values():
  item['variacao_pct']=round((item['atual']-item['primeiro'])/item['primeiro']*100,1) if item['primeiro'] else None
 return {'ean':ean,'dias':days,'coletas':rows[-500:],'resumo':sorted(summary.values(),key=lambda r:(r['atual'],r['fonte'])),
  'aviso':'Precos dos sites das redes em cada coleta; o valor na filial fisica nao foi confirmado.'}


def latest_by_ean(path,days=30,now=None):
 """Ultimo preco de cada fonte/vendedor por EAN no periodo."""
 since=((now or datetime.now(timezone.utc))-timedelta(days=days)).isoformat()
 with database(path) as con:
  rows=con.execute('''SELECT h.ean,h.fonte,h.vendedor,h.produto,h.preco,h.coletado_em,h.url FROM precos_historico h
   JOIN (SELECT fonte,ean,vendedor,MAX(coletado_em) AS ultima FROM precos_historico WHERE coletado_em>=? GROUP BY fonte,ean,vendedor) u
   ON u.fonte=h.fonte AND u.ean=h.ean AND u.vendedor=h.vendedor AND u.ultima=h.coletado_em ORDER BY h.ean,h.preco''',(since,)).fetchall()
 result={}
 for row in rows:result.setdefault(row['ean'],[]).append(dict(row))
 return result


def known_products(path,days=60,now=None):
 """EANs com coleta online recente e a ultima descricao vista, para a coleta agendada."""
 since=((now or datetime.now(timezone.utc))-timedelta(days=days)).isoformat()
 with database(path) as con:
  rows=con.execute('SELECT ean,produto FROM precos_historico WHERE coletado_em>=? ORDER BY coletado_em',(since,)).fetchall()
 found={}
 for row in rows:found[row['ean']]=row['produto'] or found.get(row['ean'],'')
 return found


def make_router(path):
 router=APIRouter(prefix='/api/mercado/online',tags=['Historico de precos online'])
 @router.get('/historico')
 def get_history(ean:str=Query(...,pattern=r'^[0-9]{8,14}$'),dias:int=Query(90,ge=1,le=730)):
  from app.online_prices import SOURCES
  data=history(path(),ean,dias)
  for item in data['resumo']:item['rede']=SOURCES.get(item['fonte'],{}).get('nome',item['fonte'])
  return data
 return router
