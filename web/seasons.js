let licenseYear=null;
function validLicenseYear(value){const text=String(value);if(!/^\d{4}$/.test(text)||Number(text)<2000||Number(text)>2100)throw new Error('Indique um ano entre 2000 e 2100.');return Number(text);}
function packageForYear(year,packages,active){const available=packages.filter(p=>p.year===year);return available.find(p=>p.id===active.id)||available.sort((a,b)=>Number(b.revision.slice(1))-Number(a.revision.slice(1)))[0]||null;}
function selectedFormPackage(){return packageForYear(licenseYear,state.form_packages,state.form_package);}
function applicationsForYear(applications,year){return applications.filter(a=>a.year===year);}
function initializeLicenseYear(){
  if(licenseYear!==null)return;
  let saved;try{saved=localStorage.getItem('license-year');}catch{}
  try{licenseYear=validLicenseYear(saved);}catch{licenseYear=state.form_package.year;}
}
function renderSeasonSelector(){
  initializeLicenseYear();
  const years=[...new Set([licenseYear,state.form_package.year,...state.form_packages.map(p=>p.year),...state.applications.map(a=>a.year),...state.renewal_bases.map(b=>b.source_year),...state.club_fee_payments.map(p=>p.year)])].sort((a,b)=>b-a);
  $('#license-year').value=licenseYear;
  $('#license-years').innerHTML=years.map(year=>`<option value="${year}">${state.form_packages.some(p=>p.year===year)?'Modelos disponíveis':'Histórico / referência'}</option>`).join('');
  $('#selected-season-label').textContent='Época de licenciamento '+licenseYear;
}
function selectLicenseYear(value){
  licenseYear=validLicenseYear(value);
  try{localStorage.setItem('license-year',String(licenseYear));}catch{}
  giftYear=licenseYear;search='';filter='all';render();
  notify(selectedFormPackage()?`Época ${licenseYear} selecionada.`:`Época ${licenseYear}: adicione e valide os formulários e preços deste ano para preparar novas licenças.`);
}
function seasonFormNotice(){return selectedFormPackage()?'':`<div class="notice">Ainda não existem formulários e preços validados para ${licenseYear}. Pode consultar os registos desta época. Para preparar novas licenças, adicione o conjunto oficial deste ano à biblioteca de formulários.</div>`;}
