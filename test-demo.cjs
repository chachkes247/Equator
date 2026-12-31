const fs=require('fs'),assert=require('assert'),vm=require('vm');
const script=fs.readFileSync(__dirname+'/index.html','utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
const els=new Map(), canvas=new Proxy({}, {get:(t,p)=>p==='createLinearGradient'?()=>({addColorStop(){}}):()=>{},set:()=>true});
const get=id=>{if(!els.has(id))els.set(id,{value:'',textContent:'',innerHTML:'',dataset:{},classList:{add(){},remove(){}},addEventListener(){},getBoundingClientRect(){return {width:560,height:210}},getContext(){return canvas}});return els.get(id)};
const local={};
const ctx={URL,document:{getElementById:get,querySelectorAll(){return[]}},window:{devicePixelRatio:1,addEventListener(){}},localStorage:{getItem:k=>local[k],setItem:(k,v)=>local[k]=v},setTimeout:()=>0,clearTimeout(){}};
vm.createContext(ctx);vm.runInContext(script,ctx);
const evalIn=s=>vm.runInContext(s,ctx);
assert.equal(get('storeCount').textContent,3);
assert.equal(get('bestPrice').textContent,evalIn("money(recommend(candidates(visible()),'money').cost)"));
const plans=evalIn("['time','balanced','money'].map(m=>{const p=recommend(candidates(visible()),m);return {mode:m,cost:p.cost,minutes:p.minutes,stops:p.stops.length,items:p.stops.flatMap(s=>s.items.map(i=>i.p.id))}})");
assert.ok(plans[0].minutes<=plans[1].minutes&&plans[0].minutes<=plans[2].minutes);
assert.ok(plans[2].cost<=plans[1].cost&&plans[2].cost<=plans[0].cost);
assert.ok(plans[2].stops>1);
for(const p of plans)assert.equal(new Set(p.items).size,Object.keys(evalIn('state.items')).length);
console.log('Mode results:',JSON.stringify(plans.map(({items,...p})=>p)));
for(const mode of ['money','time','balanced']){evalIn("state.mode='"+mode+"';render()");assert.ok(get('route').innerHTML.includes('עלות המסלול'))}

assert.ok(get('items').innerHTML.includes('חלב'));
get('addProduct').value='pasta';get('add').onclick();assert.equal(evalIn('state.items.pasta'),1);
get('radius').value='4';get('radius').onchange();assert.equal(get('storeCount').textContent,5);
get('area').value='פלורנטין';get('area').onchange();assert.ok(get('areaLabel').textContent.includes('פלורנטין'));
assert.ok(JSON.parse(local['equator-v1']).items.pasta);
get('historyProduct').value='coffee';get('historyProduct').onchange();assert.ok(get('historyValue').textContent.startsWith('₪'));
console.log('PASS: initial render, basket totals, add item, radius, neighborhood, storage, history');
assert.ok(get('localCards').innerHTML.includes('פאן דה מי'));
assert.ok(get('localCards').innerHTML.includes('לא הוזן'));
evalIn("state.localProducts[0].qty=1;render()");
assert.equal(get('localSubtotal').textContent,'מחיר חסר');
assert.ok(get('combinedTotal').textContent.includes('מחיר חסר'));
evalIn("editLocal(state.localProducts[0])");
get('localPrice').value='20';
get('deliveryPrice').value='24';
get('deliverySource').value='Wolt';
get('deliveryUrl').value='https://example.com/product';
evalIn('saveLocal({preventDefault(){}})');
assert.equal(get('localSubtotal').textContent,'₪20.00');
assert.equal(get('combinedTotal').textContent,evalIn('money(currentRoute.cost+20)'));
assert.ok(get('localCards').innerHTML.includes('+₪4.00'));
assert.ok(get('localCards').innerHTML.includes('site%3Awolt.com'));
assert.equal(JSON.parse(local['equator-v1']).localProducts[0].delivery,24);
get('localProduct').value='מוצר <script>';
get('localShop').value='חנות';
get('localPrice').value='8';
evalIn('saveLocal({preventDefault(){}})');
assert.ok(get('localCards').innerHTML.includes('מוצר &lt;script&gt;'));
assert.equal(evalIn('state.localProducts.length'),2);
evalIn("state.localProducts[0].qty=2;render()");
assert.equal(get('localSubtotal').textContent,'₪40.00');
assert.equal(evalIn('safeUrl("javascript:alert(1)")'),'');
console.log('PASS: local products, separate prices, missing price, quantity, combined total, source links, persistence, escaping');

// The real retailer snapshot is independent of synthetic basket estimates.
const oq=(packs,club)=>evalIn('diaperQuote(diaperOffers[0],'+packs+','+club+')');
assert.equal(oq(1,true).total,3490);
assert.equal(oq(2,false).total,6980);
assert.equal(oq(2,true).total,6000);
assert.equal(oq(2,true).unitPrice,75);
assert.equal(oq(3,true).total,9490);
assert.equal(oq(4,true).total,12980); // only one verified promotion redemption
assert.equal(evalIn('diaperQuote(diaperOffers[2],2).diapers'),84);
assert.throws(()=>oq(0,true),/pack quantity/);
assert.ok(get('diaperOffers').innerHTML.includes('₪69.80'));
get('diaperClub').checked=true;get('diaperClub').onchange();
assert.ok(get('diaperOffers').innerHTML.includes('₪60.00'));
assert.ok(get('diaperOffers').innerHTML.includes('₪0.75'));
get('diaperPacks').value='3';get('diaperPacks').oninput();
assert.ok(get('diaperOffers').innerHTML.includes('₪94.90'));
console.log('PASS: retailer snapshot, pack contents, club eligibility, pair promotions, unverified repeat redemptions, unit pricing');
get('diaperPacks').value='';get('diaperPacks').oninput();
assert.ok(get('diaperOffers').innerHTML.includes('בחרו כמות'));

// Delivered prices: unknown shipment costs are not converted to zero or ranked ahead.
assert.equal(evalIn('deliveryQuote(diaperOffers[0],diaperQuote(diaperOffers[0],2,true))'),2900);
assert.equal(evalIn('deliveryQuote(diaperOffers[0],{total:19900})'),2900);
assert.equal(evalIn('deliveryQuote(diaperOffers[0],{total:19901})'),0);
assert.equal(evalIn('deliveryQuote(diaperOffers[1],{total:50000})'),null);
assert.equal(evalIn('deliveryQuote(diaperOffers[2],{total:39900})'),null);
assert.equal(evalIn('deliveryQuote(diaperOffers[2],{total:39901})'),0);
assert.equal(evalIn('rankDiaperOffers(2,true,true)[0].final'),8900);
assert.equal(evalIn('rankDiaperOffers(2,true,true).filter(x=>x.final===null).length'),2);
get('diaperPacks').value='2';get('diaperClub').checked=true;
get('diaperDelivery').checked=true;get('diaperDelivery').onchange();
assert.ok(get('diaperOffers').innerHTML.includes('₪89.00'));
assert.ok(get('diaperOffers').innerHTML.includes('מחיר סופי לא ידוע'));
console.log('PASS: transparent delivery thresholds, known/unknown shipping, delivered-price ranking and display');

// The actual Python importer produces this contract from XML. The fixture remains
// synthetic; only a test-local copy is relabeled to exercise the downloaded-data path.
const {execFileSync}=require('child_process');
const fixture=JSON.parse(execFileSync('python3',['-c',`
import sys, json
sys.path.insert(0, 'tools')
from test_import_price_feed import TestImport
case = TestImport()
case.setUp()
try:
    print(json.dumps(case.imported(), ensure_ascii=False))
finally:
    case.tearDown()
`],{cwd:__dirname,encoding:'utf8'}));
function parseImported(data){ctx.feedTestData=data;return evalIn('parseFeedOffer(feedTestData)');}
assert.throws(()=>parseImported(fixture),/לא נתוני בדיקה/);
const snapshot={...fixture,data_status:'downloaded_snapshot_not_live'};
const offer=parseImported(snapshot);
assert.equal(offer.units,40);
assert.equal(offer.packPrice,3490);
assert.equal(offer.promos.length,1);
ctx.feedTestOffer=offer;
assert.equal(evalIn('diaperQuote(feedTestOffer,4).total'),12980);
assert.equal(evalIn('mergeFeedOffer(feedTestOffer)'),true);
assert.equal(evalIn('mergeFeedOffer(feedTestOffer)'),false);
get('diaperPacks').value='2';get('diaperDelivery').checked=false;get('diaperPacks').oninput();
assert.ok(get('importedOffers').innerHTML.includes('₪60.00'));
assert.ok(get('importedOffers').innerHTML.includes('2026-12-28'));
get('diaperDelivery').checked=true;get('diaperDelivery').onchange();
assert.ok(get('importedOffers').innerHTML.includes('משלוח לא אומת'));
const unknown=parseImported({...snapshot,product:{...snapshot.product,units_per_pack:null}});
ctx.feedTestOffer=unknown;
assert.equal(evalIn('rankDiaperOffers(2,false,false,[feedTestOffer])[0].finalUnit'),null);
const dangerous=parseImported({...snapshot,product:{...snapshot.product,name:'<img src=x onerror=alert(1)>'}});
ctx.feedTestOffer=dangerous;
evalIn('importedOffers=[feedTestOffer];renderDiaperOffers()');
assert.ok(get('importedOffers').innerHTML.includes('&lt;img'));
assert.ok(!get('importedOffers').innerHTML.includes('<img'));
assert.throws(()=>parseImported({...snapshot,source_url:'javascript:alert(1)'}),/אינם תקינים/);
assert.throws(()=>parseImported({...snapshot,product:{...snapshot.product,barcode:'123'}}),/נדרש קובץ/);
assert.throws(()=>parseImported({...snapshot,promotion_source:{...snapshot.promotion_source,store_id:'002'}}),/אינם תקינים/);
assert.throws(()=>parseImported({...snapshot,promotions:[{...snapshot.promotions[0],active_until:'2026-12-27T12:00:00+02:00'}]}),/אינם תקינים/);
assert.equal(parseImported({...snapshot,promotions:[{...snapshot.promotions[0],eligibility:'retailer_club'}]}).promos.length,0);
get('clearFeeds').onclick();assert.equal(get('importedOffers').innerHTML,'');
console.log('PASS: Python-to-browser contract, synthetic rejection, source validation, deduplication, price calculation, unknown count and shipping, public-only promotions, escaping and reset');
const batchFixture=JSON.parse(execFileSync('python3',['-c',`
import sys, json
sys.path.insert(0, 'tools')
from test_import_price_feed_batch import TestBatch, PRICE, PROMO
case = TestBatch()
case.setUp()
try:
    case.write('Price', '001', '20261228-0900', PRICE)
    case.write('Promo', '001', '20261228-0900', PROMO)
    case.write('Price', '002', '20261228-0900', PRICE)
    print(json.dumps(case.run_batch(), ensure_ascii=False))
finally:
    case.tearDown()
`],{cwd:__dirname,encoding:'utf8'}));
ctx.batchTestData=batchFixture;
assert.throws(()=>evalIn('parseFeedDocument(batchTestData)'),/סינתטי/);
// Test-local relabeling only; the real synthetic flag is rejected above.
ctx.batchTestData={...batchFixture,data_status:'downloaded_snapshot_not_live',
  offers:batchFixture.offers.map(x=>({...x,data_status:'downloaded_snapshot_not_live'}))};
const batchOffers=evalIn('parseFeedDocument(batchTestData)');
assert.equal(batchOffers.length,2);
assert.notEqual(batchOffers[0].key,batchOffers[1].key);
assert.equal(evalIn('parseFeedDocument(batchTestData).map(x=>diaperQuote(x,2).total).join(",")'),'6000,6980');
ctx.batchTestData.offers[1].source_url='https://example.com/another';
assert.throws(()=>evalIn('parseFeedDocument(batchTestData)'),/אינם תואמים/);
console.log('PASS: Python multi-branch batch, synthetic rejection, matching provenance, independent prices');

// Real diaper basket quantity is persisted but never changes synthetic routes.
const baselineRoute=evalIn('currentRoute.cost');
const baselineTotal=get('selectedTotal').textContent;
get('diaperPacks').value='4';get('diaperPacks').oninput();
assert.equal(evalIn('state.diaperPacks'),4);
assert.equal(JSON.parse(local['equator-v1']).diaperPacks,4);
assert.ok(get('realItems').innerHTML.includes('>4<'));
get('addProduct').value='diapers';get('add').onclick();
assert.equal(evalIn('state.diaperPacks'),5);
assert.equal(get('diaperPacks').value,5);
assert.equal(evalIn('currentRoute.cost'),baselineRoute);
assert.equal(get('selectedTotal').textContent,baselineTotal);
evalIn('setDiaperPacks(0)');assert.equal(get('realItems').innerHTML,'');
assert.equal(get('diaperPacks').value,'');
evalIn('setDiaperPacks(25)');assert.equal(evalIn('state.diaperPacks'),20);
console.log('PASS: real diaper quantity sync, persistence, remove, limits, independent synthetic totals');
