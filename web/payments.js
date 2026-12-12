// Reconcile actual incoming ledger movements, including refunds and cancellations.
const paymentMethods=['Numerário','Transferência','MB WAY','Outro'];
let paymentPeriod={from:'',to:''};
const paymentCounts=new Map();
function paymentMethodButton(source,id){return button('Corrigir método','payment-method',`${source}:${id}`,'small edit');}
function paymentMethodForm(source,id){
  let payment,person,year;
  if(source==='license'){
    const app=state.applications.find(a=>a.payments.some(p=>p.id===id));
    if(app){payment=app.payments.find(p=>p.id===id);person=app.snapshot.name;year=app.year;}
  }else if(source==='quota'){
    payment=state.club_fee_payments.find(p=>p.id===id);
    if(payment){person=state.people.find(p=>p.id===payment.person_id)?.name;year=payment.year;}
  }
  if(!payment)throw new Error('Pagamento não encontrado. Atualize a página.');
  modal('Corrigir método de pagamento',`<p><strong>${esc(person)} · ${year}</strong></p><div class="detail-line"><span>${esc(portugueseDate(payment.paid_date))} · ${esc(payment.reference)}</span><strong>${money(payment.amount_cents)}</strong></div>
    <p class="subtle">Corrija apenas a forma como este pagamento ou estorno foi efetuado. O valor, a data e a referência mantêm-se. A correção fica no histórico.</p>
    <form id="payment-method-form"><input type="hidden" name="source" value="${source}"><input type="hidden" name="payment_id" value="${payment.id}"><input type="hidden" name="expected_method" value="${esc(payment.method)}">
    ${select('method','Método correto',paymentMethods.map(method=>[method,method]),payment.method)}${footer('Guardar correção')}</form>`);
}
function incomingPayments(data,year,period={}){
  const people=new Map(data.people.map(p=>[p.id,p.name]));
  const rows=[];
  for(const app of data.applications.filter(a=>a.year===year)){
    for(const payment of app.payments)rows.push({...payment,source:'license',person_id:app.person_id,
      person:app.snapshot.name,application_id:app.id,kind:app.kind,cancelled:!!app.cancelled_at});
  }
  for(const payment of data.club_fee_payments.filter(p=>p.year===year)){
    rows.push({...payment,source:'quota',person:people.get(payment.person_id)||'',application_id:null,kind:'Quota',cancelled:false});
  }
  return rows.filter(p=>(!period.from||p.paid_date>=period.from)&&(!period.to||p.paid_date<=period.to))
    .sort((a,b)=>a.paid_date.localeCompare(b.paid_date)||a.source.localeCompare(b.source)||a.id-b.id);
}
function summarizePayments(rows){
  return paymentMethods.map(method=>{
    const items=rows.filter(p=>(paymentMethods.includes(p.method)?p.method:'Outro')===method);
    const received=items.filter(p=>p.amount_cents>0).reduce((sum,p)=>sum+p.amount_cents,0);
    const refunded=items.filter(p=>p.amount_cents<0).reduce((sum,p)=>sum-p.amount_cents,0);
    return {method,count:items.length,received,refunded,net:received-refunded,
      license:items.filter(p=>p.source==='license').reduce((sum,p)=>sum+p.amount_cents,0),
      quota:items.filter(p=>p.source==='quota').reduce((sum,p)=>sum+p.amount_cents,0)};
  });
}
function countedCents(value){
  const text=String(value??'').trim();if(!text)return undefined;
  if(!/^-?\d{1,7}(?:[.,]\d{1,2})?$/.test(text))return null;
  const [whole,fraction='']=text.replace(',','.').replace('-','').split('.');
  return (Number(whole)*100+Number(fraction.padEnd(2,'0')))*(text.startsWith('-')?-1:1);
}
function paymentScope(){return [licenseYear,paymentPeriod.from,paymentPeriod.to].join('|');}
function currentPaymentCounts(){const key=paymentScope();if(!paymentCounts.has(key))paymentCounts.set(key,{});return paymentCounts.get(key);}
function paymentComparison(net,value){const counted=countedCents(value);return counted===undefined?'Por conferir':counted===null?'Valor inválido':money(counted-net)+(counted===net?' · Confere':' · Diferença');}
function renderPayments(){
  const rows=incomingPayments(state,licenseYear,paymentPeriod),summary=summarizePayments(rows),counts=currentPaymentCounts();
  const received=summary.reduce((sum,r)=>sum+r.received,0),refunded=summary.reduce((sum,r)=>sum+r.refunded,0);
  $('#content').innerHTML=pageHeading('Conferência de pagamentos · '+licenseYear,'Compare os movimentos registados com o dinheiro e os comprovativos recebidos.',button('Atualizar totais','payments-refresh')+button('Exportar resumo CSV','payments-export')+button('Exportar movimentos CSV','payments-ledger-export'))+
    `<div class="panel"><form id="payment-period-form"><div class="fields">${input('from','Pagamentos desde (opcional)',paymentPeriod.from,'date')}${input('to','Até (opcional, inclusive)',paymentPeriod.to,'date')}</div><div class="actions payment-filter-actions"><button type="submit" class="btn primary">Aplicar período</button>${button('Toda a época','payments-period-clear')}${button('Só hoje','payments-today')}</div></form>
    <p class="audit-note">Época ${licenseYear} · ${paymentPeriod.from?portugueseDate(paymentPeriod.from):'Início'} — ${paymentPeriod.to?portugueseDate(paymentPeriod.to):'Sem limite de data'}. Filtro pela data do pagamento, incluindo movimentos noutro ano civil.</p></div>
    <div class="metrics">${metric('Recebimentos',money(received),'Pagamentos positivos registados')}${metric('Estornos',money(refunded),'Movimentos negativos registados')}${metric('Recebido líquido',money(received-refunded),'Recebimentos menos estornos')}${metric('Movimentos',rows.length,'Licenças e quotas sem licença')}</div>
    <div class="panel"><h2>Totais por método de pagamento</h2><p class="subtle">Inclui pagamentos de processos cancelados e quotas sem licença. Os pagamentos de licenças incluem os valores efetivamente recebidos para licenciamento, quota e portes. Não inclui transferências efetuadas para a FPVL, fundo inicial de caixa ou outras despesas.</p>
    <div class="table-wrap"><table><thead><tr><th>Método</th><th>Movimentos</th><th>Recebimentos</th><th>Estornos</th><th>Líquido</th><th>Conferido (€)</th><th>Diferença (conferido − líquido)</th></tr></thead><tbody>${summary.map((row,index)=>`<tr><td><strong>${esc(row.method)}</strong><small class="row-note">Licenças: ${money(row.license)} · Só quotas: ${money(row.quota)}</small></td><td>${row.count}</td><td>${money(row.received)}</td><td>${money(row.refunded)}</td><td><strong>${money(row.net)}</strong></td><td><input class="payment-count" data-payment-count="${index}" aria-label="Valor conferido: ${esc(row.method)}" inputmode="decimal" placeholder="Por conferir" value="${esc(counts[row.method]||'')}"></td><td id="payment-difference-${index}" aria-live="polite">${esc(paymentComparison(row.net,counts[row.method]))}</td></tr>`).join('')}</tbody><tfoot><tr><td colspan="4"><strong>Total líquido</strong></td><td><strong>${money(received-refunded)}</strong></td><td id="payment-count-total"></td><td id="payment-difference-total" aria-live="polite"></td></tr></tfoot></table></div>
    <p class="audit-note">Introduza o numerário contado e os montantes conferidos nas transferências, MB WAY e outros métodos. Zero é um valor conferido; um campo vazio fica por conferir. Valores conferidos permanecem apenas neste separador e período; exporte o resumo para guardar a conferência. Nenhum pagamento é alterado por esta operação.</p>
    <p class="audit-note">Dados consultados: ${esc(lastStateRefresh?lastStateRefresh.toLocaleString('pt-PT'):'—')}. Use “Atualizar totais” para incluir pagamentos guardados noutro computador.</p></div>
    <div class="panel"><details><summary>Ver os ${rows.length} movimentos incluídos</summary><div class="table-wrap"><table><thead><tr><th>Data</th><th>Associado</th><th>Origem</th><th>Método</th><th>Referência</th><th>Valor</th><th></th></tr></thead><tbody>${rows.map(p=>`<tr><td>${esc(portugueseDate(p.paid_date))}</td><td>${esc(p.person)}</td><td>${p.source==='license'?`${p.kind} #${p.application_id}${p.cancelled?' · Cancelado':''}`:'Só quota'}</td><td>${esc(p.method)}</td><td>${esc(p.reference)}</td><td>${money(p.amount_cents)}</td><td>${paymentMethodButton(p.source,p.id)}</td></tr>`).join('')}</tbody></table></div></details></div>`;
  updatePaymentComparison();
}
function updatePaymentComparison(){
  const summary=summarizePayments(incomingPayments(state,licenseYear,paymentPeriod)),counts=currentPaymentCounts();
  summary.forEach((row,index)=>{$('#payment-difference-'+index).textContent=paymentComparison(row.net,counts[row.method]);});
  const values=summary.map(row=>countedCents(counts[row.method]));
  const complete=values.every(value=>Number.isSafeInteger(value));
  const total=complete?values.reduce((sum,value)=>sum+value,0):null;
  $('#payment-count-total').textContent=complete?money(total):'Por conferir';
  $('#payment-difference-total').textContent=complete?paymentComparison(summary.reduce((sum,row)=>sum+row.net,0),String(total/100)):'Preencha os quatro métodos';
}
function applyPaymentPeriod(form){
  if(!validateDateFields(form))return;
  const from=isoDate(form.elements.from.value),to=isoDate(form.elements.to.value);
  if(from&&to&&from>to)throw new Error('A data inicial não pode ser posterior à data final.');
  paymentPeriod={from,to};renderPayments();
}
function paymentCsvRows(ledger=false){
  const rows=incomingPayments(state,licenseYear,paymentPeriod);
  if(ledger)return [['Época','Data','Associado','Origem','Processo','Cancelado','Método','Referência','Valor EUR'],...rows.map(p=>[licenseYear,portugueseDate(p.paid_date),p.person,p.source==='license'?p.kind:'Só quota',p.application_id||'',p.cancelled?'Sim':'Não',p.method,p.reference,(p.amount_cents/100).toFixed(2)])];
  const summary=summarizePayments(rows),counts=currentPaymentCounts();
  if(summary.some(row=>countedCents(counts[row.method])===null))throw new Error('Corrija os valores conferidos antes de exportar. Use até duas casas decimais.');
  const values=summary.map(row=>{
    const counted=countedCents(counts[row.method]);
    return [licenseYear,portugueseDate(paymentPeriod.from),portugueseDate(paymentPeriod.to),row.method,row.count,(row.received/100).toFixed(2),(row.refunded/100).toFixed(2),(row.net/100).toFixed(2),counted===undefined?'':(counted/100).toFixed(2),counted===undefined?'':((counted-row.net)/100).toFixed(2)];
  });
  const complete=summary.every(row=>Number.isSafeInteger(countedCents(counts[row.method]))),net=summary.reduce((sum,r)=>sum+r.net,0),counted=complete?summary.reduce((sum,r)=>sum+countedCents(counts[r.method]),0):0;
  return [['Época','Desde','Até','Método','Movimentos','Recebimentos EUR','Estornos EUR','Líquido EUR','Conferido EUR','Diferença EUR'],...values,[licenseYear,portugueseDate(paymentPeriod.from),portugueseDate(paymentPeriod.to),'TOTAL',rows.length,(summary.reduce((sum,r)=>sum+r.received,0)/100).toFixed(2),(summary.reduce((sum,r)=>sum+r.refunded,0)/100).toFixed(2),(net/100).toFixed(2),complete?(counted/100).toFixed(2):'',complete?((counted-net)/100).toFixed(2):'']];
}
function paymentCsvText(rows,ledger=false){
  const numericColumns=ledger?[0,4,8]:[0,4,5,6,7,8,9];
  const cell=(value,index)=>{let text=String(value??'');const numeric=numericColumns.includes(index)&&/^-?\d+(?:\.\d+)?$/.test(text);if(!numeric&&/^\s*[=+\-@]/.test(text))text="'"+text;return '"'+text.replace(/"/g,'""')+'"';};
  return rows.map(row=>row.map(cell).join(';')).join('\r\n');
}
function exportPaymentReport(ledger=false){
  const csv=paymentCsvText(paymentCsvRows(ledger),ledger);
  const url=URL.createObjectURL(new Blob(['\ufeff'+csv],{type:'text/csv;charset=utf-8'}));
  const link=document.createElement('a');link.href=url;link.download=`${ledger?'movimentos':'conferencia'}-pagamentos-${licenseYear}.csv`;link.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
}
document.addEventListener('input',event=>{
  if(event.target.matches('[data-payment-count]')){
    const field=event.target,method=paymentMethods[Number(field.dataset.paymentCount)];
    currentPaymentCounts()[method]=field.value;
    field.setCustomValidity(countedCents(field.value)===null?'Indique um valor com até duas casas decimais.':'');
    updatePaymentComparison();
  }
});
