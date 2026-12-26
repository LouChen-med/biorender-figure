// Playwright helpers. Inject a local configuration, never browser credentials.
const sessions = new WeakMap()
const checkFolder = async (page,cfg) => {
 const root = 'https://app.biorender.com'
 if (!cfg || !/^[a-f0-9]{24}$/.test(cfg.folderId) || !cfg.folder || cfg.folder === "My files" || !cfg.owner || !cfg.library) throw Error('Run private setup first')
 const path = '/gallery/illustrations/folder/'+cfg.folderId
 if (page.url().split(/[?#]/)[0] !== root+path) throw Error('Wrong BioRender folder URL')
 const link = page.locator('.folder-explorer .gallery-explorer-item__selected a[href="'+path+'"]')
 const title = page.locator('.gallery-title')
 await link.waitFor({timeout:6000})
 const valid = await link.evaluate((a,name) => {
   const section=a.closest('.folder-explorer')
   const before=section.innerText.split(name)[0]
   return a.innerText.trim()===name && /^CREATED BY ME\b/i.test(section.innerText.trim()) &&
     !/SHARED WITH ME|TEAM FOLDERS|PUBLIC FOLDERS/i.test(before) &&
     !!a.querySelector('[data-testid="Folder"]') && !a.querySelector('[data-testid*="Shared"]')
 },cfg.folder)
 if (!valid || await title.locator('.gallery-title__left-section').innerText() !== cfg.folder ||
     (await page.locator('nav .user-profile-dropdown__name:visible').innerText({timeout:3000})).trim() !== cfg.owner) throw Error('Account, ownership or folder mismatch')
 return title.getByRole('button',{name:'Create new',exact:true})
}

async function createHere(gallery, cfg, name) {
  const button=await checkFolder(gallery,cfg)
  if (await gallery.locator('a[href*="/illustrations/"]').getByText(name,{exact:true}).count()) throw Error('Title already exists')
  await button.click()
  await checkFolder(gallery,cfg)
  await gallery.locator('[role=menuitem].gallery-new-file-dropdown__item').filter({hasText:/^Illustration$/}).click()
  await gallery.waitForURL(/^https:\/\/app\.biorender\.com\/illustrations\/[a-f0-9]{24}(\?|$)/)
  const fileId=new URL(gallery.url()).pathname.split('/').pop()
  sessions.set(gallery,{fileId,folderId:cfg.folderId,owner:cfg.owner})
  await verifyEditor(gallery,cfg,fileId)
  await gallery.locator('button').filter({hasText:/^Untitled$/}).click()
  const input=gallery.getByTestId('illustration-title-input')
  await input.fill(name)
  await input.press('Enter')
  await gallery.getByText(name,{exact:true}).first().waitFor()
  return fileId
}

async function verifyEditor(p,cfg,id) {
  const session=sessions.get(p)
  if (session?.fileId!==id || session.folderId!==cfg.folderId || session.owner!==cfg.owner) throw Error('This session has not created the target')
  if (!/^[a-f0-9]{24}$/.test(id) || p.url().split(/[?#]/)[0]!=='https://app.biorender.com/illustrations/'+id)
    throw Error('Unexpected editor')
  const crumb=p.getByTestId('folder-breadcrumb')
  await crumb.waitFor({timeout:15000})
  if ((await crumb.innerText()).trim()!==cfg.folder) throw Error('Breadcrumb mismatch')
}

async function search(p,term) {
  const q=p.locator('[data-testid=asset-search-input]:visible')
  await q.fill(term)
  await q.press('Enter')
  await p.locator('.asset-container:visible[data-item-id]').first().waitFor()
  await p.waitForTimeout(1300)
  return p.locator('.asset-container:visible[data-item-id]').evaluateAll(es=>es.slice(0,16).map(e=>[e.dataset.itemId,e.dataset.test]))
}

async function place(p,cfg,fileId,assetId,label,x,y,width) {
  await verifyEditor(p,cfg,fileId)
  const el=p.locator('.asset-container:visible[data-item-id="'+assetId+'"]')
  if (await el.getAttribute('data-test')!==label) throw Error('Stale result')
  await el.evaluate(e=>e.scrollIntoView({block:'center'}))
  const b=await el.boundingBox()
  await p.mouse.move(b.x+b.width/2,b.y+b.height/2)
  await p.mouse.down()
  try {
    await p.mouse.move(b.x+b.width+8,b.y+b.height/2,{steps:4})
    await p.mouse.move(x,y,{steps:10})
  } finally { await p.mouse.up() }
  const transform=p.getByRole('button',{name:'Transform',exact:true})
  await transform.waitFor({timeout:12000})
  await transform.evaluate(e=>e.click())
  const w=p.getByTestId('transform-width')
  await w.fill(String(width),{timeout:4000})
  await w.press('Enter')
  await p.waitForTimeout(400)
  await p.keyboard.press('Escape')
}

module.exports={checkFolder,createHere,verifyEditor,search,place}
