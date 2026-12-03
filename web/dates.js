// Calendar dates stay ISO in records and use Portuguese format in the interface.
function isoDate(value){
  const text=String(value||'').trim();if(!text)return '';
  let year,month,day,match;
  if((match=/^(\d{4})-(\d{2})-(\d{2})$/.exec(text))){[,year,month,day]=match;}
  else if((match=/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(text))){[,day,month,year]=match;}
  else return null;
  const calendar=new Date(0);calendar.setUTCFullYear(Number(year),Number(month)-1,Number(day));
  if(Number(year)<1||calendar.getUTCFullYear()!==Number(year)||calendar.getUTCMonth()!==Number(month)-1||calendar.getUTCDate()!==Number(day))return null;
  return `${year}-${String(month).padStart(2,'0')}-${String(day).padStart(2,'0')}`;
}
function portugueseDate(value){
  const text=String(value||''),iso=isoDate(text.slice(0,10));
  return iso?`${iso.slice(8,10)}/${iso.slice(5,7)}/${iso.slice(0,4)}`:text;
}
function dateInputValue(field){
  const iso=isoDate(field.value);
  field.setCustomValidity(iso===null?'Indique uma data válida no formato dd/mm/aaaa.':'');
  return iso;
}
function validateDateFields(form){
  for(const field of form.querySelectorAll('[data-portuguese-date]')){
    if(field.disabled)continue;
    if(dateInputValue(field)===null){field.reportValidity();return false;}
  }
  return true;
}
