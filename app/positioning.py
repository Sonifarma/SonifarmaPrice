"""Relatorio de posicionamento: nosso preco x ultimo preco online dos concorrentes.
Somente leitura; nao recomenda nem altera precos no Alpha7."""
import csv
import io
import logging
import os
from fastapi import APIRouter,HTTPException,Query
from fastapi.responses import Response
from app.price_history import latest_by_ean
from app.product_review import number
from app.online_prices import SOURCES

log=logging.getLogger(__name__)
TOLERANCE=2.0
ERP_SQL='''SELECT e.codigobarras AS ean,p.codigo,p.descricao,p.status,e.precovenda AS preco,c.custo
FROM embalagem e JOIN produto p ON p.id=e.produtoid
LEFT JOIN LATERAL (SELECT cp.custo FROM custoproduto cp WHERE cp.produtoid=p.id AND cp.unidadenegocioid=%s ORDER BY cp.id DESC LIMIT 1) c ON TRUE
WHERE e.codigobarras = ANY(%s)
ORDER BY e.codigobarras,(p.status='A') DESC,e.id'''
COLUMNS=[('ean','EAN'),('codigo','Codigo Alpha7'),('descricao','Descricao'),('nosso_preco','Nosso preco'),('custo','Custo'),
 ('margem_atual','Margem atual %'),('menor_concorrente','Menor preco online'),('fonte_menor','Rede do menor preco'),
 ('media_concorrentes','Media online'),('concorrentes','Ofertas consideradas'),('diferenca_pct','Diferenca para o menor %'),
 ('margem_no_menor','Margem se igualar o menor %'),('situacao','Situacao'),('ultima_coleta','Ultima coleta')]


def erp_products(db_factory,demo_loader,mode_getter,eans):
 eans=sorted(set(eans))
 if not eans:return {}
 if mode_getter()=='demo':rows=[r for r in demo_loader() if str(r.get('ean')) in eans]
 else:
  rows=[]
  with db_factory() as conn:
   with conn.cursor() as cur:
    for start in range(0,len(eans),500):
     cur.execute(ERP_SQL,(int(os.getenv('A7_UNIT','1')),eans[start:start+500]))
     names=[d[0] for d in cur.description];rows.extend(dict(zip(names,row)) for row in cur.fetchall())
 # EAN repetido em mais de uma embalagem: vale a primeira ativa.
 found={}
 for r in rows:
  current=found.get(str(r['ean']))
  if current is None or (current.get('status')!='A' and r.get('status')=='A'):found[str(r['ean'])]=r
 return found


def pct(value):return round(float(value),1) if value is not None else None


def build(offers_by_ean,erp):
 result=[]
 for ean,offers in offers_by_ean.items():
  prices=[o['preco'] for o in offers]
  lowest=min(offers,key=lambda o:o['preco'])
  product=erp.get(ean) or {}
  price,cost=number(product.get('preco')),number(product.get('custo'))
  price=price if price and price>0 else None;cost=cost if cost and cost>0 else None
  low=number(lowest['preco'])
  diff=(price-low)/low*100 if price and low else None
  if not product:situation='Sem cadastro no Alpha7'
  elif price is None:situation='Conferir nosso preco'
  elif diff>TOLERANCE:situation='Acima do menor'
  elif diff< -TOLERANCE:situation='Abaixo do menor'
  else:situation='Alinhado'
  result.append({'ean':ean,'codigo':product.get('codigo'),'descricao':product.get('descricao') or lowest.get('produto'),
   'nosso_preco':float(price) if price else None,'custo':float(cost) if cost else None,
   'margem_atual':pct((price-cost)/price*100) if price and cost else None,
   'menor_concorrente':float(low),'fonte_menor':SOURCES.get(lowest['fonte'],{}).get('nome',lowest['fonte'])+(' - '+lowest['vendedor'] if lowest.get('vendedor') and lowest['fonte']=='raia' else ''),
   'media_concorrentes':round(sum(prices)/len(prices),2),'concorrentes':len(offers),'diferenca_pct':pct(diff),
   'margem_no_menor':pct((low-cost)/low*100) if cost and low else None,'situacao':situation,
   'ultima_coleta':max(o['coletado_em'] for o in offers)})
 order={'Acima do menor':0,'Conferir nosso preco':1,'Alinhado':2,'Abaixo do menor':3,'Sem cadastro no Alpha7':4}
 return sorted(result,key=lambda r:(order[r['situacao']],-(r['diferenca_pct'] or 0),r['descricao'] or ''))


def safe_cell(value):
 if value is None:return ''
 if isinstance(value,float):return ('%.2f'%value).replace('.',',')
 text=str(value)
 # Impede formulas ao abrir no Excel.
 return "'"+text if text[:1] in ('=','+','-','@','\t','\r') else text


def to_csv(rows):
 out=io.StringIO();writer=csv.writer(out,delimiter=';',lineterminator='\r\n')
 writer.writerow([label for _,label in COLUMNS])
 for row in rows:writer.writerow([safe_cell(row.get(key)) for key,_ in COLUMNS])
 return '\ufeff'+out.getvalue()


def make_router(db_factory,demo_loader,mode_getter,path):
 router=APIRouter(prefix='/api/posicionamento',tags=['Posicionamento de precos'])
 def report(dias):
  offers=latest_by_ean(path(),dias)
  try:erp=erp_products(db_factory,demo_loader,mode_getter,offers.keys())
  except Exception as exc:
   log.exception('Falha ao consultar precos e custos no Alpha7 para o posicionamento')
   raise HTTPException(503,'Nao foi possivel consultar nossos precos e custos no Alpha7. Detalhes no log do servidor.') from exc
  return build(offers,erp)
 @router.get('')
 def get_report(dias:int=Query(30,ge=1,le=365)):
  rows=report(dias)
  return {'dias':dias,'itens':rows,'tolerancia_pct':TOLERANCE,
   'criterio':'Ultimo preco online de cada rede/vendedor coletado nos ultimos '+str(dias)+' dias, comparado ao nosso preco de venda e custo atuais no Alpha7. Diferenca de ate 2% e considerada alinhada.',
   'aviso':'Precos dos sites das redes; o valor na filial fisica nao foi confirmado. Relatorio de apoio: nenhum preco e alterado no Alpha7.'}
 @router.get('.csv')
 def get_csv(dias:int=Query(30,ge=1,le=365)):
  return Response(to_csv(report(dias)),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename="SonifarmaPrice_posicionamento.csv"'})
 return router
