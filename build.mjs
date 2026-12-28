import {mkdirSync,readFileSync,writeFileSync,copyFileSync} from 'node:fs'
const api = new URL(process.env.SMYSL_API)
if(api.protocol!=='https:' || api.origin!==process.env.SMYSL_API) throw Error('SMYSL_API must be an HTTPS origin without a trailing slash')
mkdirSync('dist',{recursive:true})
const js=readFileSync('public/ui.js','utf8')
if(!js.includes("const endpoint='' // DEPLOY_ENDPOINT"))throw Error('Missing API config')
writeFileSync('dist/ui.js',js.replace("const endpoint='' // DEPLOY_ENDPOINT",'const endpoint='+JSON.stringify(api.origin)))
writeFileSync('dist/index.html',readFileSync('public/index.html','utf8').replace('href="/project"','href="/help.html"'))
copyFileSync('public/Справка.html','dist/help.html')
