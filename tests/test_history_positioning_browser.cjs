const assert=require('node:assert/strict');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
// Roda depois do teste da fila (centro cadastrado). Usa o servidor de teste real: a consulta online
// ficticia grava o historico e o relatorio usa os produtos de demonstracao.
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE||'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
 try{
  const page=await browser.newPage({viewport:{width:1366,height:900}}),errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(process.env.TEST_URL||'http://127.0.0.1:18770');await page.locator('#shown').filter({hasText:'100'}).waitFor();
  await page.locator('[data-tab=mercado]').click();
  await page.locator('#eanmerc').fill('duto A');
  await page.locator('#market-suggestions .product-option').filter({hasText:'Produto A'}).first().click();
  await page.locator('#selected-product').click();
  await page.locator('#detail-history-rows tr').filter({hasText:'Drogal'}).waitFor({timeout:30000});
  const row=page.locator('#detail-history-rows tr').filter({hasText:'Drogal'}).first();
  assert.match(await row.innerText(),/12,34/);assert.match(await row.innerText(),/0 em [0-9]+ coletas/);
  assert.equal(await row.locator('a').getAttribute('rel'),'noopener noreferrer');
  await page.locator('#detail-history-days').selectOption('30');
  await page.locator('#detail-history-rows tr').filter({hasText:'Drogal'}).waitFor();
  await page.locator('#detail-close').click();
  await page.locator('#positioning-days').fill('15');
  assert.equal(await page.locator('#positioning-csv').getAttribute('href'),'/api/posicionamento.csv?dias=15');
  await page.locator('#positioning-load').click();
  await page.locator('#positioning-message').filter({hasText:'15 dias'}).waitFor({state:'attached'});
  const report=page.locator('#positioning-rows tr').filter({hasText:'Produto A'}).first();
  await report.waitFor();
  assert.match(await report.innerText(),/12,34/);
  await page.route('**/api/posicionamento?*',r=>r.fulfill({status:503,json:{detail:'Alpha7 indisponivel no teste'}}));
  await page.locator('#positioning-load').click();
  await page.locator('#positioning-message').filter({hasText:'Alpha7 indisponivel'}).waitFor({state:'attached'});
  assert.equal(await page.locator('#positioning-load').isDisabled(),false);
  await page.setViewportSize({width:390,height:844});
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1),'sem rolagem horizontal no celular');
  assert.deepEqual(errors,[]);
  console.log('Historico e posicionamento OK: coleta gravada, periodo, link seguro, CSV, relatorio, erro e mobile.');
 } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
