// Each process is created explicitly for one selected associate and one season.
let renewalStep=0;
const scanLabels={signed_license:'Ficha final assinada e carimbada',medical:'Exame médico final assinado (obrigatório para envio)',guardian:'Autorização / Mod.06',photo:'Fotografia (opcional)',payment:'Comprovativo de pagamento',other:'Outro documento'};
const personalKeys=['name','birth_date','nationality','sex','address','postal_code','city','document_type','document_number','nif','education','profession','home_phone','mobile','work_phone','email','license_number'];
const disciplineNames=['Parapente','Paramotor','Asa Delta','Parakite'];
function modalityChoices(name,selected){return `<div class="modality-choices">${disciplineNames.map(v=>check(name,esc(v),selected.includes(v)).replace('type="checkbox"','type="checkbox" value="'+esc(v)+'"')).join('')}</div>`;}
function personalFields(p){return personalKeys.map(key=>key==='sex'?select('person_'+key,labels[key],[['','Por preencher'],['Masculino','Masculino'],['Feminino','Feminino']],p[key]):key==='document_type'?select('person_'+key,labels[key],[['','Por preencher'],['Cartão Cidadão','Cartão Cidadão'],['Passaporte','Passaporte'],['Outro','Outro'],...(!['','Cartão Cidadão','Passaporte','Outro'].includes(p[key]||'')?[[p[key],p[key]]]:[])],p[key]):input('person_'+key,labels[key],p[key]||'',key==='birth_date'?'date':key==='email'?'email':'text',key==='name'||key==='address'?'full':'')).join('');}
function wizardPersonal(){
  const p=state.people.find(x=>x.id===Number($('[name=person_id]').value))||{};
  $('#renewal-personal').innerHTML=personalFields(p);
  renderRenewalBases();
}
function showWizard(a={}){
  if(!state.people.length){notify('Importe ou crie primeiro um associado.',true);return;}
  if(a.batch||a.cancelled_at){applicationForm(a.id);return;}
  const selectedPackage=a.id?state.form_packages.find(p=>p.id===a.template_package):selectedFormPackage();
  if(!selectedPackage)throw new Error(`Não existem formulários e preços validados para ${licenseYear}. Adicione o conjunto oficial deste ano antes de preparar a licença.`);
  const selectedDisciplines=a.disciplines||(a.discipline?a.discipline.split(' / '):state.settings.default_disciplines);
  const proposedShipping=a.home_delivery?a.shipping_fee:state.settings.default_shipping_fee;
  a={kind:'LP',year:licenseYear,template_package:selectedPackage.id,person_id:'',options:['renew'],discipline:state.settings.default_discipline,club_fee:state.settings.default_club_fee_lp,instructor:state.settings.default_instructor,instructor_license:state.settings.default_instructor_license,...a};
  renewalStep=0;
  modal(a.id?`Rever preparação · processo #${a.id} · ${a.year}`:`Preparar renovação / emissão · ${a.year}`,`
    <p class="subtle">Escolha apenas o associado que vai renovar ou pedir uma licença. Cada processo é independente.</p>
    <ol class="wizard-steps" aria-label="Etapas de preparação"><li>1. Associado</li><li>2. Dados pessoais</li><li>3. Opções e quota</li><li>4. Total e ficha</li></ol>
    <form id="application-form">
      <input type="hidden" name="id" value="${a.id||''}"><input type="hidden" name="version" value="${a.version||''}">
      <input type="hidden" name="year" value="${a.year}"><input type="hidden" name="template_package" value="${esc(a.template_package)}">
      <fieldset data-renewal-step="0"><legend>Quem está a renovar?</legend><div class="fields">
        ${a.id?`<input type="hidden" name="person_id" value="${a.person_id}"><label>Associado<strong>${esc(a.person.name)}</strong></label>`:select('person_id','Associado',[['','Escolha o associado que vai renovar…'],...state.people.map(p=>[p.id,p.name])],a.person_id)}
        ${a.id?`<input name="kind" type="hidden" value="${a.kind}"><label>Tipo<strong>${a.kind}</strong></label>`:select('kind','Tipo de licença',[['LP','LP · Piloto'],['LA','LA · Aluno']],a.kind)}
        <fieldset class="full modality-group"><legend>Modalidades (pode selecionar várias)</legend>${modalityChoices('disciplines',selectedDisciplines)}</fieldset><label>Época<input value="${a.year}" disabled></label>
      </div><div id="renewal-base-choices"></div><p class="audit-note">Os restantes associados continuam no registo do clube e não recebem um processo anual automaticamente.</p></fieldset>
      <fieldset data-renewal-step="1" hidden><legend>Confirme os dados para a ficha</legend><p class="subtle">As correções são guardadas no registo do associado quando concluir esta preparação.</p><div class="fields" id="renewal-personal"></div></fieldset>
      <fieldset data-renewal-step="2" hidden><legend>Escolha os tópicos e a quota do clube</legend><div id="options"></div>
        ${input('club_fee','Quota do clube (€) — indique o valor, mesmo se for zero',a.club_fee,'number')}
        <div class="section-title">Entrega do cartão</div>${check('home_delivery','O piloto pretende receber o cartão em casa',a.home_delivery)}
        ${input('shipping_fee','Portes deste piloto (€)',proposedShipping,'number')}
        <p class="audit-note">A quota e os portes ficam separados dos valores a pagar à FPVL. Pode ajustar os portes neste processo, incluindo zero para envio gratuito.</p>
        <div class="summary-total"><span>Total previsto</span><span id="estimated-total"></span></div>
        <div id="student-fields"></div>
      </fieldset>
      <fieldset data-renewal-step="3" hidden><legend>Reveja o total e prepare a ficha</legend><div id="renewal-review"></div>
        <p class="notice info">Ao concluir, o processo fica guardado. A ficha só é gerada quando todos os campos obrigatórios estiverem preenchidos. Depois de a rever, assinar e carimbar, anexe a digitalização final ao processo.</p>
        <div class="section-title">Documentos já disponíveis (pode completar depois)</div><div class="fields">
          ${input('medical_date','Data de emissão do atestado / exame médico',a.medical_date,'date')}${input('medical_expiry','Validade do atestado (editável)',a.medical_expiry,'date')}
          <p class="audit-note full">Por defeito, a validade é seis meses após a emissão. Ajuste a data se o atestado indicar outra validade. ${button('Calcular seis meses','medical-expiry-default','','small')}</p>
          ${input('medical_reference','Referência do atestado',a.medical_reference,'text','full')}
        </div><div class="checklist section-title">${check('signed_form_received','Já recebi a ficha assinada',a.signed_form_received)}${check('photo_received','Fotografia recebida / confirmada (opcional)',a.photo_received)}${check('guardian_received','Mod.06 / autorização recebida, se menor',a.guardian_received)}</div>
        ${input('notes','Notas do processo',a.notes)}
      </fieldset>
      <div class="modal-footer wizard-footer">${button('Cancelar','close')}${button('Anterior','wizard-back','','wizard-back')}${button('Continuar','wizard-next','','primary wizard-next')}<button type="submit" class="btn primary wizard-finish" hidden>Guardar e gerar ficha</button></div>
    </form>`);
  wizardPersonal();renderOptions(a);$('[name=club_fee]').min='0';$('[name=club_fee]').required=true;
  syncShipping();
  initializeMedicalDateDefault();
  $('[name=person_id]').required=true;
  setWizardStep(0);
}
function setWizardStep(step){
  renewalStep=step;
  document.querySelectorAll('[data-renewal-step]').forEach(el=>el.hidden=Number(el.dataset.renewalStep)!==step);
  document.querySelectorAll('.wizard-steps li').forEach((el,i)=>el.classList.toggle('current',i===step));
  $('.wizard-back').hidden=step===0;$('.wizard-next').hidden=step===3;$('.wizard-finish').hidden=step!==3;
  if(step===3)wizardReview();
  $('#modal').scrollTop=0;
}
function moveWizard(direction){
  if(direction>0){
    if(!validateDateFields(document.querySelector(`[data-renewal-step="${renewalStep}"]`)))return;
    const fields=document.querySelectorAll(`[data-renewal-step="${renewalStep}"] input, [data-renewal-step="${renewalStep}"] select`);
    for(const field of fields){if(!field.reportValidity())return;}
    if(renewalStep===0&&!document.querySelector('[name=disciplines]:checked'))throw new Error('Selecione pelo menos uma modalidade.');
    if(renewalStep===1&&!$('[name=person_name]').value.trim())throw new Error('Preencha o nome do associado.');
    if(renewalStep===2){
      const items=currentFormCatalog()[$('[name=kind]').value],selected=[...document.querySelectorAll('[name=options]:checked')].map(el=>el.value);
      if(items.filter(x=>x.base&&selected.includes(x.id)).length!==1)throw new Error('Selecione uma opção de emissão ou revalidação.');
      if(selected.includes('ranking')&&!selected.includes('renew'))throw new Error('O desconto do campeonato exige revalidação.');
      if(selected.includes('rc1')&&selected.includes('rc2'))throw new Error('Escolha apenas uma extensão geográfica.');
    }
  }
  $('#modal-error').textContent='';setWizardStep(Math.max(0,Math.min(3,renewalStep+direction)));
}
function wizardReview(){
  const kind=$('[name=kind]').value,selected=[...document.querySelectorAll('[name=options]:checked')].map(el=>el.value),fee=Math.round(Number($('[name=club_fee]').value||0)*100);
  const items=currentFormCatalog()[kind].filter(x=>selected.includes(x.id));
  const shipping=shippingAmount(),federation=items.reduce((n,x)=>n+x.cents,0);
  const missing=personalKeys.filter(k=>['name','birth_date','address','postal_code','city','document_type','document_number','nationality','sex','nif'].includes(k)&&!$(`[name=person_${k}]`).value.trim());
  $('#renewal-review').innerHTML=`<h3>${esc($('[name=person_name]').value)} · ${kind} · ${$('[name=year]').value}</h3>${items.map(x=>`<div class="detail-line"><span>${esc(x.label)}</span><strong>${money(x.cents)}</strong></div>`).join('')}<div class="detail-line"><span>Total para a FPVL (apenas licenciamento)</span><strong>${money(federation)}</strong></div><div class="detail-line"><span>Quota do clube (não enviada à FPVL)</span><strong>${money(fee)}</strong></div><div class="detail-line"><span>Portes (não enviados à FPVL)</span><strong>${money(shipping)}</strong></div><p class="audit-note">${$('[name=home_delivery]').checked?'Envio do cartão para a morada do associado: '+esc($('[name=person_address]').value)+', '+esc($('[name=person_postal_code]').value)+' '+esc($('[name=person_city]').value):'Entrega do cartão pelo clube, sem portes.'}</p><div class="summary-total"><span>Total a pagar pelo associado</span><span>${money(federation+fee+shipping)}</span></div>${missing.length?`<div class="notice">Dados por completar antes de usar a ficha final: ${missing.map(k=>esc(labels[k])).join(', ')}. Pode voltar à etapa 2 para os preencher.</div>`:''}`;
}
function shippingAmount(){return $('[name=home_delivery]')?.checked?Math.round(Number($('[name=shipping_fee]').value||0)*100):0;}
function syncShipping(){const fee=$('[name=shipping_fee]');if(!fee)return;fee.disabled=!$('[name=home_delivery]').checked;fee.required=!fee.disabled;fee.min='0';estimate();}
function sixMonthMedicalExpiry(value){
  if(!/^\d{4}-\d{2}-\d{2}$/.test(value||''))return '';
  const [year,month,day]=value.split('-').map(Number),source=new Date(0);
  source.setUTCFullYear(year,month-1,day);
  if(year<1||source.getUTCFullYear()!==year||source.getUTCMonth()!==month-1||source.getUTCDate()!==day)return '';
  const offset=month-1+6,targetYear=year+Math.floor(offset/12),targetMonth=offset%12;
  if(targetYear>9999)return '';
  const last=new Date(0);last.setUTCFullYear(targetYear,targetMonth+1,0);
  return `${String(targetYear).padStart(4,'0')}-${String(targetMonth+1).padStart(2,'0')}-${String(Math.min(day,last.getUTCDate())).padStart(2,'0')}`;
}
function initializeMedicalDateDefault(){const expiry=$('[name=medical_expiry]');expiry.dataset.autoDefault=expiry.value?'false':'true';syncMedicalDateDefault();}
function syncMedicalDateDefault(force=false){
  const issued=$('[name=medical_date]'),expiry=$('[name=medical_expiry]');if(!issued||!expiry)return;
  if(force||!expiry.value||expiry.dataset.autoDefault==='true'){expiry.value=portugueseDate(sixMonthMedicalExpiry(isoDate(issued.value)));expiry.dataset.autoDefault='true';expiry.setCustomValidity('');}
}
function renewalAttachments(a){return `<div class="section-title">Digitalizações finais e comprovativos</div><p class="subtle">Anexe a ficha final com as assinaturas e carimbos. Pode juntar outros documentos do mesmo processo. O exame médico final assinado é obrigatório para envio à FPVL: selecione a categoria de exame médico. A fotografia é opcional e não impede o envio. Cada upload guarda uma versão separada.</p>${a.attachments.length?`<div class="scan-list">${a.attachments.map(f=>`<div class="scan-row"><div><strong>${esc(f.original_name)}</strong><small class="row-note">${esc(scanLabels[f.category])}${f.category==='signed_license'&&f.preparation_revision!==a.preparation_revision?' · Preparação anterior da ficha':''} · ${(f.size/1024/1024).toFixed(2)} MB · ${esc(portugueseDate(f.uploaded_at))}</small></div>${button('Descarregar','attachment-download',f.id,'small')}</div>`).join('')}</div>`:'<div class="notice">Ainda não existem documentos anexados a este processo.</div>'}<form id="attachment-form" enctype="multipart/form-data"><input type="hidden" name="application_id" value="${a.id}"><div class="fields">${select('category','Documento',Object.entries(scanLabels),'signed_license')}<label>Ficheiro digitalizado<input type="file" name="file" accept="application/pdf,image/jpeg,image/png" required></label></div><p class="audit-note">PDF, JPEG ou PNG, até 20 MB. Selecionar “Ficha final assinada e carimbada” confirma a receção dessa ficha. A aplicação não verifica assinaturas nem carimbos.</p><div class="modal-footer"><button class="btn primary" type="submit">Anexar documento</button></div></form>`;}
function applicationForm(id,personId){
  const a=state.applications.find(x=>x.id===Number(id));
  if(!a){showWizard(personId?{person_id:personId}:{});return;}
  if(a.cancelled_at){cancelledApplication(a);return;}
  const currentSigned=a.attachments.some(f=>f.category==='signed_license'&&f.preparation_revision===a.preparation_revision);
  const olderSigned=a.attachments.some(f=>f.category==='signed_license'&&f.preparation_revision!==a.preparation_revision);
  const missingMedicalDates=a.medical_received&&(!a.medical_date||!a.medical_expiry);
  const personalDifferences=personalKeys.filter(k=>(a.person[k]||'')!==(a.snapshot[k]||''));
  const step=a.card_delivered_date?5:a.card_received_date?4:a.batch?3:a.attachments.some(f=>f.category==='signed_license'&&f.preparation_revision===a.preparation_revision)?2:1;
  modal(`Processo #${a.id} · ${a.kind} · ${a.year}`,`
    <div class="panel-heading"><h3>${esc(a.snapshot.name)}</h3>${badge(a)}</div><p class="audit-note">Modelos: ${esc(a.template_package)}</p>
    ${olderSigned&&!currentSigned&&!a.signed_form_received?`<div class="notice">Existe uma ficha assinada anexada, mas pertence a uma preparação anterior. A ficha atual é a versão ${a.preparation_revision}. Gere e reveja a ficha atual, obtenha as assinaturas e o carimbo e anexe-a neste processo. O ficheiro anterior continua guardado.</div>`:''}
    ${missingMedicalDates?`<div class="notice">O atestado médico já está anexado. Falta confirmar a data do exame e a validade; a aplicação não lê nem determina essas datas a partir do documento. ${!a.batch?button('Completar dados do atestado','medical-details',a.id):''}</div>`:''}
    ${personalDifferences.length?`<div class="notice">Os dados do associado foram alterados depois de preparar esta ficha: ${personalDifferences.map(k=>esc(labels[k])).join(', ')}. A lista de pendências e o PDF usam a cópia guardada no processo. ${!a.batch?button('Atualizar dados para a ficha','refresh-application-person',a.id):'A ficha enviada mantém os dados originais.'}${!a.batch&&a.attachments.some(f=>f.category==='signed_license')?'<p>Se os dados do PDF mudarem, a assinatura anterior fica arquivada e será necessária uma nova ficha assinada.</p>':''}</div>`:''}
    <ol class="process-steps">${['Ficha preparada','Assinar e anexar','Documentos e pagamento','Envio à FPVL','Cartão recebido','Cartão entregue'].map((label,i)=>`<li class="${i<step?'complete':i===step?'current':''}">${esc(label)}</li>`).join('')}</ol>
    <div class="actions">${!a.batch?button('Rever preparação','edit-application',a.id):''}${button('Gerar ficha preenchida','pdf',a.id)}${button('Gerar formulário médico','medical-pdf',a.id)}${!a.card_delivered_date?button('Cancelar processo','cancel-application',a.id):''}</div>
    <div class="section-title">Valor a pagar pelo associado</div>${a.charges.map(x=>`<div class="detail-line"><span>${esc(x.label)}</span><strong>${money(x.cents)}</strong></div>`).join('')}
    <div class="detail-line"><span>Para a FPVL — apenas licenciamento</span><strong>${money(a.federation_cents)}</strong></div>
    <p class="audit-note">Quota do clube: ${money(a.club_cents)} · Portes: ${money(a.shipping_cents)}. Estes valores não são incluídos no pagamento à federação.</p>
    <p class="subtle">${a.home_delivery?'Envio do cartão para casa · '+esc(a.snapshot.address)+', '+esc(a.snapshot.postal_code)+' '+esc(a.snapshot.city):'Entrega do cartão pelo clube, sem portes.'}</p>
    <div class="summary-total"><span>Total do associado (FPVL + quota + portes)</span><span>${money(a.total_cents)}</span></div>
    ${a.blockers.length?`<ul class="blockers">${a.blockers.map(b=>`<li>${esc(b)}</li>`).join('')}</ul>`:'<div class="notice info">Dados, documentos e pagamento confirmados. O processo pode ser incluído num lote de envio.</div>'}
    ${giftForApplication(a)}
    ${renewalAttachments(a)}
    <div class="section-title">Pagamentos do associado</div><div class="detail-line"><span>Pago / saldo</span><strong>${money(a.paid_cents)} / ${money(a.balance_cents)}</strong></div>
    ${a.payments.map(p=>`<div class="detail-line"><span>${esc(portugueseDate(p.paid_date))} · ${esc(p.method)} · ${esc(p.reference)}</span><strong>${money(p.amount_cents)}</strong>${paymentMethodButton('license',p.id)}</div>`).join('')}
    <form id="payment-form"><input type="hidden" name="application_id" value="${a.id}"><div class="fields">${input('amount','Valor (€), negativo para estorno','','number')}${input('paid_date','Data do pagamento',today(),'date')}${select('method','Método',['Transferência','Numerário','MB WAY','Outro'].map(v=>[v,v]))}${input('reference','Referência / comprovativo')}</div><div class="modal-footer"><button type="submit" class="btn">Registar pagamento</button></div></form>
    ${a.batch?`<div class="section-title">Envio e entrega</div><p class="subtle">Enviado no lote ${esc(a.batch.name)} em ${esc(portugueseDate(a.submitted_date))}. Os dados e valores submetidos estão preservados.</p><form id="card-form"><input name="id" type="hidden" value="${a.id}"><div class="fields">${input('card_received_date','Recebido da federação',a.card_received_date,'date')}${input('card_delivered_date','Entregue ao piloto',a.card_delivered_date,'date')}${input('delivered_to','Entregue a',a.delivered_to,'text','full')}</div><div class="modal-footer"><button type="submit" class="btn primary">Guardar cartão</button></div></form>`:'<p class="audit-note">Depois de completar os documentos e o pagamento, selecione este processo em Licenças para registar o envio à federação.</p>'}`);
}
async function uploadAttachment(form){
  const file=form.elements.file.files[0];
  if(!file||file.size>20*1024*1024)throw new Error('Escolha um PDF, JPEG ou PNG com até 20 MB.');
  const response=await fetch('/api/attachments',{method:'POST',headers:{'X-Club-Token':token},body:new FormData(form)});
  const result=await response.json();if(!response.ok)throw new Error(result.error||'Não foi possível anexar o documento.');
  const id=Number(form.elements.application_id.value);await reload();applicationForm(id);notify('Documento anexado ao processo.');
}

function cancellationForm(id){
  const a=state.applications.find(a=>a.id===id);
  modal(`Cancelar processo #${a.id}`,`<p><strong>${esc(a.snapshot.name)} · ${a.kind} · ${a.year}</strong></p>
    <p class="subtle">O processo sai do trabalho ativo. Os documentos, pagamentos e histórico ficam guardados. Pode reabrir o mesmo processo mais tarde.</p>
    ${a.batch?'<p class="notice">Este processo já foi enviado à federação. O cancelamento na aplicação não retira o envio nem altera os valores do lote. Confirme a retirada e eventuais acertos diretamente com a federação.</p>':''}
    ${a.paid_cents?`<p class="notice">Pagamentos líquidos registados: ${money(a.paid_cents)}. Nenhum reembolso é feito automaticamente. Registe os estornos depois de os efetuar.</p>`:''}
    <form id="cancellation-form"><input type="hidden" name="id" value="${a.id}"><input type="hidden" name="version" value="${a.version}">
    <label>Motivo do cancelamento<textarea name="reason" rows="3" maxlength="2000" required></textarea></label>
    <div class="modal-footer">${button('Fechar','close')}<button type="submit" class="btn danger">Cancelar processo</button></div></form>`);
}
function deletionForm(id){
  const a=state.applications.find(a=>a.id===id);
  if(!a.cancelled_at||a.batch)throw new Error('Só pode eliminar processos cancelados ainda não enviados à federação.');
  modal(`Eliminar processo #${a.id}`,`<p><strong>${esc(a.snapshot.name)} · ${a.kind} · ${a.year}</strong></p>
    <p class="notice">Esta ação é definitiva. Serão removidos o processo, ${a.payments.length} movimento(s) de pagamento e ${a.attachments.length} anexo(s), incluindo os ficheiros digitalizados. Os dados do associado e o registo de auditoria ficam preservados.</p>
    <p>Pagamentos líquidos: <strong>${money(a.paid_cents)}</strong>. A eliminação não efetua reembolsos nem transfere pagamentos para o novo processo. As ofertas já entregues continuam no histórico.</p>
    <p class="subtle">Depois de eliminar, pode preparar um novo processo para este associado e ano com os formulários atuais.</p>
    <form id="deletion-form"><input type="hidden" name="id" value="${a.id}"><input type="hidden" name="version" value="${a.version}"><input type="hidden" name="person_id" value="${a.person_id}"><input type="hidden" name="year" value="${a.year}"><input type="hidden" name="kind" value="${a.kind}">
    <label class="check"><input type="checkbox" name="confirm_delete" required>Confirmo a eliminação definitiva deste processo, pagamentos e anexos.</label>
    <div class="modal-footer">${button('Fechar','close')}<button type="submit" class="btn danger">Eliminar definitivamente</button></div></form>`);
}
function cancelledApplication(a){
  modal(`Processo #${a.id} · ${a.kind} · ${a.year}`,`<div class="panel-heading"><h3>${esc(a.snapshot.name)}</h3>${badge(a)}</div>
    <div class="notice">Cancelado em ${esc(portugueseDate(a.cancelled_at))}. ${esc(a.cancellation_reason)}</div>
    ${a.batch?`<p class="notice">Envio preservado no lote ${esc(a.batch.name)}. A retirada junto da federação e os acertos financeiros devem ser tratados separadamente.</p>`:''}
    <p>${button('Reabrir processo','reopen-application',a.id)} ${!a.batch?button('Eliminar processo','delete-application',a.id):''}</p>
    <div class="detail-line"><span>Total original (histórico)</span><strong>${money(a.total_cents)}</strong></div>
    <div class="detail-line"><span>Pagamentos líquidos registados</span><strong>${money(a.paid_cents)}</strong></div>
    ${a.payments.map(p=>`<div class="detail-line"><span>${esc(portugueseDate(p.paid_date))} · ${esc(p.method)} · ${esc(p.reference)}</span><strong>${money(p.amount_cents)}</strong>${paymentMethodButton('license',p.id)}</div>`).join('')}
    <p class="audit-note">O cancelamento não faz reembolsos. Registe apenas estornos já efetuados; para novos pagamentos ou alterações, reabra o processo.</p>
    <form id="payment-form"><input type="hidden" name="application_id" value="${a.id}"><div class="fields">${input('amount','Estorno (€), valor negativo','','number')}${input('paid_date','Data do estorno',today(),'date')}${select('method','Método',['Transferência','Numerário','MB WAY','Outro'].map(v=>[v,v]))}${input('reference','Referência do estorno')}</div><div class="modal-footer"><button type="submit" class="btn">Registar estorno</button></div></form>
    <div class="section-title">Documentos preservados</div>${a.attachments.length?a.attachments.map(f=>`<div class="scan-row"><span>${esc(f.original_name)}</span>${button('Descarregar','attachment-download',f.id,'small')}</div>`).join(''):'<p class="subtle">Sem documentos anexados.</p>'}`);
  $('#payment-form [name=amount]').max='-0.01';
}
