function renewalChoice(personId=null){
  const person=state.people.find(p=>p.id===personId);
  modal(`Renovação · ${licenseYear}${person?' · '+person.name:''}`,`<p class="subtle">Escolha o que o associado pretende renovar nesta época.</p><div class="panel"><h3>Licença LP / LA</h3><p class="subtle">Preparar a licença, rever os dados, selecionar tópicos e acompanhar documentos, pagamentos e cartão.</p>${button('Renovar / emitir licença','start-license',personId||'','primary')}</div><div class="panel"><h3>Só quota do clube</h3><p class="subtle">Renovar apenas a quota anual, sem licença, exame médico, formulários, portes ou envio à FPVL. O pagamento pode dar direito à oferta anual do clube.</p>${button('Renovar só quota do clube','new-quota',personId||'','primary')}</div>`);
}
function quotaStartForm(personId=null){
  if(!state.people.length)throw new Error('Crie ou importe primeiro um associado.');
  if(personId)return clubFeeForm(personId,licenseYear);
  modal('Renovar só quota do clube',`<p class="subtle">Escolha o associado e o ano. Segue-se apenas a quota e o pagamento.</p><form id="quota-start-form"><div class="fields">${select('person_id','Associado',[['','Escolha o associado…'],...state.people.map(p=>[p.id,p.name])])}${input('year','Ano da quota',licenseYear,'number')}</div>${footer('Continuar para a quota')}</form>`);
  const form=$('#quota-start-form');form.elements.person_id.required=true;form.elements.year.required=true;form.elements.year.min='2000';form.elements.year.max='2100';form.elements.year.step='1';
}
function quotaSummaries(payments,people,year){
  const records=new Map();
  for(const p of payments.filter(p=>p.year===year)){
    if(!records.has(p.person_id))records.set(p.person_id,{person_id:p.person_id,fee_cents:p.fee_cents,paid_cents:0,last_date:''});
    const record=records.get(p.person_id);record.paid_cents+=p.amount_cents;
    if(p.paid_date>record.last_date)record.last_date=p.paid_date;
  }
  return [...records.values()].map(r=>({...r,person:people.find(p=>p.id===r.person_id),balance_cents:r.fee_cents-r.paid_cents})).sort((a,b)=>(a.person?.name||'').localeCompare(b.person?.name||'','pt'));
}
function renderQuotas(){
  const rows=quotaSummaries(state.club_fee_payments,state.people,licenseYear),paid=rows.filter(r=>r.balance_cents<=0),pending=rows.filter(r=>r.balance_cents>0);
  $('#content').innerHTML=pageHeading('Quotas do clube · '+licenseYear,'Renovações apenas da quota anual, sem processo de licença.',button('Exportar CSV','quota-export')+button('Renovar só quota do clube','new-quota','','primary'))+
    `<div class="metrics gift-metrics">${metric('Quotas pagas',paid.length,'Associados com a quota liquidada')}${metric('Quotas parciais',pending.length,'Pagamentos por completar')}${metric('Recebido em quotas',money(rows.reduce((n,r)=>n+r.paid_cents,0)),'Inclui estornos · apenas quotas sem licença')}</div>
    <div class="panel"><p class="notice info">Esta opção não cria processos LP/LA nem exige documentos, formulários, portes ou envio à FPVL. Os associados que pagaram pelo menos a quota anual positiva ficam elegíveis para a oferta do clube; a entrega da oferta é registada separadamente.</p>
    ${rows.length?`<div class="table-wrap"><table><thead><tr><th>Associado</th><th>Quota</th><th>Pago</th><th>Saldo</th><th>Estado</th><th></th></tr></thead><tbody>${rows.map(r=>`<tr><td><strong>${esc(r.person?.name)}</strong><small class="row-note">${esc(portugueseDate(r.last_date))}</small></td><td>${money(r.fee_cents)}</td><td>${money(r.paid_cents)}</td><td>${money(r.balance_cents)}</td><td>${r.balance_cents<=0?'Quota paga':'Pagamento parcial'}</td><td>${button('Pagamentos / consultar','quota-payment',r.person_id,'small')}${r.balance_cents<=0?button('Oferta do clube','quota-gift',r.person_id,'small'):''}</td></tr>`).join('')}</tbody></table></div>`:'<div class="empty">Ainda não existem renovações só da quota neste ano. Escolha “Renovar só quota do clube” para começar.</div>'}</div>`;
}
function exportQuotas(){
  const rows=quotaSummaries(state.club_fee_payments,state.people,licenseYear);
  const cell=value=>{let text=String(value??'');if(/^\s*[=+\-@]/.test(text))text="'"+text;return '"'+text.replace(/"/g,'""')+'"';};
  const values=[['Ano','Associado','Quota EUR','Pago EUR','Saldo EUR','Último movimento'],...rows.map(r=>[licenseYear,r.person?.name,(r.fee_cents/100).toFixed(2),(r.paid_cents/100).toFixed(2),(r.balance_cents/100).toFixed(2),portugueseDate(r.last_date)])];
  const url=URL.createObjectURL(new Blob(['\ufeff'+values.map(row=>row.map(cell).join(';')).join('\r\n')],{type:'text/csv;charset=utf-8'}));
  const link=document.createElement('a');link.href=url;link.download=`quotas-do-clube-${licenseYear}.csv`;link.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
}
