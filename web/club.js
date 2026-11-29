function applyClubSettings(){
  const s=state.settings,name=s.club_short_name||s.club_name||'Club Manager';
  document.title=name+' · Gestão do clube';
  $('#club-wordmark').textContent=name;$('#club-wordmark').hidden=!!s.logo;
  for(const [id,key] of [['club-logo','logo'],['club-header-logo','header_logo']]){const image=$('#'+id);image.hidden=!s[key];if(s[key])image.src=s[key];else image.removeAttribute('src');image.alt=s.club_name||name;}
  $('#club-header-name').textContent=s.club_name||name;$('#club-header-name').hidden=!!s.header_logo;
  $('.brand').setAttribute('aria-label',name+' — gestão do clube');
  if(s.emblem)$('#club-favicon').href=s.emblem;else $('#club-favicon').removeAttribute('href');
  const theme='/theme.css?color='+encodeURIComponent(s.accent_color);if($('#club-theme').getAttribute('href')!==theme)$('#club-theme').setAttribute('href',theme);
  const selected=selectedFormPackage();
  $('.season').textContent=view==='quotas'?'QUOTAS DO CLUBE · '+licenseYear:selected?'MODELOS '+selected.federation.toUpperCase()+' '+selected.year+' · '+selected.revision:'ÉPOCA '+licenseYear+' · MODELOS POR CONFIGURAR';
  $('nav [data-view=applications]').textContent='Licenças '+licenseYear;
}
function logoChoices(slot){const current=state.settings[slot];return [['','Sem imagem (usar nome do clube)'],...(current?.startsWith('/branding/')?[[current,'Imagem carregada deste clube']]:[])];}
function clubSettingsForm(){const s=state.settings;return `<div class="section-title">Perfil do clube</div><p class="subtle">Estes dados identificam o clube nesta instalação. Para outro clube, inicie uma base de dados separada.</p><form id="settings-form"><div class="fields">
  ${input('club_name','Nome oficial do clube',s.club_name,'text','full')}${input('club_short_name','Nome curto na aplicação',s.club_short_name)}${input('medical_club_name','Nome curto no exame médico',s.medical_club_name)}
  ${input('club_nif','NIF do clube',s.club_nif)}${input('club_email','Email do clube',s.club_email,'email')}${input('club_phone','Telefone do clube',s.club_phone)}${input('club_address','Morada do clube',s.club_address,'text','full')}${input('club_postal_code','Código postal',s.club_postal_code)}${input('club_city','Localidade',s.club_city)}
  <div class="section-title full">Escola e valores predefinidos</div>${input('school_name','Unidade de formação',s.school_name,'text','full')}${input('school_license','Licença de funcionamento',s.school_license)}${input('school_year','Ano da licença da escola',s.school_year)}
  ${input('default_shipping_fee','Portes predefinidos para envio do cartão para casa (€)',s.default_shipping_fee,'number')}
  ${input('default_club_fee_lp','Quota anual predefinida — piloto / só quota (€)',s.default_club_fee_lp,'number')}${input('default_club_fee_la','Quota predefinida de aluno (€)',s.default_club_fee_la,'number')}<fieldset class="full modality-group"><legend>Modalidades predefinidas</legend>${modalityChoices('default_disciplines',s.default_disciplines)}</fieldset>
  ${input('default_instructor','Instrutor predefinido',s.default_instructor)}${input('default_instructor_license','Licença do instrutor predefinido',s.default_instructor_license)}
  <div class="section-title full">Identidade visual e importação</div>${input('accent_color','Cor principal',s.accent_color,'color')}${select('logo','Logótipo do menu',logoChoices('logo'),s.logo)}${select('header_logo','Logótipo do cabeçalho',logoChoices('header_logo'),s.header_logo)}${select('emblem','Símbolo / ícone',logoChoices('emblem'),s.emblem)}
  ${select('import_workbook','Excel deste clube',[['','Selecione o Excel…'],...state.workbooks.map(v=>[v,v])],s.import_workbook)}</div>
  <p class="audit-note">As quotas, os portes e o instrutor são propostos em novos processos e continuam editáveis. Os portes só são cobrados ao selecionar envio para casa. Quota e portes não são pagos à FPVL. Os processos existentes preservam os seus valores e dados.</p>
  <div class="modal-footer"><button class="btn primary" type="submit">Guardar perfil do clube</button></div></form>
  <div class="section-title">Carregar logótipos do clube</div><form id="club-logo-form"><div class="fields">${select('slot','Usar imagem como',[['logo','Logótipo do menu'],['header_logo','Logótipo do cabeçalho'],['emblem','Símbolo / ícone']])}<label>Imagem PNG ou JPEG<input type="file" name="file" accept="image/png,image/jpeg" required></label></div><p class="audit-note">Máximo 5 MB. Guarde primeiro as alterações ao perfil. O carregamento aplica a imagem à posição selecionada.</p><button class="btn" type="submit">Carregar e aplicar imagem</button></form>`;}
async function uploadClubLogo(form){const file=form.elements.file.files[0];if(!file||file.size>5*1024*1024)throw new Error('Escolha uma imagem PNG ou JPEG até 5 MB.');const res=await fetch('/api/club-logos',{method:'POST',headers:{'X-Club-Token':token},body:new FormData(form)});const result=await res.json();if(!res.ok)throw new Error(result.error);await reload();notify('Logótipo do clube atualizado.');}
