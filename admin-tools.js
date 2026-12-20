const availabilityLabels={available:'Available',pending:'Pending transaction',sold:'Sold',out_of_stock:'Out of stock'};
const promotionLabels={none:'No offer',on_offer:'On offer',discounted:'Discounted',holiday:'Holiday offer'};
const editor=$('#listing-editor');
let editingId=null;
function adminPhoneLink(value){
  if(!value)return '<small>Contact not provided</small>';
  const dial=String(value).trim().replace(/[\s()\-]/g,'');
  if(!/^\+?\d{7,15}$/.test(dial))return `<small>Contact · ${escapeHtml(value)}</small>`;
  return `<small>Contact · <a href="tel:${escapeHtml(dial)}">${escapeHtml(value)}</a></small>`;
}
function adminEmailLink(value){
  if(!value)return '<small>Email not recorded</small>';
  const address=String(value).trim();
  const href='mailto:'+encodeURIComponent(address).replace('%40','@');
  return `<small>Email · <a href="${escapeHtml(href)}">${escapeHtml(address)}</a></small>`;
}
function formatTimestamp(value){
  if(!value)return '—';
  const date=new Date(value);
  return Number.isNaN(date.getTime())?'—':date.toLocaleString('en-KE',{timeZone:'Africa/Nairobi',dateStyle:'medium',timeStyle:'short'});
}

async function loadTransactions(){
  $('#log-message').textContent='Loading transaction log…';
  try{
    const {payments,activity}=await api('/api/admin/transactions');
    $('#payment-rows').innerHTML=payments.length?payments.map(p=>`<tr><td>${escapeHtml(p.reference)}</td><td>${escapeHtml(p.email)}<br>${escapeHtml(p.seller_type)}</td><td>${formatPrice(p.amount_kes)}</td><td>${escapeHtml(p.status)}${p.verified_at?`<br>Verified ${formatTimestamp(p.verified_at)}`:''}${p.consumed_at?`<br>Used ${formatTimestamp(p.consumed_at)}`:''}</td><td>${formatTimestamp(p.created_at)}</td></tr>`).join(''):'<tr><td colspan="5">No listing fee payments recorded yet.</td></tr>';
    $('#activity-rows').innerHTML=activity.length?activity.map(a=>{
      let details={};try{details=JSON.parse(a.details)}catch{}
      const description=a.action==='availability'?`${availabilityLabels[details.from]||details.from} → ${availabilityLabels[details.availability]||details.availability}`:promotionLabels[details.promotion]||'Offer updated';
      return `<tr><td>${escapeHtml(a.listing_name)}</td><td>${escapeHtml(a.action)}</td><td>${escapeHtml(description)}${details.promotion&&details.promotion!=='none'&&a.action==='availability'?' · '+escapeHtml(promotionLabels[details.promotion]):''}${details.offer_price?' · '+formatPrice(details.offer_price):''}${details.offer_end?' · Until '+escapeHtml(details.offer_end):''}</td><td>${formatTimestamp(a.created_at)}</td></tr>`;
    }).join(''):'<tr><td colspan="4">No inventory changes recorded yet.</td></tr>';
    $('#log-message').textContent='Transaction log is up to date.';
  }catch(error){$('#log-message').textContent=error.message}
}

$('#refresh-transactions').addEventListener('click',loadTransactions);
listingRows.addEventListener('click',event=>{
  const button=event.target.closest('[data-action="edit"]');
  if(!button)return;
  const item=records.find(record=>record.id===button.dataset.id);
  if(!item)return;
  editingId=item.id;
  $('#editor-name').textContent=`${item.make} ${item.model} · Asking ${formatPrice(item.price)}`;
  $('#editor-availability').value=item.availability||'available';
  $('#editor-promotion').value=item.promotion||'none';
  $('#editor-price').value=item.offerPrice||'';
  $('#editor-end').value=item.offerEnd||'';
  $('#editor-message').textContent='';
  editor.showModal();
});
$('#editor-cancel').addEventListener('click',()=>editor.close());
$('#listing-editor-form').addEventListener('submit',async event=>{
  event.preventDefault();
  const button=event.submitter;
  const promotion=$('#editor-promotion').value;
  const offerPrice=$('#editor-price').value?Number($('#editor-price').value):null;
  if(promotion==='discounted'&&!offerPrice){$('#editor-message').textContent='Enter a discounted price.';return}
  if(button)button.disabled=true;
  try{
    const updated=await api(`/api/admin/listings/${encodeURIComponent(editingId)}`,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({availability:$('#editor-availability').value,promotion,offerPrice:promotion==='none'?null:offerPrice,offerEnd:promotion==='none'?null:$('#editor-end').value||null})});
    records=records.map(record=>record.id===editingId?updated:record);
    render();editor.close();$('#dashboard-message').textContent='Listing labels and offers saved.';loadTransactions();
  }catch(error){$('#editor-message').textContent=error.message}
  finally{if(button)button.disabled=false}
});
