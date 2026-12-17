"""Log em arquivo rotativo na pasta logs (5 arquivos de 2 MB): price.log do painel, coleta.log da coleta agendada."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

BASE=Path(__file__).resolve().parent.parent
FORMAT='%(asctime)s %(levelname)s %(name)s: %(message)s'


def setup(folder=None,filename='price.log'):
 folder=Path(folder) if folder else BASE/'logs'
 root=logging.getLogger()
 if any(getattr(h,'price_log',False) for h in root.handlers):return
 try:
  folder.mkdir(parents=True,exist_ok=True)
  handler=RotatingFileHandler(folder/filename,maxBytes=2_000_000,backupCount=4,encoding='utf-8')
 except OSError:
  logging.getLogger(__name__).warning('Nao foi possivel abrir a pasta de log %s; usando somente o terminal.',folder)
  return
 handler.price_log=True
 handler.setFormatter(logging.Formatter(FORMAT))
 handler.setLevel(logging.INFO)
 root.addHandler(handler)
 if root.level>logging.INFO or root.level==logging.NOTSET:root.setLevel(logging.INFO)
