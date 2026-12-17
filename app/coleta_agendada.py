"""Coleta agendada de precos online dos produtos acompanhados.

Uso (na pasta C:\\SonifarmaPrice, com o Python do .venv):
  python -m app.coleta_agendada executar [--raio 2] [--limite 300]
  python -m app.coleta_agendada agendar --hora 06:00 [--raio 2]
  python -m app.coleta_agendada status
  python -m app.coleta_agendada remover

Produtos coletados: todo EAN ja consultado online nos ultimos 60 dias e os listados em
data\\produtos_monitorados.csv (colunas ean;descricao). Somente leitura de sites publicos;
nada e alterado no Alpha7.
"""
import argparse
import csv
import json
import logging
import math
from pathlib import Path
import re
import subprocess
import sys
import time

if __package__ in (None,''):sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from dotenv import load_dotenv

BASE=Path(__file__).resolve().parent.parent
load_dotenv(BASE/'.env')
from app import logs,price_history,online_prices
from app.competitors import within_radius
from app.search_center import get_center

LOCAL_DB=BASE/'data'/'mercado.sqlite3'
MONITORED=BASE/'data'/'produtos_monitorados.csv'
TASK='SonifarmaPrice_ColetaPrecos'
log=logging.getLogger('app.coleta_agendada')


def km(lat1,lon1,lat2,lon2):
 # Mesma distancia em linha reta do painel (app.main.km), sem carregar o servidor.
 r=6371.0088;a1,a2=math.radians(lat1),math.radians(lat2);dl=math.radians(lat2-lat1);do=math.radians(lon2-lon1)
 return 2*r*math.asin(min(1,math.sqrt(math.sin(dl/2)**2+math.cos(a1)*math.cos(a2)*math.sin(do/2)**2)))


def monitored(path=None):
 path=path or MONITORED
 if not path.is_file():return {}
 result={}
 with path.open(encoding='utf-8-sig',newline='') as f:
  sample=f.read(2048);f.seek(0)
  delimiter=';' if sample.count(';')>=sample.count(',') else ','
  for row in csv.DictReader(f,delimiter=delimiter):
   row={str(k).strip().lower():str(v or '').strip() for k,v in row.items() if k}
   ean=re.sub(r'\D','',row.get('ean',''))
   if re.fullmatch(r'[0-9]{8,14}',ean):result[ean]=row.get('descricao','')
 return result


def cached_products(path):
 found={}
 if not path.is_file():return found
 with online_prices.database(path) as con:
  for row in con.execute('SELECT ean,ofertas FROM catalogos_online'):
   try:offers=json.loads(row['ofertas'])
   except ValueError:offers=[]
   if re.fullmatch(r'[0-9]{8,14}',str(row['ean'] or '')):found.setdefault(row['ean'],next((o.get('produto','') for o in offers if isinstance(o,dict)),''))
 return found


def products(path,limit):
 items={**cached_products(path),**price_history.known_products(path)}
 for ean,description in monitored().items():items[ean]=description or items.get(ean,'')
 return list(items.items())[:limit]


def run(path=LOCAL_DB,radius=2.0,limit=300,distance=None,progress=print):
 distance=distance or km
 center=get_center(path)
 if center is None:raise SystemExit('Cadastre o centro da pesquisa no painel antes da coleta agendada.')
 stores=within_radius(path,center,radius,distance)
 sources=[key for key,source in online_prices.SOURCES.items() if any(online_prices.matches(store,source) for store in stores)]
 items=products(path,limit)
 summary={'produtos':len(items),'fontes':sources,'consultas':0,'com_preco':0,'falhas':0,'inicio':time.strftime('%Y-%m-%d %H:%M:%S')}
 if not sources:
  progress('Nenhuma rede integrada com loja no raio de '+str(radius)+' km. Nada a coletar.');return summary
 progress(f'Coletando {len(items)} produto(s) em {len(sources)} rede(s): '+', '.join(online_prices.SOURCES[s]['nome'] for s in sources))
 for number,(ean,description) in enumerate(items,1):
  for key in sources:
   summary['consultas']+=1
   try:result=online_prices.query_source(path,key,ean,description or '',force=True)
   except Exception as exc:
    summary['falhas']+=1;log.warning('Coleta %s EAN %s falhou (%s: %s)',key,ean,type(exc).__name__,str(exc)[:200]);continue
   if result.get('estado')=='indisponivel':summary['falhas']+=1
   elif result.get('ofertas'):summary['com_preco']+=1
  if number%10==0 or number==len(items):progress(f'{number}/{len(items)} produtos processados')
 summary['fim']=time.strftime('%Y-%m-%d %H:%M:%S')
 log.info('Coleta agendada concluida: %s',summary)
 progress('Concluido: {consultas} consultas, {com_preco} com preco, {falhas} falhas.'.format(**summary))
 return summary


def task_command(radius):
 python=Path(sys.executable)
 return f'"{python}" "{BASE / "app" / "coleta_agendada.py"}" executar --raio {radius}'


def schedule(hour,radius):
 if not re.fullmatch(r'([01][0-9]|2[0-3]):[0-5][0-9]',hour):raise SystemExit('Hora invalida. Use HH:MM, por exemplo 06:00.')
 if sys.platform!='win32':raise SystemExit('Agendamento disponivel somente no Windows (Agendador de Tarefas).')
 command=['schtasks','/Create','/TN',TASK,'/SC','DAILY','/ST',hour,'/TR',task_command(radius),'/F']
 return subprocess.run(command).returncode


def remove():
 if sys.platform!='win32':raise SystemExit('Agendamento disponivel somente no Windows.')
 return subprocess.run(['schtasks','/Delete','/TN',TASK,'/F']).returncode


def status():
 if sys.platform!='win32':raise SystemExit('Agendamento disponivel somente no Windows.')
 return subprocess.run(['schtasks','/Query','/TN',TASK,'/V','/FO','LIST']).returncode


def main(argv=None):
 parser=argparse.ArgumentParser(description='Coleta agendada de precos online (somente leitura).')
 sub=parser.add_subparsers(dest='acao',required=True)
 run_parser=sub.add_parser('executar');run_parser.add_argument('--raio',type=float,default=2.0);run_parser.add_argument('--limite',type=int,default=300)
 plan=sub.add_parser('agendar');plan.add_argument('--hora',default='06:00');plan.add_argument('--raio',type=float,default=2.0)
 sub.add_parser('status');sub.add_parser('remover')
 args=parser.parse_args(argv)
 if args.acao=='executar':
  if not .5<=args.raio<=50:raise SystemExit('Raio deve ficar entre 0,5 e 50 km.')
  logs.setup(filename='coleta.log');run(radius=args.raio,limit=max(1,min(args.limite,2000)));return 0
 if args.acao=='agendar':return schedule(args.hora,args.raio)
 if args.acao=='remover':return remove()
 return status()


if __name__=='__main__':sys.exit(main())
