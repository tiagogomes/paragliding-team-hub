'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const handlers={};
const context=vm.createContext({document:{querySelector:()=>({content:'test',open:true}),addEventListener(name,handler){handlers[name]=handler;}},FormData:class{constructor(form){this.form=form;}*[Symbol.iterator](){for(const field of this.form.fields)yield [field.name,field.value];}}});
vm.runInContext(fs.readFileSync('web/dates.js','utf8'),context);
vm.runInContext(fs.readFileSync('web/app.js','utf8').replace('reload().catch(e=>notify(e.message,true));',''),context);
for(const [input,iso,display] of [
  ['2020-08-19','2020-08-19','19/08/2020'],['19/8/2020','2020-08-19','19/08/2020'],
  ['29/02/2024','2024-02-29','29/02/2024'],['01/12/2026','2026-12-01','01/12/2026'],
  ['31/12/2026','2026-12-31','31/12/2026'],['','','']
]){
  assert.equal(context.isoDate(input),iso);assert.equal(context.portugueseDate(input),display);
  assert.equal(context.isoDate(display),iso);
}
for(const bad of ['29/02/2023','31/04/2027','12/31/2026','forms','00/01/2027','01/00/2027','1/1/0000'])assert.equal(context.isoDate(bad),null);
assert.equal(context.portugueseDate('2026-12-03T23:15:00+00:00'),'03/12/2026');
const html=context.input('birth_date','Nascimento','1984-11-08','date');
assert.match(html,/value="08\/11\/1984"/);assert.match(html,/data-portuguese-date/);assert.match(html,/placeholder="dd\/mm\/aaaa"/);
assert.doesNotMatch(html,/type="date"/);
const field={value:'31/2/2027',disabled:false,setCustomValidity(message){this.message=message;},reportValidity(){this.reported=true;}};
const form={querySelectorAll:()=>[field]};
assert.equal(context.validateDateFields(form),false);assert.equal(field.reported,true);assert.match(field.message,/dd\/mm\/aaaa/);
field.value='28/2/2027';assert.equal(context.validateDateFields(form),true);assert.equal(field.message,'');
assert.equal(context.dateInputValue(field),'2027-02-28');
console.log('Portuguese date inputs, calendar validation, ISO round-trips and timestamp display passed.');
(async()=>{
  vm.runInContext("api=async(path,data)=>{globalThis.savedData=data;return {id:1};};reload=async()=>{};applicationForm=()=>{};notify=()=>{};",context);
  const submit={disabled:false};
  const paid={name:'paid_date',value:'03/12/2026',disabled:false,setCustomValidity(){},reportValidity(){}};
  const payment={fields:[paid,{name:'application_id',value:'1'}],getAttribute:()=> 'payment-form',querySelector:()=>submit,querySelectorAll:()=>[paid]};
  await handlers.submit({preventDefault(){},target:payment});
  assert.equal(context.savedData.paid_date,'2026-12-03');assert.equal(submit.disabled,false);
  paid.value='31/02/2026';context.savedData=null;
  await handlers.submit({preventDefault(){},target:payment});assert.equal(context.savedData,null);
  console.log('Payment submission converts Portuguese dates to ISO and rejects invalid calendar dates.');
})().catch(error=>{console.error(error);process.exitCode=1;});
