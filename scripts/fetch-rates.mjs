// Luna GB kurunu ucuzagb.com'dan çekip rates.json'a yazar. Bağımlılık yok (Node 18+).
import fs from "node:fs";
const URL_ = "https://ucuzagb.com/luna-gb-fiyat";

function parseTR(t){const m=String(t||"").match(/\d[\d.,]*/);if(!m)return 0;let x=m[0].replace(/[.,]+$/,"");
 const lc=x.lastIndexOf(","),ld=x.lastIndexOf(".");
 if(lc>-1&&ld>-1)x=lc>ld?x.replace(/\./g,"").replace(",","."):x.replace(/,/g,"");
 else if(lc>-1)x=x.replace(",",".");else if(ld>-1&&/^\d{1,3}(\.\d{3})+$/.test(x))x=x.replace(/\./g,"");
 const n=parseFloat(x);return isFinite(n)&&n>0?n:0}
function lines(raw){return String(raw).replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/gi," ")
 .replace(/<\/(td|th)>/gi," | ").replace(/<\/(tr|p|div|li|h\d|section)>|<br\s*\/?>/gi,"\n").replace(/<[^>]+>/g," ")
 .replace(/&nbsp;|&#160;/g," ").replace(/&amp;/g,"&").replace(/[*_`]/g,"").split(/\n+/).map(s=>s.replace(/[ \t]+/g," ").trim()).filter(Boolean)}
function parse(raw){const L=lines(raw),S=[],B=[];
 for(const ln of L){const m=ln.match(/^\|?\s*([^|\d][^|]{1,40}?)\s*\|\s*(\d[\d.,]*)\s*(?:₺|TL)?\s*\|\s*(\d[\d.,]*)\s*(?:₺|TL)?\s*\|?$/);
  if(!m)continue;const s=parseTR(m[2]),b=parseTR(m[3]);if(s>0&&b>0){S.push(s);B.push(b)}}
 let buy=0,sell=0;if(S.length>=3){buy=Math.min(...S);sell=Math.max(...B)}
 if(!(buy>0&&sell>0)){const m=L.join(" ").match(/en ucuz satış\D{0,25}?(\d[\d.,]*)\s*₺[\s\S]{0,120}?en yüksek alış\D{0,25}?(\d[\d.,]*)\s*₺/i);
  if(m){buy=parseTR(m[1]);sell=parseTR(m[2])}}
 return{buy,sell,sellers:S.length}}

const raw = process.env.SRC_FILE ? fs.readFileSync(process.env.SRC_FILE,"utf8")
 : await (await fetch(URL_,{headers:{"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36","Accept-Language":"tr-TR,tr;q=0.9"}})).text();
const r = parse(raw), k = r.buy / r.sell;
if (!(r.buy > 50 && r.sell > 50 && k > 0.5 && k < 2)) { console.error("Geçerli fiyat bulunamadı, rates.json değişmedi.", r); process.exit(1); }

let old = {}; try { old = JSON.parse(fs.readFileSync("rates.json","utf8")); } catch {}
if (old.buy === r.buy && old.sell === r.sell) { console.log("Değişiklik yok:", r.buy, r.sell); process.exit(0); }
fs.writeFileSync("rates.json", JSON.stringify({ server:"Luna", buy:r.buy, sell:r.sell, sellers:r.sellers, source:"ucuzagb.com", updated:new Date().toISOString() }, null, 2) + "\n");
console.log("Güncellendi:", r);
