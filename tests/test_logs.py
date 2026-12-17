import logging,tempfile,unittest
from pathlib import Path
from app import logs

class LogTests(unittest.TestCase):
 def test_setup_writes_rotating_file_once(self):
  root=logging.getLogger();before=list(root.handlers)
  try:
   with tempfile.TemporaryDirectory() as tmp:
    logs.setup(tmp);logs.setup(tmp)
    handlers=[h for h in root.handlers if getattr(h,'price_log',False)]
    self.assertEqual(len(handlers),1)
    logging.getLogger('app.teste').warning('mensagem de teste')
    handlers[0].flush()
    self.assertIn('mensagem de teste',(Path(tmp)/'price.log').read_text(encoding='utf-8'))
    for h in handlers:root.removeHandler(h);h.close()
  finally:root.handlers=before
