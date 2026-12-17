import unittest
from app import todo_dia as todo
from app.product_search import profile,compare

DESCRIPTION='EMULSAO SCOTT 400ML TRADICIONAL'
TITLE='EMULSAO SCOTT LIQ 400ML SB REGULAR'
URL='https://www.drogariatododia.com/emulsao-scott-liq-400ml-sb-regular-p1-p2'

class ScottSearchTests(unittest.TestCase):
 def test_regular_flavor_matches_traditional_description(self):
  wanted=profile(DESCRIPTION)
  match=compare(wanted,TITLE,'SCOTT')
  self.assertIsNotNone(match)
  self.assertIn('Volume confere',match['conferencias'])
  self.assertIn('Versao Tradicional confere pelo nome equivalente',match['conferencias'])
  self.assertIsNotNone(compare(wanted,'Emulsao Scott Tradicional 400ml'))
  self.assertIsNotNone(compare(wanted,'Emulsao Scott Sabor Original 400ml'))
 def test_other_flavors_and_volumes_are_rejected(self):
  wanted=profile(DESCRIPTION)
  for title in ['EMULSAO SCOTT LIQ 400ML SB LARANJA','EMULSAO SCOTT LIQ 400ML SB MORANGO','EMULSAO SCOTT LIQ 200ML SB REGULAR']:
   self.assertIsNone(compare(wanted,title,'SCOTT'),title)
 def test_sitemap_ranking_finds_regular_page(self):
  wanted=profile(DESCRIPTION)
  rows=[dict(url=URL,titulo=TITLE,slug='emulsao scott liq 400ml sb regular'),
        dict(url=URL+'x',titulo='EMULSAO SCOTT LIQ 400ML SB LARANJA',slug='emulsao scott liq 400ml sb laranja')]
  self.assertEqual(todo.rank_urls(rows,wanted),[URL])
 def test_flavor_abbreviation_is_not_required_word(self):
  wanted=profile('EMULSAO SCOTT SB LARANJA 400ML')
  self.assertEqual(wanted['principais'],['EMULSAO','SCOTT','LARANJA'])
  self.assertIsNotNone(compare(wanted,'Emulsao Scott Laranja 400ml'))

if __name__=='__main__':unittest.main()
