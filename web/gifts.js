let giftYear=null, giftSearch='', giftStatus='all', giftRenewing='all', giftEligibilityFilter='eligible';
const giftStatuses={pending:'Por entregar pelo clube',delivered:'Entregue pelo clube',declined:'Recusada pelo associado',not_applicable:'Não aplicável'};
const campaignName=year=>state.gift_campaigns.find(c=>c.year===year)?.gift_name||'';
const giftRecord=(personId,year)=>state.gifts.find(g=>g.person_id===Number(personId)&&g.year===Number(year));
const giftEligibility=(personId,year)=>state.gift_eligibility.find(e=>e.person_id===Number(personId)&&e.year===Number(year))||{eligible:false,source:'Quota por confirmar',fee_cents:0,paid_cents:0,evidence:[]};
function giftBadge(status){return `<span class="gift-status ${status}">${giftStatuses[status]}</span>`;}
function giftRows(year){return state.people.map(person=>({person,record:giftRecord(person.id,year),eligibility:giftEligibility(person.id,year),renewing:state.applications.some(a=>a.person_id===person.id&&a.year===year&&!a.cancelled_at)}));}
function giftPaymentNote(e){return e.evidence.length?e.evidence.map(x=>`${esc(x.source)}: ${money(x.paid_cents)} pagos / quota ${money(x.fee_cents)}`).join('<br>'):'Sem pagamento de quota confirmado neste ano.';}
function renderGifts(){
  if(giftYear===null)giftYear=licenseYear;
  const rows=giftRows(giftYear),eligible=rows.filter(r=>r.eligibility.eligible),delivered=eligible.filter(r=>r.record?.status==='delivered').length,pending=eligible.filter(r=>!r.record||r.record.status==='pending').length;
  const review=rows.filter(r=>!r.eligibility.eligible&&r.record?.status==='delivered').length;
  $('#content').innerHTML=pageHeading('Ofertas do clube','O clube oferece uma lembrança anual aos associados com a quota anual paga.',button('Definir oferta do clube','gift-campaign','','primary'))+
    `<div class="metrics gift-metrics">${metric('Associados elegíveis',eligible.length,`Quota paga · ${giftYear}`)}${metric('Entregues pelo clube',delivered,'Entre os associados elegíveis')}${metric('Por entregar pelo clube',pending,'Apenas associados elegíveis')}</div>
    ${review?`<div class="notice">${review} entrega(s) anterior(es) sem elegibilidade atual. Consulte “Entregas a rever” para verificar os pagamentos. O histórico de entrega foi preservado.</div>`:''}
    <div class="panel"><h2>${esc(campaignName(giftYear))||'Oferta do clube por definir'}</h2><p class="gift-note">Elegível após pagar pelo menos a quota anual positiva, mesmo com a licença ainda por liquidar. O pagamento não confirma a entrega do presente.</p>
    <div class="toolbar gift-toolbar"><label>Ano<span class="year-picker"><input type="number" id="gift-year" min="2000" max="2100" value="${giftYear}" aria-label="Ano das ofertas">${button('Ver ano','gift-year-apply')}</span></label>
    <label class="grow">Associado<input id="gift-search" type="search" placeholder="Pesquisar nome ou alcunha…" value="${esc(giftSearch)}" aria-label="Pesquisar ofertas"></label>
    <label>Elegibilidade<select id="gift-eligibility">${[['eligible','Quota paga — elegíveis'],['unpaid','Quota por confirmar'],['review','Entregas a rever'],['all','Todos os registos']].map(([v,l])=>`<option value="${v}" ${giftEligibilityFilter===v?'selected':''}>${l}</option>`).join('')}</select></label>
    <label>Entrega<select id="gift-status" aria-label="Filtrar estado da oferta"><option value="all">Todos os estados</option>${Object.entries(giftStatuses).map(([v,l])=>`<option value="${v}" ${giftStatus===v?'selected':''}>${l}</option>`).join('')}</select></label>
    <label>Licenciamento<select id="gift-renewing" aria-label="Filtrar por processo de licença"><option value="all">Com e sem licença</option><option value="yes" ${giftRenewing==='yes'?'selected':''}>Com processo neste ano</option><option value="no" ${giftRenewing==='no'?'selected':''}>Sem processo neste ano</option></select></label>
    ${button('Exportar lista CSV','gift-export')}</div><div id="gift-results"></div></div>`;
  renderGiftResults();
}
function filteredGifts(){const term=giftSearch.toLocaleLowerCase('pt');return giftRows(giftYear).filter(r=>
  [r.person.name,r.person.nickname].join(' ').toLocaleLowerCase('pt').includes(term)&&
  (giftEligibilityFilter==='all'||(giftEligibilityFilter==='eligible'?r.eligibility.eligible:giftEligibilityFilter==='unpaid'?!r.eligibility.eligible:!r.eligibility.eligible&&r.record?.status==='delivered'))&&
  (giftStatus==='all'||(r.record?.status||(r.eligibility.eligible?'pending':'not_applicable'))===giftStatus)&&
  (giftRenewing==='all'||r.renewing===(giftRenewing==='yes')));}
function renderGiftResults(){const rows=filteredGifts();$('#gift-results').innerHTML=rows.length?
  `<p class="gift-note">${rows.length} associado(s) nesta lista. Oferta do clube · ${giftYear}</p><div class="table-wrap"><table><thead><tr><th>Associado / quota</th><th>Oferta do clube / variante</th><th>Entrega pelo clube</th><th>Associado / representante que recebeu</th><th></th></tr></thead><tbody>${rows.map(({person:p,record:g,eligibility:e})=>`<tr><td><strong>${esc(p.name)}</strong><small class="row-note">${e.eligible?'Elegível — quota paga':'Não elegível — quota por confirmar'}<br>${giftPaymentNote(e)}</small></td><td>${esc(g?.gift_name||campaignName(giftYear))||'Por definir'}<small class="row-note">${esc(g?.variant)}</small></td><td>${g?giftBadge(g.status):e.eligible?giftBadge('pending'):'Não aplicável enquanto a quota não estiver paga'}<small class="row-note">${esc(portugueseDate(g?.delivered_date))}</small></td><td>${esc(g?.collected_by)||'—'}</td><td>${e.eligible||g?button(g?.status==='delivered'?'Ver / corrigir entrega':'Registar oferta do clube','gift-person',p.id,'small'):''} ${button('Quota anual','club-fee-payment',p.id,'small')}</td></tr>`).join('')}</tbody></table></div>`:'<div class="empty">Nenhum associado corresponde aos filtros. Para confirmar quotas sem licença, escolha “Quota por confirmar”.</div>';}
function giftCampaignForm(){modal(`Oferta do clube · ${giftYear}`,`<form id="gift-campaign-form"><input name="year" type="hidden" value="${giftYear}">${input('gift_name','Presente oferecido pelo clube',campaignName(giftYear))}<p class="audit-note">Exemplo: t-shirt oferecida pelo clube aos associados com quota paga. Alterar a campanha preserva os presentes já registados.</p>${footer('Guardar oferta do clube')}</form>`);$('[name=gift_name]').required=true;}
function giftForm(personId,year=giftYear){
  const p=state.people.find(p=>p.id===Number(personId)),g=giftRecord(personId,year)||{},e=giftEligibility(personId,year);
  const statuses=e.eligible?Object.entries(giftStatuses):[['not_applicable','Não aplicável — quota por confirmar']];
  modal(`Oferta do clube · ${year} · ${p.name}`,`<p class="notice ${e.eligible?'info':''}">${e.eligible?'Elegível: quota anual paga.':'Quota por confirmar. Confirme o pagamento antes de registar a entrega.'}<br>${giftPaymentNote(e)}</p>
    ${!e.eligible&&g.status==='delivered'?`<p class="notice">Entrega histórica preservada: ${esc(portugueseDate(g.delivered_date))} · ${esc(g.collected_by)}. Confirme a quota ou corrija o registo se necessário.</p>`:''}
    <form id="gift-form"><input name="person_id" type="hidden" value="${p.id}"><input name="year" type="hidden" value="${year}"><input name="version" type="hidden" value="${g.version||0}"><div class="fields">
    ${input('gift_name','Presente oferecido pelo clube',g.gift_name||campaignName(year),'text','full')}${input('variant','Tamanho / variante',g.variant)}${select('status','Entrega do clube ao associado',statuses,e.eligible?g.status||'pending':'not_applicable')}
    ${input('delivered_date','Data em que o clube entregou o presente',g.delivered_date,'date')}${input('collected_by','Associado / representante que recebeu',g.collected_by)}${input('notes','Notas',g.notes,'text','full')}</div>
    <p class="audit-note">Uma oferta do clube por associado e ano. O pagamento da quota e a entrega do presente são registos separados.</p>${footer('Guardar oferta do clube')}</form>`);
  $('[name=gift_name]').required=true;syncGiftDelivery(false);
}
function syncGiftDelivery(prefill=true){
  const form=$('#gift-form');if(!form)return;const delivered=form.elements.status.value==='delivered';
  for(const name of ['delivered_date','collected_by']){form.elements[name].disabled=!delivered;form.elements[name].required=delivered;if(!delivered)form.elements[name].value='';}
  if(delivered&&prefill){if(!form.elements.delivered_date.value)form.elements.delivered_date.value=portugueseDate(today());if(!form.elements.collected_by.value)form.elements.collected_by.value=state.people.find(p=>p.id===Number(form.elements.person_id.value)).name;}
}
function giftForApplication(a){const g=giftRecord(a.person_id,a.year),e=giftEligibility(a.person_id,a.year);return `<div class="section-title">Oferta do clube ao associado · ${a.year}</div><p class="gift-note">${e.eligible?'Elegível — quota anual paga.':'Não elegível: pagamento da quota anual por confirmar.'}</p>${g?`<div class="detail-line"><span>${esc(g.gift_name)}</span>${giftBadge(g.status)}</div>`:e.eligible?giftBadge('pending'):''}${e.eligible||g?button('Consultar oferta do clube','gift-application',a.id):''}<p class="audit-note">Uma oferta por associado e ano, após pagar pelo menos a quota anual. Entrega confirmada separadamente.</p>`;}
function clubFeeForm(personId,year=licenseYear){
  const p=state.people.find(p=>p.id===personId),payments=state.club_fee_payments.filter(x=>x.person_id===personId&&x.year===year);
  modal(`Só quota do clube · ${year} · ${p.name}`,`<p class="notice info">Esta renovação é apenas da quota anual. Não cria licença, não exige atestado, fotografia ou documentos assinados e não gera formulários, portes ou valores para a FPVL.</p><p class="audit-note">Não registe novamente pagamentos já incluídos num processo de licença.</p>
    ${payments.map(x=>`<div class="detail-line"><span>${esc(portugueseDate(x.paid_date))} · ${esc(x.method)} · ${esc(x.reference)}</span><strong>${money(x.amount_cents)}</strong>${paymentMethodButton('quota',x.id)}</div>`).join('')}
    <form id="club-fee-form"><input type="hidden" name="person_id" value="${personId}"><input type="hidden" name="year" value="${year}"><div class="fields">${input('fee','Quota anual devida (€)',payments.length?payments[0].fee_cents/100:state.settings.default_club_fee_lp,'number')}${input('amount','Pagamento (€), negativo para estorno','','number')}${input('paid_date','Data do pagamento',today(),'date')}${select('method','Método',['Transferência','Numerário','MB WAY','Outro'].map(v=>[v,v]))}${input('reference','Referência do pagamento','','text','full')}</div>${footer('Registar pagamento da quota')}</form>`);
  const fee=$('#club-fee-form [name=fee]');fee.min='0.01';fee.required=true;fee.readOnly=!!payments.length;
  $('#club-fee-form [name=amount]').required=true;
}
function exportGifts(){
  const cell=v=>{let s=String(v??'');if(/^[\s]*[=+\-@]/.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"';};
  const rows=[['Ano','Associado destinatário','Elegível','Motivo / origem','Oferta do clube','Variante','Entrega pelo clube','Data de entrega','Associado / representante que recebeu','Notas'],...filteredGifts().map(({person:p,record:g,eligibility:e})=>[giftYear,p.name,e.eligible?'Sim':'Não',e.source,g?.gift_name||campaignName(giftYear),g?.variant,g?giftStatuses[g.status]:e.eligible?giftStatuses.pending:'Quota por confirmar',portugueseDate(g?.delivered_date),g?.collected_by,g?.notes])];
  const url=URL.createObjectURL(new Blob(['\ufeff'+rows.map(r=>r.map(cell).join(';')).join('\r\n')],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=`ofertas-do-clube-${giftYear}.csv`;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
}
