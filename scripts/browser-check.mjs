import { chromium } from '../frontend/node_modules/playwright-core/index.mjs'
import { readFile,writeFile } from 'node:fs/promises'
const attached=process.argv.includes('--cdp')
const browser=attached?await chromium.connectOverCDP('http://127.0.0.1:9223'):await chromium.launch({executablePath:'/usr/bin/google-chrome-stable',headless:true,args:['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']})
const page=await browser.newPage({viewport:{width:1512,height:982}})
const pendingReview=page.locator('dialog[open] button[aria-label="Review later"]')
await page.addLocatorHandler(pendingReview,async()=>{
 // The next pending review can replace this dialog without a hidden frame.
 for(let i=0;i<32&&await pendingReview.isVisible();i++){await pendingReview.click();await page.waitForTimeout(50)}
},{noWaitAfter:true})
const errors=[]
const consoleMessages=[]
async function deferReviews(target){if(target===page)return;for(let i=0;i<32;i++){await target.waitForTimeout(100);const close=target.locator('dialog[open] button[aria-label="Review later"]');if(await close.count())await close.click();else break}}
page.on('pageerror',e=>errors.push(e.message))
page.on('console',message=>{
 if(!['warning','error'].includes(message.type()))return
 const entry={level:message.type(),text:message.text(),url:message.location().url}
 consoleMessages.push(entry)
 if(entry.level==='error'&&!/\/api\/(auth\/session|chat)$/.test(entry.url))errors.push(entry.text)
})
try{
 await page.addInitScript(()=>localStorage.setItem('jarvis.preferences.v3',JSON.stringify({autoSpeak:false,voice:true,startupSound:false})))
 await page.goto('http://127.0.0.1:8787')
 await page.getByLabel('Local pairing token').fill((await readFile('.runtime/login.token','utf8')).trim())
 await page.getByRole('button',{name:'Connect local session'}).click()
 await page.getByTestId('core-stage').waitFor()
 if(!page.url().startsWith('http://127.0.0.1:8787/')||!(await page.title()).includes('J.A.R.V.I.S.')||
    await page.locator('vite-error-overlay').count())throw new Error('Wrong page or Vite error overlay')
 await deferReviews(page)
 await page.waitForTimeout(2500)
 const canvas=await page.locator('canvas').count()
 const coreNameVisible=await page.locator('.core-center').isVisible()
 const resourceSample=await page.evaluate(async()=>{const data=await (await fetch('/api/telemetry')).json();return {backend_rss:data.backend_rss,unavailable:data.unavailable,sampled_at:data.sampled_at,cpu_temperature:data.cpu_temperature,cpu_temperature_source:data.cpu_temperature_source}})
 const cpuTemperatureText=await page.getByText('CPU TEMP',{exact:true}).locator('..').innerText()
 await page.screenshot({path:'/tmp/jarvis-desktop.png',fullPage:true})
 const fallback=await browser.newPage()
 await fallback.addInitScript(()=>{const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(name,...args){return name==='webgl2'?null:original.call(this,name,...args)}})
 await fallback.goto('http://127.0.0.1:8787')
 await fallback.getByLabel('Local pairing token',{exact:true}).fill((await readFile('.runtime/login.token','utf8')).trim())
 await fallback.getByRole('button',{name:'Connect local session'}).click()
 await fallback.locator('.core-fallback').waitFor()
 await deferReviews(fallback)
 const simulatedWebGLFallback=await fallback.locator('.core-fallback').isVisible()
 await fallback.close()
 const liveAgent=!process.argv.includes('--expect-agent-error')
 const states=[]
 page.on('response',async response=>{if(response.url().endsWith('/api/chat')){try{const body=await response.text();for(const line of body.split('\n'))if(line.startsWith('data: ')){const event=JSON.parse(line.slice(6));if(['state','tool','done','error'].includes(event.type))states.push(event)}}catch{}}})
 await page.getByRole('textbox',{name:'Your instruction',exact:true}).fill(liveAgent?'Jarvis, good evening. Use your telemetry tool and give me a brief CPU, GPU temperature and battery report.':'Jarvis, are you there?')
 await page.getByRole('button',{name:'Send instruction'}).click()
 let failure=null,agentAnswer=null,historyRestored=false
 if(liveAgent){
  await page.getByRole('button',{name:'Cancel generation'}).waitFor()
  await page.getByRole('button',{name:'Send instruction'}).waitFor({timeout:180000})
  agentAnswer=await page.locator('.message.assistant').last().innerText()
  if(await page.getByRole('alert').count())throw new Error(await page.getByRole('alert').innerText())
  await page.reload()
  await deferReviews(page)
  await page.locator('.message.assistant').last().waitFor()
  historyRestored=(await page.locator('.message.assistant').last().innerText()).includes(agentAnswer.split('\n').find(line=>line.includes('CPU'))||'J.A.R.V.I.S.')
 }else{
  await page.getByRole('alert').waitFor()
  failure=await page.getByRole('alert').innerText()
 }
 await page.getByRole('button',{name:'System',exact:true}).click()
 await page.getByRole('heading',{name:'System & operations'}).waitFor()
 const system=await page.getByText('BACKEND MEMORY',{exact:true}).isVisible()
 // Exercise the controls without opening a real sign-in or modifying saved accounts.
 const accountRequests=[]
 const saved={'openai-codex':false,'openai-api':false,anthropic:false}
 await page.route('**/api/accounts',async route=>{
  if(route.request().method()==='GET')return route.fulfill({json:saved})
  const body=route.request().postDataJSON()
  accountRequests.push(body)
  saved[body.provider]=body.action==='connect'
  await route.fulfill({json:{status:'terminal_opened'}})
 })
 // Never launch the shared installation's updater from automated browser checks.
 const updateRequests=[]
 await page.route('**/api/maintenance/hermes-update',async route=>{
  updateRequests.push([route.request().method(),route.request().postDataJSON()])
  await route.fulfill({json:{status:'terminal_opened'}})
 })
 await page.getByRole('button',{name:'Settings',exact:true}).click()
 const maintenance=page.getByRole('region',{name:/Hermes Agent/i})
 const update=maintenance.getByRole('button',{name:'Update Hermes',exact:true})
 await update.waitFor()
 const updateInView=()=>update.evaluate(el=>{
  const box=el.getBoundingClientRect()
  return box.top>=0&&box.bottom<=innerHeight&&box.left>=0&&box.right<=innerWidth
 })
 if(!await updateInView())throw new Error('Hermes updater is outside initial Settings viewport')
 if(await update.isEnabled()){
  await update.click()
  await maintenance.getByRole('status').filter({hasText:'Type UPDATE'}).waitFor()
  if(JSON.stringify(updateRequests)!==JSON.stringify([['POST',{}]]))throw new Error('Unexpected Hermes maintenance request')
 }else if(!await maintenance.locator('#hermes-update-scope').innerText())throw new Error('Missing updater availability message')
 await page.setViewportSize({width:390,height:844})
 if(!await updateInView())throw new Error('Hermes updater is outside mobile Settings viewport')
 await page.setViewportSize({width:1512,height:982})
 const accounts=page.locator('.provider-accounts')
 for(const [name,provider] of [['OpenAI Codex','openai-codex'],['OpenAI API','openai-api'],['Claude','anthropic']]){
  for(const [label,action] of [['Connect','connect'],['Remove','remove']]){
   await accounts.getByRole('button',{name:label+' '+name,exact:true}).click()
   await accounts.getByRole('status').waitFor()
   if(JSON.stringify(accountRequests.at(-1))!==JSON.stringify({provider,action}))throw new Error('Unexpected provider request')
   await accounts.getByRole('button',{name:'Refresh accounts'}).click()
   await accounts.getByRole('status').waitFor({state:'hidden'})
  }
 }
 // Exercise cloud switching with intercepted catalogs and responses, never a paid API call.
 const cloudRequests=[]
 await page.route('**/api/cloud/**',async route=>{
  if(route.request().url().endsWith('/codex-usage')){
   return route.fulfill({json:{checked:'2026-12-18T00:00:00Z',windows:[{label:'Weekly',used:13,reset:null}]}})
  }
  const body=route.request().postDataJSON()
  if(route.request().url().endsWith('/models')){
   return route.fulfill({json:{models:body.provider==='anthropic'?['claude-opus-5-5','claude-sonnet-5-5','claude-haiku-5-5']:['gpt-6-luna','gpt-5.4-mini']}})
  }
  if(route.request().url().endsWith('/profile')){
   return route.fulfill({json:{review:'fixture-review',content:{'SOUL.md':'Example name','USER.md':'Example preference','MEMORY.md':'Example fact'}}})
  }
  cloudRequests.push(body)
  const events=[{type:'session',session_id:'cloud-fixture'},{type:'preview',text:'Provisional words'},{type:'delta',text:'Simulated cloud reply'},{type:'done'}]
  return route.fulfill({contentType:'text/event-stream',body:events.map(e=>'data: '+JSON.stringify(e)+'\n\n').join('')})
 })
 saved['openai-api']=saved.anthropic=true
 await accounts.getByRole('button',{name:'Refresh accounts'}).click()
 await accounts.getByLabel('Cloud account').selectOption('openai-api')
 await accounts.getByRole('button',{name:'Load models'}).click()
 const modelSelect=accounts.getByLabel('Cloud model')
 await modelSelect.waitFor()
 if(await modelSelect.inputValue()!=='gpt-5.4-mini')throw new Error('Expected mini preselection')
 const consent=accounts.getByRole('checkbox')
 await consent.check()
 await accounts.getByLabel('Cloud account').selectOption('anthropic')
 await accounts.getByRole('button',{name:'Load models'}).click()
 await modelSelect.selectOption('claude-sonnet-5-5')
 const activate=accounts.getByRole('button',{name:'Start cloud chat'})
 if(await activate.isEnabled())throw new Error('Switch retained prior consent')
 await accounts.screenshot({path:'/tmp/jarvis-cloud-desktop.png'})
 await page.setViewportSize({width:390,height:844})
 await accounts.locator('.cloud-picker').evaluate(el=>el.scrollIntoView({block:'center'}))
 await accounts.locator('.cloud-picker').screenshot({path:'/tmp/jarvis-cloud-mobile.png'})
 if(await accounts.evaluate(el=>{
  const box=el.getBoundingClientRect()
  return box.left<0||box.right>innerWidth||[...el.querySelectorAll('*')].some(child=>{
   const r=child.getBoundingClientRect()
   return r.width>0 && (r.left<box.left||r.right>box.right)
  })
 }))throw new Error('Account settings overflow')
 await consent.check()
 await activate.click()
 await page.setViewportSize({width:1512,height:982})
 await page.getByRole('button',{name:'Return to local'}).waitFor()
 if(await page.locator('.message').count())throw new Error('Previous messages visible in cloud chat')
 for(const text of ['Test question','Follow up']){
  await page.getByRole('textbox',{name:'Your instruction',exact:true}).fill(text)
  await page.getByRole('button',{name:'Send instruction'}).click()
  await page.locator('.message.assistant').last().filter({hasText:'Simulated cloud reply'}).waitFor()
 }
 if(await page.getByText('Provisional words',{exact:false}).count())throw new Error('Cloud preview was not replaced')
 if(cloudRequests.length!==2||cloudRequests[0].session_id!==null||cloudRequests[1].session_id!=='cloud-fixture'
    ||cloudRequests.some(req=>req.model!=='claude-sonnet-5-5'||req.provider!=='anthropic'||'history' in req)
    ||await page.evaluate(()=>sessionStorage.getItem('jarvis.session')))throw new Error('Cloud isolation failure')
 await page.getByRole('button',{name:'Return to local'}).click()
 await page.getByRole('group',{name:'Answer mode'}).waitFor()
 if(await page.locator('.message').count())throw new Error('Cloud chat survived return to local')
 const picker=page.getByRole('dialog',{name:'Choose model'})
 const choose=page.getByRole('button',{name:/Choose model,/})
 await choose.click()
 await picker.getByLabel('AI brain model').locator('option').first().waitFor({state:'attached'})
 await picker.screenshot({path:'/tmp/jarvis-local-selector.png'})
 await picker.getByRole('button',{name:'Cloud',exact:true}).click()
 await picker.getByLabel('Cloud account').selectOption('openai-api')
 await picker.getByRole('button',{name:'Load models'}).click()
 await picker.getByLabel('Cloud model').selectOption('gpt-6-luna')
 await picker.getByRole('button',{name:'Review Hermes profile'}).click()
 await picker.getByLabel('Preview USER.md').click()
 await picker.getByText('Example preference').waitFor()
 await picker.getByLabel('Preview USER.md').click()
 await picker.getByLabel('Share USER.md read-only').check()
 await picker.getByLabel(/Send this new chat/).check()
 await picker.getByLabel('Share SOUL.md read-only').check()
 const start=picker.getByRole('button',{name:'Start cloud chat'})
 if(await start.isEnabled())throw new Error('File change retained consent')
 await page.setViewportSize({width:390,height:844})
 if(await picker.evaluate(el=>el.scrollWidth>el.clientWidth))throw new Error('Mobile model picker overflow')
 await picker.screenshot({path:'/tmp/jarvis-cloud-selector.png'})
 await picker.getByLabel(/Send this new chat/).check()
 await start.click()
 await page.setViewportSize({width:1512,height:982})
 await page.getByRole('button',{name:/Choose model, Cloud · gpt-6-luna/}).waitFor()
 const sendQuestion=async text=>{
  await page.getByRole('textbox',{name:'Your instruction',exact:true}).fill(text)
  await page.getByRole('button',{name:'Send instruction'}).click()
 }
 await sendQuestion('whats my codex usage?')
 await page.locator('.message.assistant').last().filter({hasText:'87% left'}).waitFor()
 if(cloudRequests.length!==2)throw new Error('Quota request reached inference')
 await sendQuestion('Profile test')
 await page.locator('.message.assistant').last().filter({hasText:'Simulated cloud reply'}).waitFor()
 if(JSON.stringify(cloudRequests.at(-1).profile)!==JSON.stringify({review:'fixture-review',files:['USER.md','SOUL.md']}))throw new Error('Profile selection mismatch')
 await choose.click()
 await picker.getByRole('button',{name:'Local',exact:true}).click()
 await picker.getByRole('button',{name:'Use this model'}).click()
 await page.getByRole('button',{name:/Choose model, Local/}).waitFor()
 if(await page.locator('.message').count())throw new Error('Chat picker did not start fresh')
 await page.getByRole('button',{name:'Settings',exact:true}).click()
 await page.getByText('Reduce motion',{exact:true}).check()
 await page.getByRole('button',{name:'Command center',exact:true}).click()
 await page.getByText('REDUCED MOTION',{exact:false}).waitFor()
 await page.setViewportSize({width:390,height:844})
 await page.screenshot({path:'/tmp/jarvis-mobile.png',fullPage:true})
 const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth)
 await page.setViewportSize({width:1512,height:982})
 // Simulated permission failure and a synthetic MediaStream test lifecycle only, not hardware STT.
 await page.evaluate(()=>{navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException('Microphone denied for lifecycle test','NotAllowedError')}})
 await page.getByRole('button',{name:'Hold microphone to speak',exact:true}).focus()
 await page.keyboard.down('Space')
 await page.getByRole('alert').filter({hasText:'Microphone denied'}).waitFor()
 await page.keyboard.up('Space')
 const textUsableAfterDenied=await page.getByRole('textbox',{name:'Your instruction',exact:true}).isEnabled()
 await page.getByRole('button',{name:'Dismiss message'}).click()
 await page.evaluate(()=>{navigator.mediaDevices.getUserMedia=async()=>{const context=new AudioContext();const stream=context.createMediaStreamDestination().stream;window.__qaStream=stream;return stream}})
 await page.getByRole('button',{name:'Hold microphone to speak',exact:true}).focus()
 await page.keyboard.down('Space')
 await page.waitForFunction(()=>document.querySelector('.phase-code')?.textContent==='LISTENING')
 await page.getByRole('button',{name:'Lock session',exact:true}).click()
 await page.keyboard.up('Space')
 await page.getByLabel('Local pairing token',{exact:true}).waitFor()
 const captureStopped=await page.evaluate(()=>window.__qaStream.getTracks().every(track=>track.readyState==='ended'))
 const result={simulatedAccountRequests:accountRequests.length,title:await page.title(),canvas,coreNameVisible,simulatedWebGLFallback,systemPanel:system,agentFailure:failure,agentAnswer,historyRestored,states,consoleErrors:errors,consoleMessages,mobileOverflow:overflow,resourceSample,cpuTemperatureText,renderingEnvironment:'Headless Chrome; physical RTX frame rate not measured',simulatedMicrophone:{textUsableAfterDenied,captureStoppedOnLock:captureStopped,hardwareVerified:false},screenshots:['/tmp/jarvis-desktop.png','/tmp/jarvis-mobile.png']}
 result.simulatedCloudRequests=cloudRequests.length
 result.simulatedHermesUpdateRequests=updateRequests.length
 await writeFile('.runtime/browser-check.json',JSON.stringify(result,null,2))
 console.log(JSON.stringify(result,null,2))
 if(errors.length||overflow||!canvas||!coreNameVisible||!simulatedWebGLFallback||!captureStopped||!textUsableAfterDenied)process.exitCode=1
}finally{await browser.close()}
