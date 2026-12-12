'use strict';
const token = document.querySelector('meta[name="club-token"]').content;
const $ = s => document.querySelector(s);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money = cents => new Intl.NumberFormat('pt-PT', {style:'currency',currency:'EUR'}).format(cents / 100);
const today = () => {const d=new Date();return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;};
let state, view = 'overview', search = '', filter = 'all', lastStateRefresh=null;
async function api(path, data) {
  const response = await fetch(path, {method:data === undefined ? 'GET' : 'POST', headers:{'X-Club-Token':token,'Content-Type':'application/json'}, ...(data === undefined ? {} : {body:JSON.stringify(data)})});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'Não foi possível concluir a operação.');
  return result;
}
function notify(text, error=false) { $('#message').textContent=text; $('#message').className=error?'error':''; }
async function reload(){state=await api('/api/state');lastStateRefresh=new Date();render();}
const button = (label, action, id='', cls='') => {
  const tone=['cancel-application','delete-application'].includes(action)?'danger':['person','edit-application','refresh-application-person'].includes(action)?'edit':['new-application','person-application','new-person','reopen-application','new-quota','start-license'].includes(action)?'create':'';
  if(action==='close')return `<button type="button" class="btn icon-close ${cls}" data-action="close" aria-label="Fechar" title="Fechar">×</button>`;
  return `<button type="button" class="btn ${cls} ${tone}" data-action="${action}" data-id="${id}">${esc(label)}</button>`;
};
function status(a) {
  if(a.cancelled_at) return ['Cancelado','cancelled'];
  if(a.card_delivered_date) return ['Entregue','gray'];
  if(a.card_received_date) return ['Pronto a entregar','blue'];
  if(a.batch) return ['Na federação','blue'];
  return a.blockers.length ? ['Por completar','amber'] : ['Pronto a enviar',''];
}
function badge(a){const [label,cls]=status(a);return `<span class="badge ${cls}">${label}</span>`;}
function pageHeading(title, subtitle, actions=''){return `<div class="topline"><div><div class="eyebrow">${esc(state.settings.club_short_name||state.settings.club_name||'CLUB MANAGER')}</div><h1>${title}</h1><div class="subtle">${subtitle}</div></div><div class="actions">${actions}</div></div>`;}
function metric(label,value,detail){return `<div class="metric"><div class="label">${label}</div><strong>${value}</strong><small>${detail}</small></div>`;}
function applicationTable(apps, selection=false){return apps.length ? `<div class="table-wrap"><table><thead><tr>${selection?'<th>Enviar</th>':''}<th>Associado / processo</th><th>Licença</th><th>Situação</th><th class="money">Saldo</th><th></th></tr></thead><tbody>${apps.map(a=>`<tr>${selection?`<td><input aria-label="Selecionar processo ${a.id}" type="checkbox" class="batch-select" value="${a.id}" ${a.blockers.length||a.batch?'disabled':''}></td>`:''}<td><strong>${esc(a.snapshot.name)}</strong><small class="row-note">Processo #${a.id} · ${a.year}</small></td><td><span class="badge gray">${a.kind}</span></td><td>${badge(a)}${!a.cancelled_at&&!a.batch&&a.blockers.length?`<small class="row-note">${a.blockers.length} pendência(s)</small>`:''}</td><td class="money">${a.cancelled_at?'—':money(a.balance_cents)}</td><td>${button('Abrir','application',a.id,'small')}</td></tr>`).join('')}</tbody></table></div>`:'<div class="empty">Ainda não existem processos nesta vista.</div>';}
function render(){
  renderSeasonSelector();
  applyClubSettings();
  document.querySelectorAll('[data-view]').forEach(el=>el.classList.toggle('active',el.dataset.view===view));
  const a=applicationsForYear(state.applications,licenseYear).filter(a=>view!=='overview'||!a.cancelled_at), p=state.people;
  if(view==='quotas'){
    renderQuotas();
  } else if(view==='annual'){
    renderAnnual();
  } else if(view==='overview'){
    const unpaid=a.filter(x=>x.balance_cents>0), ready=a.filter(x=>!x.batch&&!x.blockers.length), cards=a.filter(x=>x.card_received_date&&!x.card_delivered_date);
    $('#content').innerHTML=pageHeading('Época '+licenseYear,'Dos primeiros dados à entrega do cartão.',button('Novo processo','new-application','','primary'))+seasonFormNotice()+
      `<div class="metrics">${metric('Associados registados',p.length,'Base de dados do clube')}${metric('Processos de licenciamento',a.length,'Pilotos e alunos · '+licenseYear)}${metric('Por receber',money(unpaid.reduce((n,x)=>n+x.balance_cents,0)),`${unpaid.length} processo(s) com saldo em dívida`)}${metric('Cartões para entregar',cards.length,'Recebidos da federação')}</div>`+
      `<div class="panel"><div class="panel-heading"><h2>O percurso das licenças</h2><span class="subtle tiny">${ready.length} pronto(s) para o próximo envio</span></div><div class="pipeline">${[['Preparação',a.filter(x=>!x.batch).length],['Na FPVL',a.filter(x=>x.batch&&!x.card_received_date).length],['Cartões recebidos',cards.length],['Entregues',a.filter(x=>x.card_delivered_date).length]].map(([t,n])=>`<div class="stage"><strong>${n}</strong><span>${t}</span></div>`).join('')}</div></div>`+
      `<div class="grid-two"><div class="panel"><div class="panel-heading"><h2>Processos recentes</h2>${button('Ver todos','go-applications','','small')}</div>${applicationTable(a.slice(0,5))}</div><div class="panel"><h2>Próximas ações</h2><div class="progress-row"><span>Completar dados e documentos</span><strong>${a.filter(x=>!x.batch&&x.blockers.length).length}</strong></div><div class="progress-row"><span>Enviar à federação</span><strong>${ready.length}</strong></div><div class="progress-row"><span>Entregar cartões</span><strong>${cards.length}</strong></div>${!p.length?`<p class="subtle">Comece por pré-visualizar a importação do seu Excel.</p>${button('Importar associados','go-settings','','primary')}`:'<p class="audit-note">Os pagamentos, documentos e cartões são acompanhados separadamente em cada processo.</p>'}</div></div>`;
  } else if(view==='people'){
    $('#content').innerHTML=pageHeading('Associados','Dados pessoais, contactos e qualificações.',button('Novo associado','new-person','','primary'))+
      `<div class="panel"><div class="toolbar"><input id="search" placeholder="Pesquisar nome, alcunha, NIF ou licença…" aria-label="Pesquisar associados" value="${esc(search)}"></div><div id="results"></div></div>`;
    renderResults();
  } else if(view==='applications'){
    $('#content').innerHTML=pageHeading('Licenças '+licenseYear,'Prepare os formulários e acompanhe cada renovação desta época.',button('Exportar CSV','export')+button('Novo processo','new-application','','primary'))+seasonFormNotice()+
      `<div class="panel"><div class="toolbar"><input id="search" placeholder="Pesquisar associado ou número de processo…" aria-label="Pesquisar processos" value="${esc(search)}"><select id="filter" class="filter" aria-label="Filtrar processos">${[['all','Todos os processos'],['draft','Por preparar'],['ready','Prontos a enviar'],['unpaid','Pagamento em falta'],['federation','Na federação'],['cards','Cartões para entregar'],['done','Entregues'],['cancelled','Cancelados']].map(([v,l])=>`<option value="${v}" ${filter===v?'selected':''}>${l}</option>`).join('')}</select>${button('Criar lote de envio','new-batch')}</div><div id="results"></div></div>`;
    renderResults();
  } else if(view==='gifts'){
    renderGifts();
  } else if(view==='payments'){
    renderPayments();
  } else if(view==='batches'){
    $('#content').innerHTML=pageHeading('Envios à FPVL · '+licenseYear,'Lotes com processos da época selecionada. Os valores de cada lote incluem todos os seus processos, mesmo de outras épocas.',button('Selecionar processos','go-applications','','primary'))+state.batches.filter(b=>a.some(x=>x.batch?.id===b.id)).map(b=>`<div class="panel"><div class="panel-heading"><h2>${esc(b.name)}</h2><span class="subtle">${esc(portugueseDate(b.sent_date))} · ${esc(b.reference)}</span></div><div class="detail-line"><span>Federação: previsto / pago / saldo</span><strong>${money(b.expected_cents)} / ${money(b.paid_cents)} / ${money(b.balance_cents)}</strong></div><p>${button('Pagamentos à federação','federation-payment',b.id,'small')}</p>${applicationTable(a.filter(x=>x.batch?.id===b.id))}</div>`).join('')+(!a.some(x=>x.batch)?'<div class="panel empty">Ainda não existem envios nesta época.</div>':'');
  } else {
    $('#content').innerHTML=pageHeading('Importação e definições','Configure o clube e mantenha uma cópia dos seus registos.')+
      `<div class="grid-two"><div class="panel"><h2>Importar base de associados</h2><p class="subtle">Lê a folha PILOTOS do ficheiro de Excel fornecido. Os dados pessoais são importados sem executar macros.</p><div class="notice">As opções anuais, quotas calculadas e totais antigos não são importados como pagamentos ou pedidos confirmados. Existem fórmulas com referências partidas.</div>${button('Pré-visualizar importação','preview-import','','primary')}<div id="import-preview"></div></div><div class="panel"><h2>Configuração do clube</h2>${clubSettingsForm()}</div></div><div class="panel"><h2>Cópia de segurança</h2><p class="subtle">O ZIP inclui os associados, processos, movimentos, lotes, histórico e documentos anexados. O ZIP também inclui a biblioteca de formulários. Guarde o Excel original em separado.</p>${button('Descarregar base de dados','backup')}<p class="audit-note">Protótipo local para um computador. Acesso por vários administradores exige autenticação e alojamento antes de utilização em rede.</p></div>`;

  }
  if(view==='overview'&&!state.settings.club_name)$('#content').insertAdjacentHTML('afterbegin',`<div class="notice info">Bem-vindo. Defina primeiro o nome, os logótipos e os valores predefinidos deste clube. ${button('Configurar clube','go-settings','','small')}</div>`);
}
function renderResults(){
  const term=search.toLocaleLowerCase('pt');
  if(view==='people'){
    const people=state.people.filter(p=>[p.name,p.nickname,p.nif,p.license_number].join(' ').toLocaleLowerCase('pt').includes(term));
    $('#results').innerHTML=people.length?`<div class="table-wrap"><table><thead><tr><th>Nome</th><th>Contacto</th><th>Licença / nível</th><th></th></tr></thead><tbody>${people.map(p=>`<tr><td><strong>${esc(p.name)}</strong><small class="row-note">${esc(p.nickname)}</small></td><td>${esc(p.email)}<small class="row-note">${esc(p.mobile)}</small></td><td>${esc(p.license_number)||'—'}<small class="row-note">Nível ${esc(p.level)||'—'}</small></td><td>${button('Editar','person',p.id,'small')} ${button('Novo processo','person-application',p.id,'small')}</td></tr>`).join('')}</tbody></table></div>`:'<div class="empty">Nenhum associado encontrado. Importe o Excel ou crie um registo.</div>';
  }else{
    const match=x=>(filter==='all'||filter==='cancelled'||!x.cancelled_at)&&({all:true,cancelled:!!x.cancelled_at,draft:!x.batch,ready:!x.batch&&!x.blockers.length,unpaid:x.balance_cents>0,federation:x.batch&&!x.card_received_date,cards:x.card_received_date&&!x.card_delivered_date,done:!!x.card_delivered_date}[filter]);
    $('#results').innerHTML=applicationTable(applicationsForYear(state.applications,licenseYear).filter(x=>(x.snapshot.name+' '+x.id).toLocaleLowerCase('pt').includes(term)&&match(x)),true);
  }
}
function input(name,label,value='',type='text',cls=''){const isDate=type==='date';return `<label class="${cls}">${esc(label)}<input name="${name}" type="${isDate?'text':type}" ${isDate?'data-portuguese-date placeholder="dd/mm/aaaa" inputmode="numeric" maxlength="10" aria-description="Data no formato dia/mês/ano"':''} ${type==='number'?'step="0.01"':''} value="${esc(isDate?portugueseDate(value):value)}"></label>`;}
function select(name,label,options,value=''){return `<label>${label}<select name="${name}">${options.map(([v,l])=>`<option value="${esc(v)}" ${String(v)===String(value)?'selected':''}>${esc(l)}</option>`).join('')}</select></label>`;}
function check(name,label,checked=false){return `<label class="check"><input type="checkbox" name="${name}" ${checked?'checked':''}>${label}</label>`;}
function modal(title,content){$('#modal-content').innerHTML=`<div class="modal-title"><h2>${esc(title)}</h2>${button('Fechar','close','','small')}</div><div id="modal-error" role="alert"></div>${content}`;if(!$('#modal').open)$('#modal').showModal();}
function footer(label='Guardar'){return `<div class="modal-footer">${button('Cancelar','close')}<button class="btn primary" type="submit">${label}</button></div>`;}
const labels={name:'Nome completo',nickname:'Alcunha',membership_number:'Número de associado',membership_status:'Estado de associado',role:'Perfil (associado / piloto / aluno)',birth_date:'Data de nascimento',nationality:'Nacionalidade',sex:'Sexo (modelo FPVL)',education:'Habilitações',profession:'Profissão',address:'Morada',postal_code:'Código postal',city:'Localidade',document_type:'Tipo de documento',document_number:'Número do documento',document_issued:'Data de emissão',document_expiry:'Validade do documento',nif:'NIF',home_phone:'Telefone de casa',work_phone:'Telefone de trabalho',mobile:'Telemóvel',fax:'Fax',email:'Email',level:'Nível de piloto',license_number:'Número de licença',tandem:'Bi-lugar',instructor_status:'Estagiário / Nacional',endorsement1:'Averbamento 1',endorsement2:'Averbamento 2',endorsement3:'Averbamento 3',notes:'Notas'};
function personForm(id){const p=state.people.find(x=>x.id===Number(id))||{};modal(p.id?'Editar associado':'Novo associado',`<form id="person-form"><input name="id" type="hidden" value="${p.id||''}"><div class="fields">${state.person_fields.map(key=>key==='sex'?select(key,labels[key],[['','Por preencher'],['Masculino','Masculino'],['Feminino','Feminino']],p[key]):key==='document_type'?select(key,labels[key],[['','Por preencher'],['Cartão Cidadão','Cartão Cidadão'],['Passaporte','Passaporte'],['Outro','Outro']],p[key]):input(key,labels[key],p[key]||'',key.includes('date')||key==='document_issued'||key==='document_expiry'?'date':key==='email'?'email':'text',key==='name'||key==='address'||key==='notes'?'full':'')).join('')}</div><p class="audit-note">Guardar alterações não modifica fichas já preparadas. Antes do envio, volte a guardar o processo para atualizar a cópia dos dados.</p>${footer()}</form>`);}
function renderOptions(a){
  const kind=$('[name=kind]').value;
  $('#options').innerHTML=currentFormCatalog()[kind].map(x=>`<div class="option"><label><input type="checkbox" name="options" value="${x.id}" ${a.kind===kind&&a.options.includes(x.id)?'checked':''}>${esc(x.label)}</label><span>${money(x.cents)}</span></div>`).join('');
  $('#student-fields').innerHTML=kind==='LA'?`<div class="section-title">Formação do aluno</div><div class="fields">${input('discovery','Como conheceu a modalidade?',a.discovery,'text','full')}${input('instructor','Instrutor responsável',a.instructor)}${input('instructor_license','Licença do instrutor',a.instructor_license)}${input('course_start','Início do curso',a.course_start,'date')}${input('theory_exam','Exame teórico',a.theory_exam,'date')}${input('practical_exam','Exame prático',a.practical_exam,'date')}</div>`:'';
  estimate();
}
function currentFormCatalog(){const id=$('[name=template_package]')?.value||state.form_package.id;return state.catalogs[id]||state.catalog;}
function estimate(){const kind=$('[name=kind]')?.value;if(!kind)return;const options=[...document.querySelectorAll('[name=options]:checked')].map(el=>el.value);const fee=Number($('[name=club_fee]').value||0);$('#estimated-total').textContent=money(currentFormCatalog()[kind].filter(x=>options.includes(x.id)).reduce((n,x)=>n+x.cents,0)+Math.round(fee*100)+shippingAmount());}
async function download(path,name){const res=await fetch(path,{headers:{'X-Club-Token':token}});if(!res.ok){const e=await res.json();throw new Error(e.error);}const url=URL.createObjectURL(await res.blob());const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);}
async function action(name,id){
  if(name==='payment-method'){const [source,paymentId]=id.split(':');return paymentMethodForm(source,Number(paymentId));}
  if(name==='payments-refresh'){await reload();notify('Totais de pagamentos atualizados.');return;}
  if(name==='payments-export')return exportPaymentReport();
  if(name==='payments-ledger-export')return exportPaymentReport(true);
  if(name==='payments-period-clear'){paymentPeriod={from:'',to:''};renderPayments();return;}
  if(name==='payments-today'){paymentPeriod={from:today(),to:today()};renderPayments();return;}
  if(name==='medical-expiry-default')return syncMedicalDateDefault(true);
  if(name==='new-quota')return quotaStartForm(id?Number(id):null);
  if(name==='quota-payment')return clubFeeForm(Number(id),licenseYear);
  if(name==='quota-gift')return giftForm(Number(id),licenseYear);
  if(name==='quota-export')return exportQuotas();
  if(name==='start-license')return applicationForm(null,id?Number(id):undefined);
  if(name==='medical-details'){const a=state.applications.find(x=>x.id===Number(id));showWizard(a);setWizardStep(3);return;}
  if(name==='license-year-apply')return selectLicenseYear($('#license-year').value);
  if(name==='refresh-application-person'){
    const a=state.applications.find(a=>a.id===Number(id));
    await api('/api/applications/refresh-person',{id:a.id,version:a.version});await reload();applicationForm(a.id);notify('Dados do associado atualizados na ficha. Gere novamente o PDF.');return;
  }
  if(name==='club-fee-payment')return clubFeeForm(Number(id),giftYear);
  if(name==='cancel-application')return cancellationForm(Number(id));
  if(name==='delete-application')return deletionForm(Number(id));
  if(name==='reopen-application'){
    const a=state.applications.find(a=>a.id===Number(id));
    await api('/api/applications/reopen',{id:a.id,version:a.version});await reload();applicationForm(a.id);notify('Processo reaberto.');return;
  }
  if(name==='annual-export')return downloadAnnual();
  if(name==='annual-import-commit')return commitAnnualBase();
  if(name==='renewal-base-apply')return applyRenewalBase();
  if(name==='gift-year-apply'){const year=Number($('#gift-year').value);if(!Number.isInteger(year)||year<2000||year>2100)throw new Error('Indique um ano entre 2000 e 2100.');giftYear=year;return renderGifts();}
  if(name==='gift-campaign')return giftCampaignForm();
  if(name==='gift-person')return giftForm(Number(id));
  if(name==='gift-application'){const a=state.applications.find(a=>a.id===Number(id));return giftForm(a.person_id,a.year);}
  if(name==='gift-export')return exportGifts();
  if(name==='wizard-next')return moveWizard(1);
  if(name==='wizard-back')return moveWizard(-1);
  if(name==='edit-application')return showWizard(state.applications.find(x=>x.id===Number(id)));
  if(name==='attachment-download'){const f=state.applications.flatMap(a=>a.attachments).find(x=>x.id===Number(id));return download(`/api/attachment?id=${id}`,f.original_name);}
  if(name==='close')return $('#modal').close();
  if(name.startsWith('go-')){view=name.slice(3);search='';filter='all';return render();}
  if(name==='new-person'||name==='person')return personForm(id);
  if(name==='new-application')return renewalChoice();
  if(name==='application')return applicationForm(id);
  if(name==='person-application')return renewalChoice(Number(id));
  if(name==='pdf'||name==='medical-pdf')return download(`/api/pdf?id=${id}${name==='medical-pdf'?'&kind=MED':''}`,`${name==='medical-pdf'?'MED':'licenca'}-${state.applications.find(a=>a.id===Number(id)).year}-${id}.pdf`);
  if(name==='export')return download('/api/export?year='+licenseYear,`processos-${licenseYear}.csv`);
  if(name==='backup')return download('/api/backup/full','club-backup-completo.zip');
  if(name==='federation-payment'){
    const b=state.batches.find(x=>x.id===Number(id));
    modal(`Pagamentos FPVL · ${b.name}`,`<p class="subtle">Registe transferências já efetuadas. Esta ação apenas regista o movimento.</p><div class="detail-line"><span>Previsto / pago / saldo</span><strong>${money(b.expected_cents)} / ${money(b.paid_cents)} / ${money(b.balance_cents)}</strong></div>${b.payments.map(p=>`<div class="detail-line"><span>${esc(portugueseDate(p.paid_date))} · ${esc(p.reference)}</span><strong>${money(p.amount_cents)}</strong></div>`).join('')}<form id="federation-payment-form"><input type="hidden" name="batch_id" value="${b.id}"><div class="fields">${input('amount','Valor transferido (€), negativo para estorno','','number')}${input('paid_date','Data',today(),'date')}${input('reference','Referência do comprovativo','','text','full')}</div>${footer('Registar pagamento')}</form>`);
  }
  if(name==='preview-import'){
    const p=await api('/api/import/preview');
    $('#import-preview').innerHTML=`<div class="section-title">${p.count} registos encontrados</div><p class="subtle">${p.diagnostics.legacy_formula_errors} células com erros/referências partidas. ${p.diagnostics.duplicate_nif_groups} grupo(s) de NIF repetido.</p><p class="subtle">Nacionalidade e sexo não existem nas colunas mapeadas e ficam por preencher.</p><div class="notice">Cada linha com nome será importada como registo separado. NIF repetidos precisam de revisão. Repetir a importação ignora linhas já importadas e preserva as suas edições. Não reordene a folha entre importações.</div>${button('Importar registos','commit-import',p.sha256,'primary')}`;
  }
  if(name==='commit-import'){const result=await api('/api/import/commit',{sha256:id});await reload();notify(`${result.added} associado(s) importado(s). ${result.skipped} linha(s) já importada(s).`);}
  if(name==='new-batch'){
    const ids=[...document.querySelectorAll('.batch-select:checked')].map(el=>Number(el.value));
    if(!ids.length)throw new Error('Selecione os processos prontos a enviar através das caixas da tabela.');
    modal('Registar envio à federação',`<p class="subtle">${ids.length} processo(s) selecionado(s). Registe este lote depois de efetuar o envio. A aplicação não envia documentos automaticamente.</p><form id="batch-form"><input type="hidden" name="ids" value="${ids.join(',')}"><div class="fields">${input('name','Nome do lote','','text','full')}${input('sent_date','Data do envio',today(),'date')}${input('reference','Referência do envio / transferência')}</div>${footer('Registar envio')}</form>`);
  }
}
document.addEventListener('click',async event=>{
  const nav=event.target.closest('[data-view]');if(nav){view=nav.dataset.view;search='';filter='all';notify('');render();return;}
  const el=event.target.closest('[data-action]');if(!el)return;el.disabled=true;
  try{await action(el.dataset.action,el.dataset.id);}catch(e){if($('#modal').open)$('#modal-error').textContent=e.message;else notify(e.message,true);}finally{el.disabled=false;}
});
document.addEventListener('input',event=>{if(event.target.matches('[data-portuguese-date]'))dateInputValue(event.target);if(event.target.id==='gift-search'){giftSearch=event.target.value;renderGiftResults();}if(event.target.id==='search'){search=event.target.value;renderResults();}if(['club_fee','shipping_fee'].includes(event.target.name))estimate();});
document.addEventListener('keydown',event=>{if(event.target.id==='license-year'&&event.key==='Enter'){event.preventDefault();try{selectLicenseYear(event.target.value);}catch(e){notify(e.message,true);}}});
document.addEventListener('change',event=>{
  if(event.target.matches('[data-portuguese-date]')){const iso=dateInputValue(event.target);if(iso)event.target.value=portugueseDate(iso);}
  if(event.target.name==='medical_date')syncMedicalDateDefault();
  if(event.target.name==='medical_expiry')event.target.dataset.autoDefault='false';
  if(event.target.name==='home_delivery')syncShipping();
  if(event.target.id==='gift-status'){giftStatus=event.target.value;renderGiftResults();}
  if(event.target.id==='gift-eligibility'){giftEligibilityFilter=event.target.value;renderGiftResults();}
  if(event.target.id==='gift-renewing'){giftRenewing=event.target.value;renderGiftResults();}
  if(event.target.name==='status'&&$('#gift-form'))syncGiftDelivery();
  if(event.target.name==='person_id'&&$('#renewal-personal'))wizardPersonal();
    if(event.target.id==='annual-base-file')clearAnnualPreview();
  if(event.target.id==='filter'){filter=event.target.value;renderResults();}
  if(event.target.name==='kind'){renderOptions({kind:event.target.value,options:[],discovery:'',instructor:state.settings.default_instructor,instructor_license:state.settings.default_instructor_license});$('[name=club_fee]').value=state.settings['default_club_fee_'+event.target.value.toLowerCase()];estimate();renderRenewalBases();}
  if(event.target.name==='options'){
    const selected=event.target,kind=$('[name=kind]').value;
    if(selected.checked&&currentFormCatalog()[kind].find(x=>x.id===selected.value)?.base)document.querySelectorAll('[name=options]').forEach(el=>{if(el!==selected&&currentFormCatalog()[kind].find(x=>x.id===el.value)?.base)el.checked=false;});
    estimate();
  }
});
document.addEventListener('submit',async event=>{
  event.preventDefault();const form=event.target;if(!validateDateFields(form))return;const data=Object.fromEntries(new FormData(form));form.querySelectorAll('[data-portuguese-date]').forEach(field=>{if(!field.disabled)data[field.name]=isoDate(field.value);});const submit=form.querySelector('[type=submit]');submit.disabled=true;
  try{
    if(form.getAttribute('id')==='quota-start-form'){clubFeeForm(Number(data.person_id),validLicenseYear(data.year));return;}
    if(form.getAttribute('id')==='deletion-form'){
      const result=await api('/api/applications/delete',{id:Number(data.id),version:Number(data.version),confirm_delete:form.elements.confirm_delete.checked});
      view='applications';filter='all';licenseYear=validLicenseYear(data.year);await reload();$('#modal').close();
      showWizard({person_id:Number(data.person_id),kind:data.kind});
      notify(result.cleanup_pending?`Processo eliminado. ${result.cleanup_pending} ficheiro(s) não puderam ser removidos da pasta attachments; consulte o histórico de eliminação.`:'Processo eliminado. Prepare agora o novo processo com os formulários atuais.',!!result.cleanup_pending);return;
    }
    if(form.getAttribute('id')==='payment-period-form'){applyPaymentPeriod(form);return;}
    if(form.getAttribute('id')==='payment-method-form'){
      const result=await api('/api/payments/method',{source:data.source,payment_id:Number(data.payment_id),expected_method:data.expected_method,method:data.method});
      await reload();
      if(view==='payments')$('#modal').close();
      else if(result.source==='license')applicationForm(result.application_id);
      else clubFeeForm(result.person_id,result.year);
      notify('Método de pagamento corrigido. Os totais por método foram atualizados.');return;
    }
      if(form.getAttribute('id')==='annual-import-form'){await previewAnnualBase(form);return;}
    if(form.getAttribute('id')==='club-fee-form'){await api('/api/club-fee-payments',data);if(view!=='gifts'){licenseYear=validLicenseYear(data.year);giftYear=licenseYear;try{localStorage.setItem('license-year',String(licenseYear));}catch{}view='quotas';}await reload();$('#modal').close();notify('Pagamento da quota registado. Elegibilidade da oferta atualizada.');return;}
    if(form.getAttribute('id')==='club-logo-form'){await uploadClubLogo(form);return;}
    if(form.getAttribute('id')==='attachment-form'){await uploadAttachment(form);return;}
    const routes={'cancellation-form':'/api/applications/cancel','person-form':'/api/people','settings-form':'/api/settings','application-form':'/api/applications','payment-form':'/api/payments','card-form':'/api/cards','batch-form':'/api/batches','federation-payment-form':'/api/federation-payments','gift-form':'/api/gifts','gift-campaign-form':'/api/gift-campaigns'};
    if(form.getAttribute('id')==='settings-form')data.default_disciplines=[...form.querySelectorAll('[name=default_disciplines]:checked')].map(el=>el.value);
    if(form.getAttribute('id')==='application-form')data.disciplines=[...form.querySelectorAll('[name=disciplines]:checked')].map(el=>el.value);
    if(form.getAttribute('id')==='application-form'){data.home_delivery=form.elements.home_delivery.checked;data.shipping_fee=data.home_delivery?form.elements.shipping_fee.value:'0.00';}
    if(form.getAttribute('id')==='application-form'){data.options=[...form.querySelectorAll('[name=options]:checked')].map(el=>el.value);data.year=Number(form.elements.year.value);['signed_form_received','photo_received','guardian_received'].forEach(k=>data[k]=form.elements[k].checked);data.person_updates={};personalKeys.forEach(k=>data.person_updates[k]=data['person_'+k]);}
    if(form.getAttribute('id')==='batch-form')data.ids=data.ids.split(',').map(Number);
    if(data.id)data.id=Number(data.id);else delete data.id;
    const result=await api(routes[form.getAttribute('id')],data);await reload();
    if(form.getAttribute('id')==='application-form'){
      const saved=state.applications.find(a=>a.id===result.id);
      if(saved.form_blockers.length){applicationForm(result.id);$('#modal-error').textContent='Processo guardado. A ficha não foi gerada. Preencha os campos obrigatórios: '+saved.form_blockers.join('; ');return;}
      await download(`/api/pdf?id=${result.id}`,`licenca-${saved.year}-${result.id}.pdf`);
    }
    if(['cancellation-form','payment-form','card-form','application-form'].includes(form.getAttribute('id'))){applicationForm(result.id||data.id||Number(data.application_id));}else if($('#modal').open)$('#modal').close();
    notify('Registo guardado.');
  }catch(e){if($('#modal').open)$('#modal-error').textContent=e.message;else notify(e.message,true);}finally{submit.disabled=false;}
});
reload().catch(e=>notify(e.message,true));
