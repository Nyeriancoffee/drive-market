const $=selector=>document.querySelector(selector);
const loginPanel=$('#login-panel');
const dashboard=$('#dashboard');
const loginForm=$('#login-form');
const loginMessage=$('#login-message');
const listingRows=$('#listing-rows');
let authorization='';
let records=[];

function escapeHtml(value){return String(value??'').replace(/[&<>"']/g,char=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]))}
function basicHeader(username,password){const bytes=new TextEncoder().encode(`${username}:${password}`);let binary='';bytes.forEach(byte=>binary+=String.fromCharCode(byte));return `Basic ${btoa(binary)}`}
function formatPrice(value){return `KSh ${Number(value||0).toLocaleString('en-KE')}`}
function formatDate(value){if(!value)return 'Date not recorded';const date=new Date(value);return Number.isNaN(date.getTime())?'Date not recorded':date.toLocaleDateString('en-KE',{year:'numeric',month:'short',day:'numeric'})}
async function api(path,options={}){const response=await fetch(path,{...options,headers:{Authorization:authorization,...options.headers}});let payload={};try{payload=await response.json()}catch{}if(!response.ok){if(response.status===401){authorization='';dashboard.classList.add('hidden');loginPanel.classList.remove('hidden')}throw new Error(payload.error||`Request failed (HTTP ${response.status}).`)}return payload}
function visibleRecords(){const query=$('#admin-search').value.trim().toLowerCase();const status=$('#status-filter').value;return records.filter(item=>{const haystack=[item.make,item.model,item.trim,item.sellerName,item.sellerType,item.sellerPhone,item.location,item.condition].join(' ').toLowerCase();return (!query||haystack.includes(query))&&(status==='all'||item.status===status)})}
function render(){const active=records.filter(item=>item.status==='active').length;const hidden=records.length-active;$('#total-count').textContent=records.length;$('#active-count').textContent=active;$('#hidden-count').textContent=hidden;const filtered=visibleRecords();$('#listing-summary').textContent=`${filtered.length} of ${records.length} inventory entr${records.length===1?'y':'ies'}`;$('#empty-state').classList.toggle('hidden',filtered.length>0);listingRows.innerHTML=filtered.map(item=>`<tr><td><div class="listing-cell"><img class="listing-photo" src="${escapeHtml(item.img)}" alt=""><span class="listing-meta"><strong>${escapeHtml(item.year)} ${escapeHtml(item.make)} ${escapeHtml(item.model)}</strong><small>${escapeHtml(item.trim)} · ${escapeHtml(item.condition)} · ${escapeHtml(item.location)}</small><small>Added ${escapeHtml(item.source==='demo'?'Sample content':formatDate(item.createdAt))}</small><small class="source-label">${item.source==='demo'?'DEMO SAMPLE':'SELLER SUBMISSION'}</small></span></div></td><td><span class="seller-cell"><strong>${escapeHtml(item.sellerName)}</strong><small>${escapeHtml(item.sellerType)}</small>${adminPhoneLink(item.sellerPhone)}${adminEmailLink(item.sellerEmail)}</span></td><td class="price-cell">${formatPrice(item.price)}</td><td><span class="status-pill status-${escapeHtml(item.status)}">${item.status==='active'?'Visible':'Hidden'}</span><small class="inventory-label">${escapeHtml(availabilityLabels[item.availability]||'Available')} · ${escapeHtml(promotionLabels[item.promotion]||'No offer')}</small></td><td><div class="row-actions"><button class="row-action" type="button" data-action="edit" data-id="${escapeHtml(item.id)}">Labels &amp; offers</button><button class="row-action" type="button" data-action="toggle" data-id="${escapeHtml(item.id)}">${item.status==='active'?(item.source==='demo'?'Hide sample':'Hide'):'Restore'}</button>${item.source==='demo'?'':`<button class="row-action danger" type="button" data-action="delete" data-id="${escapeHtml(item.id)}">Delete</button>`}</div></td></tr>`).join('')}
async function loadListings(){const refresh=$('#refresh-listings');refresh.disabled=true;$('#dashboard-message').textContent='Loading listings…';try{records=await api('/api/admin/listings');render();$('#dashboard-message').textContent='Listings are up to date.'}catch(error){$('#dashboard-message').textContent=error.message}finally{refresh.disabled=false}}

loginForm.addEventListener('submit',async event=>{event.preventDefault();const username=$('#admin-username').value.trim();const password=$('#admin-password').value;loginMessage.textContent='Checking access…';authorization=basicHeader(username,password);try{records=await api('/api/admin/listings');loginPanel.classList.add('hidden');dashboard.classList.remove('hidden');render();loadTransactions();loadCustomers();$('#dashboard-message').textContent='Signed in. Admin access is active for this tab.';$('#admin-password').value=''}catch(error){loginMessage.textContent=error.message;$('#admin-password').select()}});
$('#refresh-listings').addEventListener('click',()=>{loadListings();loadTransactions();loadCustomers()});
$('#admin-search').addEventListener('input',render);
$('#status-filter').addEventListener('change',render);
$('#sign-out').addEventListener('click',()=>{authorization='';records=[];$('#customer-rows').replaceChildren();dashboard.classList.add('hidden');loginPanel.classList.remove('hidden');loginForm.reset();loginMessage.textContent='';$('#dashboard-message').textContent=''});

listingRows.addEventListener('click',async event=>{const button=event.target.closest('[data-action]');if(!button||button.dataset.action==='edit')return;const id=button.dataset.id;const item=records.find(record=>record.id===id);if(!item)return;button.disabled=true;try{if(button.dataset.action==='delete'){if(!window.confirm(`Permanently delete ${item.make} ${item.model} and its uploaded photos?`))return;await api(`/api/admin/listings/${encodeURIComponent(id)}`,{method:'DELETE'});records=records.filter(record=>record.id!==id);$('#dashboard-message').textContent='Listing and uploaded photos deleted.'}else{const status=item.status==='active'?'hidden':'active';const updated=await api(`/api/admin/listings/${encodeURIComponent(id)}`,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({status})});records=records.map(record=>record.id===id?updated:record);$('#dashboard-message').textContent=status==='hidden'?(item.source==='demo'?'Demo sample hidden from the public marketplace.':'Listing hidden from the public marketplace.'):'Listing restored to the public marketplace.'}render()}catch(error){$('#dashboard-message').textContent=error.message}finally{button.disabled=false}});

async function loadCustomers() {
  const message = $('#customer-admin-message');
  const rows = $('#customer-rows');
  message.textContent = 'Loading customer accounts…';
  const activeAuthorization = authorization;
  try {
    const customers = await api('/api/admin/customers');
    if (authorization !== activeAuthorization || !authorization) return;
    rows.replaceChildren();
    for (const account of customers) {
      const tr = document.createElement('tr');
      for (const value of [account.name + (account.organization ? ' · ' + account.organization : ''), account.email, account.category, account.listing_count, account.created_at]) {
        const td = document.createElement('td'); td.textContent = value; tr.append(td);
      }
      rows.append(tr);
    }
    $('#customer-admin-summary').textContent = customers.length + ' registered customer accounts';
    message.textContent = customers.length ? '' : 'No customer accounts registered yet.';
  } catch (error) { rows.replaceChildren(); message.textContent = error.message; }
}
$('#refresh-customers').addEventListener('click', loadCustomers);
