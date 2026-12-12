'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const nodes=new Map(),handlers={};
function node(selector){if(!nodes.has(selector))nodes.set(selector,{content:'test',innerHTML:'',textContent:''});return nodes.get(selector);}
const context=vm.createContext({document:{querySelector:node,addEventListener(name,fn){handlers[name]=fn;}},licenseYear:2027});
for(const name of ['dates','app','payments'])vm.runInContext(fs.readFileSync(`web/${name}.js`,'utf8').replace('reload().catch(e=>notify(e.message,true));',''),context);
const data={settings:{},people:[{id:1,name:'Pessoa A'},{id:2,name:'Pessoa B'}],applications:[
  {id:1,person_id:1,year:2027,kind:'LP',snapshot:{name:'Pessoa A'},payments:[
    {id:1,paid_date:'2026-12-12',amount_cents:10000,method:'Numerário',reference:'Caixa'},
    {id:2,paid_date:'2026-12-12',amount_cents:22500,method:'Transferência'},
    {id:3,paid_date:'2026-12-13',amount_cents:-1000,method:'Numerário'}]},
  {id:2,person_id:2,year:2027,kind:'LA',snapshot:{name:'Pessoa B'},cancelled_at:'2026-12-13',payments:[
    {id:4,paid_date:'2026-12-12',amount_cents:5000,method:'MB WAY'},
    {id:5,paid_date:'2026-12-13',amount_cents:-500,method:'Transferência'}]},
  {id:3,person_id:1,year:2028,kind:'LP',snapshot:{name:'Pessoa A'},payments:[
    {id:6,paid_date:'2026-12-12',amount_cents:99999,method:'Numerário'}]}],
  club_fee_payments:[{id:1,person_id:1,year:2027,paid_date:'2026-12-12',amount_cents:2000,method:'Numerário'},
    {id:2,person_id:2,year:2027,paid_date:'2026-12-12',amount_cents:3000,method:'Outro'},
    {id:3,person_id:1,year:2027,paid_date:'2026-12-12',amount_cents:100,method:'Legado'}],
  batches:[{payments:[{amount_cents:22500}]}]};
const original=JSON.stringify(data);context.fixture=data;vm.runInContext('state=fixture;',context);
const rows=context.incomingPayments(data,2027),summary=context.summarizePayments(rows);
assert.equal(rows.length,8);
assert.equal(summary[0].received,12000);assert.equal(summary[0].refunded,1000);assert.equal(summary[0].net,11000);
assert.equal(summary[0].license,9000);assert.equal(summary[0].quota,2000);
assert.equal(summary[1].net,22000);assert.equal(summary[2].net,5000);assert.equal(summary[3].net,3100);
assert.equal(summary.reduce((sum,r)=>sum+r.net,0),41100);
assert.equal(rows.filter(p=>p.cancelled).length,2);
assert.equal(context.incomingPayments(data,2027,{from:'2026-12-12',to:'2026-12-12'}).length,6);
assert.equal(context.incomingPayments(data,2027,{to:'2026-12-11'}).length,0);
assert.equal(context.incomingPayments(data,2028).length,1);
assert.equal(context.summarizePayments([]).length,4);
for(const [input,expected] of [['',undefined],['0',0],['0,01',1],['12.34',1234],['12,3',1230],['-5,10',-510],['1.001',null],['NaN',null],['1e2',null],['1,2.3',null]])assert.equal(context.countedCents(input),expected);
context.renderPayments();
assert.match(node('#content').innerHTML,/Numerário/);assert.match(node('#content').innerHTML,/Transferência/);
assert.match(node('#content').innerHTML,/data-payment-count="0"/);assert.match(node('#content').innerHTML,/12\/12\/2026/);
assert.equal(node('#payment-count-total').textContent,'Por conferir');
const counts=context.currentPaymentCounts();Object.assign(counts,{'Numerário':'110,00','Transferência':'220','MB WAY':'50','Outro':'31,00'});
context.updatePaymentComparison();assert.match(node('#payment-difference-total').textContent,/Confere/);
counts['Numerário']='100';context.updatePaymentComparison();assert.match(node('#payment-difference-0').textContent,/Diferença/);
assert.match(node('#payment-difference-total').textContent,/-10/);
let exported=context.paymentCsvRows();assert.equal(exported.at(-1)[7],'411.00');assert.equal(exported.at(-1)[8],'401.00');assert.equal(exported.at(-1)[9],'-10.00');
assert.match(context.paymentCsvText(exported),/"-10.00"/);assert.doesNotMatch(context.paymentCsvText(exported),/"'-10.00"/);
assert.match(context.paymentCsvText([[2027,'12/12/2026','=SUM(1,2)','LP',1,'Não','Numerário','+danger',-5]],true),/"'=SUM\(1,2\)"/);
assert.equal(context.paymentCsvRows(true).length,9);assert.equal(context.paymentCsvRows(true)[1][1],'12/12/2026');
counts['Numerário']='1,234';assert.throws(()=>context.paymentCsvRows(),/duas casas/);
counts['Numerário']='';context.updatePaymentComparison();assert.equal(context.paymentCsvRows().at(-1)[8],'');
vm.runInContext("paymentPeriod={from:'2026-12-12',to:'2026-12-12'};",context);
assert.equal(Object.keys(context.currentPaymentCounts()).length,0);
vm.runInContext("paymentPeriod={from:'',to:''};",context);assert.equal(context.currentPaymentCounts()['Transferência'],'220');
const from={value:'13/12/2026'},to={value:'12/12/2026'};
assert.throws(()=>context.applyPaymentPeriod({querySelectorAll:()=>[],elements:{from,to}}),/posterior/);
assert.equal(JSON.stringify(data),original);
console.log('Mixed payment ledgers, refunds, cancellations, method totals, period filters, counted differences and CSV reports passed.');
vm.runInContext('modal=(title,html)=>{globalThis.methodHtml=html;};',context);
context.paymentMethodForm('license',2);
assert.match(context.methodHtml,/name="expected_method" value="Transferência"/);
assert.match(context.methodHtml,/name="source" value="license"/);
assert.doesNotMatch(context.methodHtml,/name="amount"/);
context.paymentMethodForm('quota',1);
assert.match(context.methodHtml,/name="source" value="quota"/);
assert.match(context.methodHtml,/Numerário/);
assert.throws(()=>context.paymentMethodForm('invalid',1),/não encontrado/);
(async()=>{
  context.FormData=class{constructor(form){this.form=form;}*[Symbol.iterator](){yield* Object.entries(this.form.values);}};
  node('#modal').close=()=>{};
  vm.runInContext("view='payments';api=async(path,data)=>{globalThis.correctionPath=path;globalThis.correctionData=data;return {source:'license',payment_id:2,application_id:1};};reload=async()=>{};notify=()=>{};",context);
  const submit={disabled:false},form={values:{source:'license',payment_id:'2',expected_method:'Transferência',method:'Numerário'},getAttribute:()=> 'payment-method-form',querySelector:()=>submit,querySelectorAll:()=>[]};
  await handlers.submit({preventDefault(){},target:form});
  assert.equal(context.correctionPath,'/api/payments/method');assert.equal(context.correctionData.payment_id,2);
  assert.equal(context.correctionData.method,'Numerário');assert.equal(context.correctionData.expected_method,'Transferência');
  assert.equal(submit.disabled,false);
  console.log('Payment method correction forms and guarded submission passed.');
})().catch(error=>{console.error(error);process.exitCode=1;});
