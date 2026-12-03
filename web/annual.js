let pendingAnnualBase=null;
function renderAnnual(){
  pendingAnnualBase=null;
  $('#content').innerHTML=pageHeading('Arquivo anual','Guarde a época e reutilize a base de associados no próximo ano.')+`
    <div class="grid-two"><div class="panel"><h2>Guardar o trabalho da época</h2>
    <p class="subtle">ZIP com tabelas CSV para Excel, dados completos em JSON, digitalizações anexadas e biblioteca de formulários.</p>
    <label>Época a guardar<input id="annual-year" type="number" min="2000" max="2100" step="1" value="${licenseYear}"></label>
    <p>${button('Descarregar arquivo anual','annual-export','','primary')}</p>
    <p class="audit-note">Todos os associados são incluídos. Processos, pagamentos e ofertas são da época escolhida. Valores em cêntimos nas colunas *_cents. Os CSV usam UTF-8 e ponto e vírgula; importe identificadores como texto no Excel.</p></div>
    <div class="panel"><h2>Reutilizar uma base anual</h2><p class="subtle">Extraia o ZIP e selecione renewal-base.json. A pré-visualização mostra quantos associados serão adicionados. Os dados de associados já existentes são preservados.</p>
    <form id="annual-import-form"><label>Base anual JSON<input id="annual-base-file" type="file" name="file" accept=".json,application/json" required></label><p><button class="btn" type="submit">Pré-visualizar base anual</button></p></form><div id="annual-import-preview"></div>
    <p class="audit-note">A importação guarda as escolhas anteriores como referência. Escolha quem renova, reveja os tópicos e confirme os preços e a quota. Pagamentos, assinaturas, atestados, cartões e ofertas entregues ficam no histórico da época anterior. Alterações feitas nos CSV não são reimportadas.</p></div></div>
    <div class="panel"><h2>Restaurar toda a instalação</h2><p class="subtle">Para recuperar exatamente a base de dados e os documentos, utilize também a cópia de segurança completa em Importação e definições. A base anual serve para iniciar uma nova época.</p></div>`;
}
function clearAnnualPreview(){pendingAnnualBase=null;if($('#annual-import-preview'))$('#annual-import-preview').innerHTML='';}
async function downloadAnnual(){
  const year=Number($('#annual-year').value);
  if(!Number.isInteger(year)||year<2000||year>2100)throw new Error('Indique um ano entre 2000 e 2100.');
  await download('/api/annual/export?year='+year,`clube-epoca-${year}.zip`);notify('Arquivo anual descarregado.');
}
async function previewAnnualBase(form){
  clearAnnualPreview();const file=form.elements.file.files[0];
  if(!file||file.size>9000000)throw new Error('Escolha renewal-base.json com até 9 MB.');
  const base=JSON.parse(await file.text()), result=await api('/api/annual-base/preview',{base});
  pendingAnnualBase={base,preview_token:result.preview_token};
  const warnings=result.date_warnings||[];
  $('#annual-import-preview').innerHTML=`<div class="notice info">Época de origem: ${result.source_year}. ${result.added} associado(s) a adicionar; ${result.preserved} existente(s) preservado(s); ${result.choices} referência(s) de escolhas anteriores. Nenhum processo será criado.</div>${warnings.length?`<div class="notice"><strong>${warnings.length} campo(s) de data para rever.</strong><p>Datas reconhecidas são apresentadas em dd/mm/aaaa. Valores inválidos ficam em branco e o texto original é preservado nas notas dos novos associados. Os registos já existentes não são alterados.</p><ul>${warnings.slice(0,20).map(w=>`<li>Associado #${w.person_index} · ${esc(w.label)}: ${esc(w.value.slice(0,80))} → ${w.existing_preserved?'registo existente preservado':w.action==='normalized'?esc(portugueseDate(w.normalized)):'por preencher; original nas notas'}</li>`).join('')}</ul>${warnings.length>20?'<p>Consulte as notas dos associados importados para rever os restantes valores inválidos.</p>':''}</div>`:''}${button('Importar esta base','annual-import-commit','','primary')}`;
}
async function commitAnnualBase(){
  if(!pendingAnnualBase)throw new Error('Pré-visualize primeiro a base anual.');
  const payload=pendingAnnualBase;pendingAnnualBase=null;
  $('#annual-import-preview').innerHTML='<p>A importar…</p>';
  await api('/api/annual-base/commit',payload);await reload();notify('Base importada. Crie processos apenas para os associados que vão renovar.');
}
function availableRenewalBases(){
  const form=$('#application-form');if(!form||form.elements.id.value)return [];
  const person=Number(form.elements.person_id.value), kind=form.elements.kind.value, year=Number(form.elements.year.value);
  const saved=state.renewal_bases.filter(b=>b.person_id===person&&b.kind===kind&&b.source_year<year);
  const local=state.applications.filter(a=>a.person_id===person&&a.kind===kind&&a.year<year&&!a.cancelled_at).map(a=>({...a,source_year:a.year}));
  return [...local,...saved].sort((a,b)=>b.source_year-a.source_year).filter((b,i,all)=>all.findIndex(x=>x.source_year===b.source_year)===i);
}
function renderRenewalBases(){
  const target=$('#renewal-base-choices');if(!target)return;
  const bases=availableRenewalBases();
  target.innerHTML=bases.length?`${select('base_source_year','Usar escolhas anteriores como ponto de partida',bases.map(b=>[b.source_year,b.source_year]),bases[0].source_year)}${button('Aplicar escolhas anteriores','renewal-base-apply')}<p class="audit-note">Reveja os tópicos na etapa 3. A quota usa a configuração atual; documentos e pagamentos não são copiados.</p>`:'';
}
function applyRenewalBase(){
  const b=availableRenewalBases().find(b=>b.source_year===Number($('[name=base_source_year]').value));if(!b)return;
  const kind=$('[name=kind]').value, valid=new Set(currentFormCatalog()[kind].map(o=>o.id));
  renderOptions({kind,options:b.options.filter(o=>valid.has(o)),instructor:state.settings.default_instructor,instructor_license:state.settings.default_instructor_license});
  document.querySelectorAll('[name=disciplines]').forEach(el=>el.checked=b.disciplines.includes(el.value));
  $('#modal-error').textContent='Escolhas anteriores aplicadas. Confirme os tópicos, preços e quota na etapa 3.';
}
