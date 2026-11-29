'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const context=vm.createContext({});
vm.runInContext(fs.readFileSync('web/quotas.js','utf8'),context);
const people=[{id:1,name:'Pessoa A'},{id:2,name:'Pessoa B'}];
const payments=[
  {person_id:1,year:2027,fee_cents:2000,amount_cents:1000,paid_date:'2026-11-20'},
  {person_id:1,year:2027,fee_cents:2000,amount_cents:1000,paid_date:'2026-11-21'},
  {person_id:1,year:2027,fee_cents:2000,amount_cents:-500,paid_date:'2026-11-22'},
  {person_id:2,year:2027,fee_cents:3000,amount_cents:3000,paid_date:'2026-11-20'},
  {person_id:1,year:2028,fee_cents:2500,amount_cents:2500,paid_date:'2027-11-20'}
];
const rows=context.quotaSummaries(payments,people,2027);
assert.equal(rows.length,2);
assert.equal(rows[0].person,people[0]);
assert.equal(rows[0].fee_cents,2000);
assert.equal(rows[0].paid_cents,1500);
assert.equal(rows[0].balance_cents,500);
assert.equal(rows[0].last_date,'2026-11-22');
assert.equal(rows[1].balance_cents,0);
assert.equal(context.quotaSummaries(payments,people,2028)[0].paid_cents,2500);
assert.equal(context.quotaSummaries(payments,people,2029).length,0);
assert.equal(payments.length,5);
console.log('Quota-only year grouping, payment totals, refunds and balances passed.');
