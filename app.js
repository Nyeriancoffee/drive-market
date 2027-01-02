let cars = [];
let parts = [];
function readSavedListings() {
  try {
    const saved = JSON.parse(localStorage.getItem('driveMarketSaved') || '[]');
    if (Array.isArray(saved)) return new Set(saved);
  } catch {
    // Browser storage can be unavailable in private or embedded contexts.
  }
  return new Set();
}

const state={mode:'cars',seller:'',query:'',location:'',budget:'',saved:readSavedListings(),sort:'newest'};
const $=s=>document.querySelector(s);const $$=s=>[...document.querySelectorAll(s)];const grid=$('#listing-grid');const dialog=$('#app-dialog');const dialogContent=$('#dialog-content');let toastTimer;
const money=n=>'KSh '+Number(n).toLocaleString('en-KE');
const esc=s=>String(s).replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
function allListings(){return state.mode==='cars'?cars:parts}
function findListing(id){return [...cars,...parts].find(x=>x.id===id)}
function setMode(mode,scroll=false){state.mode=mode;state.seller='';$$('.search-tab').forEach(b=>{const active=b.dataset.mode===mode;b.classList.toggle('active',active);b.setAttribute('aria-selected',String(active))});$$('[data-mode-link]').forEach(a=>a.classList.toggle('active',a.dataset.modeLink===mode));$('#keyword-label').textContent=mode==='cars'?'Make, model or keyword':'Part, vehicle or part number';$('#search-input').placeholder=mode==='cars'?'e.g. Toyota Harrier':'e.g. Harrier brake pads';$('#inventory-title').textContent=mode==='cars'?'Find the one.':'Find the right part.';$('#inventory-subtitle').textContent=mode==='cars'?'Illustrative demo cars only · not live offers.':'Illustrative demo parts only · not live offers.';$('#seller-filters').classList.toggle('hidden',mode==='parts');$('#all-count').textContent=String(allListings().length).padStart(2,'0');render();if(scroll)$('#cars').scrollIntoView({behavior:'smooth'})}
function filtered(){let list=allListings().filter(item=>{if(item.expiresAt && Date.parse(item.expiresAt)<=Date.now())return false;const text=[item.make,item.model,item.trim,item.body,item.sellerName,item.sellerType,item.condition].join(' ').toLowerCase();const q=state.query.toLowerCase();const matchesQuery=!q||text.includes(q)||((q.includes('under')&&Number(item.price)<2000000));const matchesSeller=!state.seller||item.sellerType===state.seller;const matchesLoc=!state.location||item.location.toLowerCase().includes(state.location.toLowerCase());const matchesBudget=!state.budget||Number(item.price)<=Number(state.budget);return matchesQuery&&matchesSeller&&matchesLoc&&matchesBudget});if(state.sort==='price-asc')list.sort((a,b)=>a.price-b.price);if(state.sort==='price-desc')list.sort((a,b)=>b.price-a.price);return list}
function sellerClass(type){if(type.includes('Broker'))return 'broker';if(type==='Dealership')return 'dealer';if(type==='Organization')return 'org';return ''}
function sellerContact(item){
  if(item.demo||!item.sellerPhone||(item.sellerType==='Broker / agent'&&item.brokerPublic===false))return '';
  const number=String(item.sellerPhone).trim();
  const dial=number.replace(/[\s()\-]/g,'');
  if(!/^\+?\d{7,15}$/.test(dial))return '';
  return `<div class="seller-contact"><span>Seller contact</span><a href="tel:${esc(dial)}">${esc(number)}</a></div>`;
}
function listingLabels(item){
  const availability={pending:'Pending transaction',sold:'Sold',out_of_stock:'Out of stock'}[item.availability];
  const promotion={on_offer:'On offer',discounted:'Discounted',holiday:'Holiday offer'}[item.promotion];
  return [availability,promotion].filter(Boolean).map(label=>`<span class="market-label">${esc(label)}</span>`).join('');
}
function card(item){const part=state.mode==='parts';const canDelete=Boolean(ownerTokenFor(item));const label=part?'Parts seller':item.sellerType;const badge=item.verified?'Verified profile':'';const specs=part?[item.condition,item.location,item.mileage]:[item.transmission,item.fuel,item.mileage];return `<article class="vehicle-card" data-id="${esc(item.id)}"><div class="card-image" data-open="${esc(item.id)}"><img src="${esc(item.img)}" alt="${esc(item.year+' '+item.make+' '+item.model)}" loading="lazy"><span class="image-shade"></span><span class="listing-badge ${item.sellerType==='Broker / agent'?'orange':''}">${item.demo?'DEMO · ':''}${part?'PART · '+esc(item.body):esc(item.condition)}</span><button class="favorite-button ${state.saved.has(item.id)?'saved':''}" data-favorite="${esc(item.id)}" aria-label="${state.saved.has(item.id)?'Remove from':'Save'} favorites">${state.saved.has(item.id)?'♥':'♡'}</button>${canDelete?`<button type="button" class="delete-listing-button" data-delete-listing="${esc(item.id)}" aria-label="Delete my listing" title="Delete my listing"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M10 11v6m4-6v6M6 7l1 14h10l1-14M9 7V4h6v3"/></svg></button>`:''}<div class="car-overlay"><span class="stock-tag">${part?'Compatible fitment':' '+item.year+' · '+item.body}</span><span class="card-location">⌖ ${esc(item.location)}</span></div></div><div class="card-body"><div class="seller-line"><span class="seller-kind"><i class="seller-dot ${sellerClass(item.sellerType)}"></i>${esc(label)}${item.sellerType==='Organization'?' · '+esc(item.sellerName):''}</span>${badge?'<span class="verified-mark">✓ '+badge+'</span>':''}</div>${listingLabels(item)}<h3 class="car-title">${esc(item.make+' '+item.model)}</h3><div class="car-trim">${esc(item.trim)}</div>${sellerContact(item)}<div class="card-specs">${specs.map(v=>`<span>${esc(v)}</span>`).join('')}</div><div class="card-price-row"><div class="card-price">${money(item.price)}${item.originalPrice?`<del class="original-price">${money(item.originalPrice)}</del>`:''}<small>${item.demo?'Sample price · not an offer':part?'Seller price · confirm fitment':'Asking price'}</small></div><button class="card-open" data-open="${esc(item.id)}">View details <span>↗</span></button></div></div></article>`}
function render(){const list=filtered();grid.innerHTML=list.map(card).join('');$('#empty-state').classList.toggle('hidden',list.length>0);grid.classList.toggle('hidden',list.length===0);$('#saved-count').textContent=state.saved.size;$('#all-count').textContent=String(allListings().length).padStart(2,'0')}
function ownerTokenFor(item){if(item.ownerToken)return item.ownerToken;try{return JSON.parse(localStorage.getItem('driveMarketOwnerTokens')||'{}')[item.id]||''}catch{return ''}}
function makeOwnerToken(){return [...crypto.getRandomValues(new Uint8Array(32))].map(byte=>byte.toString(16).padStart(2,'0')).join('')}
function openDialog(html){dialogContent.innerHTML=html;if(!dialog.open)dialog.showModal();renderPhotoPreview()}
function closeDialog(){dialog.close()}
function showToast(message){const t=$('#toast');t.textContent=message;t.classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>t.classList.remove('show'),2600)}
function detail(id){const item=findListing(id);if(!item)return;const part=parts.some(x=>x.id===id);const type=part?'Parts seller':item.sellerType;const canDelete=Boolean(ownerTokenFor(item));const specs=part?[["Part type",item.body],["Condition",item.condition],["Fitment",item.mileage],["Location",item.location]]:[["Year",item.year],["Body",item.body],["Mileage",item.mileage],["Fuel",item.fuel],["Transmission",item.transmission],["Condition",item.condition]];openDialog(`<div class="dialog-eyebrow">${item.demo?'Sample listing · ':''}${part?'Spare part listing':'Vehicle listing'} · ${esc(item.location)}</div><h2 class="dialog-title" id="dialog-title">${esc(item.make+' '+item.model)}</h2><p class="dialog-lede">${esc(item.trim)}</p><img class="dialog-car-image" src="${esc(item.img)}" alt="${esc(item.make+' '+item.model)}"><div class="dialog-price">${money(item.price)}</div>${item.originalPrice?`<del class="original-price">${money(item.originalPrice)}</del>`:''}${listingLabels(item)}<div class="detail-seller"><span><strong>${esc(type)}</strong><br>${esc(item.sellerName)}</span><span>${item.verified?'✓ Verified profile':'Seller profile'}</span></div>${sellerContact(item)}<div class="detail-list">${specs.map(([k,v])=>`<div class="detail-item"><small>${esc(k)}</small><strong>${esc(v)}</strong></div>`).join('')}</div><p class="dialog-lede" style="margin:15px 0 0">${esc(item.description)}</p><p class="prototype-note" style="margin-top:14px">${item.demo?'Illustrative demo stock only. This vehicle or part is not a live offer. ':''}Seller labels describe the listing account. Check the seller, ownership and vehicle/part details before paying.</p><div class="dialog-actions"><button class="button button-dark" data-inquire="${esc(item.id)}">Ask the seller <span>↗</span></button>${item.availability&&item.availability!=='available'?'':`<button class="button button-accent" data-buy="${esc(item.id)}">${part?'Request to buy':'Explore payment options'} <span>↗</span></button>`}${canDelete?`<button class="button button-delete" data-delete-listing="${esc(item.id)}">Delete my listing</button>`:''}</div>`) }
function inquiry(id,quote=false){const item=findListing(id);openDialog(`<div class="dialog-eyebrow">${quote?'Request a quote':'Contact seller'}</div><h2 class="dialog-title" id="dialog-title">${quote?'Get an offer for this listing':'Start a conversation'}</h2><p class="dialog-lede">${item?`Your message will be about <strong>${esc(item.make+' '+item.model)}</strong> from ${esc(item.sellerName)}.`:'Tell sellers what you are looking for and we’ll prepare a request.'}</p><form class="dialog-form" data-demo-form data-success="Your request is ready. Seller messaging will be connected in the next build." ><div class="form-row"><div class="form-field"><label for="inq-name">Your name</label><input id="inq-name" name="name" required placeholder="Full name"></div><div class="form-field"><label for="inq-phone">Phone number</label><input id="inq-phone" name="phone" type="tel" required placeholder="+254 7xx xxx xxx"></div></div><div class="form-field"><label for="inq-message">${quote?'What would you like quoted?':'Message'}</label><textarea id="inq-message" name="message" required>${item?(quote?'Please send me your best offer and availability.':'Hi, I’m interested. Is this listing still available?'):''}</textarea></div><div class="form-help">This prototype does not send messages yet.</div><button class="button button-dark form-submit" type="submit">${quote?'Prepare quote request':'Prepare inquiry'} <span>↗</span></button></form>`)}
function payment(id){const item=findListing(id);openDialog(`<div class="dialog-eyebrow">Purchase options</div><h2 class="dialog-title" id="dialog-title">Choose how you’d like to pay.</h2><p class="dialog-lede">${item?`For ${esc(item.make+' '+item.model)} · ${money(item.price)}`:''} Select a method to see the intended checkout path.</p><div class="payment-options"><button class="payment-option" data-method="Cash / pay seller"><span class="payment-symbol">KSh</span><span><strong>Cash / pay seller</strong><small>Arrange payment with seller</small></span></button><button class="payment-option" data-method="Debit or credit card"><span class="payment-symbol">▰</span><span><strong>Debit or credit card</strong><small>Card checkout integration</small></span></button><button class="payment-option" data-method="Mobile money"><span class="payment-symbol">M</span><span><strong>Mobile money</strong><small>Kenyan wallet providers</small></span></button><button class="payment-option" data-method="Bank transfer"><span class="payment-symbol">↔</span><span><strong>Bank transfer</strong><small>Bank and PesaLink rails</small></span></button><button class="payment-option" data-method="Financing / credit"><span class="payment-symbol">%</span><span><strong>Financing / credit</strong><small>Subject to a lender</small></span></button><button class="payment-option" data-method="Cryptocurrency"><span class="payment-symbol">₿</span><span><strong>Cryptocurrency</strong><small>Where legally supported</small></span></button></div><div class="prototype-note" id="payment-note">Payment selection is a preview. No payment is collected in this prototype; provider, seller, lender and compliance connections must be implemented before checkout.</div><div class="dialog-actions"><button class="button button-dark" data-inquire="${esc(id)}">Ask seller about payment <span>↗</span></button></div>`)}
let sellerDraft=null;let selectedPhotos=[];let previewUrls=[];
function sellForm(initial=''){if(customerAccount?.category==='Buyer'){showToast('Buyer accounts cannot publish listings.');return}sellerDraft=null;selectedPhotos=[];previewUrls.forEach(url=>URL.revokeObjectURL(url));previewUrls=[];openDialog(`<div class="dialog-eyebrow">Seller onboarding · step 1 of 2</div><h2 class="dialog-title" id="dialog-title">Put your listing in motion.</h2><p class="dialog-lede">Tell us who is offering the item. We’ll make that relationship clear to buyers.</p><form class="dialog-form" data-seller-form><div class="photo-upload-step"><div class="photo-upload-intro"><strong>Add photos to your listing</strong><span>Choose pictures saved on your device, or take a new one.</span></div><div class="upload-actions"><label class="upload-action" for="seller-photos">Upload photo/s</label></div><input class="photo-file-control" id="seller-photos" name="photos" type="file" accept="image/jpeg,image/png,image/webp,.heic,.heif" multiple aria-label="Choose saved photos from your device"><div class="photo-previews" id="photo-preview"></div><span class="form-help">Up to 4 photos, 10 MB each. Your pictures are attached to this listing.</span></div><div class="form-row"><div class="form-field"><label for="seller-name">Your name</label><input id="seller-name" name="name" required placeholder="Contact person"></div><div class="form-field"><label for="seller-phone">Phone number</label><input id="seller-phone" name="phone" type="tel" required placeholder="+254 7xx xxx xxx"></div></div><div class="form-field"><label for="seller-email">Email for receipts and admin contact</label><input id="seller-email" name="email" type="email" required autocomplete="email" placeholder="you@example.com"></div><div class="form-row"><div class="form-field"><label for="seller-role">Seller type</label><select id="seller-role" name="role" required><option value="">Choose one</option><option ${initial==='Private owner'?'selected':''}>Private owner</option><option ${initial==='Broker / agent'?'selected':''}>Broker / agent</option><option ${initial==='Dealership'?'selected':''}>Dealership</option><option ${initial==='Organization'?'selected':''}>Organization / fleet</option><option ${initial==='Parts seller'?'selected':''}>Parts seller</option></select></div><div class="form-field"><label for="seller-location">Location</label><select id="seller-location" name="location" required><option value="">Select county/city</option><option>Nairobi</option><option>Mombasa</option><option>Kiambu</option><option>Nakuru</option><option>Kisumu</option><option>Other Kenya</option></select></div></div><div class="form-field hidden" id="organization-field"><label for="organization-name">Business / organization display name</label><input id="organization-name" name="organization" placeholder="Name buyers will see"><span class="form-help">Shown on your listings when you sell as a business.</span></div><div class="form-field hidden" id="broker-field"><label class="check-label"><input type="checkbox" name="broker-public" checked> Show my broker profile publicly <span class="form-help">You can choose otherwise.</span></label></div><div class="form-field"><label for="listing-kind">What would you like to list?</label><select id="listing-kind" name="kind"><option>Car</option><option>Spare part</option></select></div><button class="button button-dark form-submit" type="submit">Continue to listing details <span>↗</span></button></form>`);if(customerAccount){$('#seller-name').value=customerAccount.name;$('#seller-email').value=customerAccount.email;$('#seller-email').readOnly=true;$('#seller-role').value=customerAccount.category;$('#seller-role').addEventListener('change',()=>{$('#seller-role').value=customerAccount.category;syncSellerFields()});$('#organization-name').value=customerAccount.organization;if(customerAccount.category==='Parts seller'){$('#listing-kind').value='Spare part';$('#listing-kind').addEventListener('change',()=>{$('#listing-kind').value='Spare part'})}}syncSellerFields()}
function showListingForm(){const part=sellerDraft.kind==='Spare part';const fields=part?`<div class="form-row"><div class="form-field"><label for="listing-make">Compatible car make</label><input id="listing-make" name="make" required placeholder="e.g. Toyota"></div><div class="form-field"><label for="listing-model">Compatible model</label><input id="listing-model" name="model" required placeholder="e.g. Harrier"></div></div><div class="form-row"><div class="form-field"><label for="listing-year">Compatible year(s)</label><input id="listing-year" name="year" required placeholder="e.g. 2018–2021"></div><div class="form-field"><label for="listing-category">Part category</label><input id="listing-category" name="category" required placeholder="e.g. Brakes"></div></div><div class="form-row"><div class="form-field"><label for="listing-condition">Part condition</label><select id="listing-condition" name="condition"><option>New genuine</option><option>New aftermarket</option><option>Used import</option><option>Refurbished</option><option>Other</option></select></div><div class="form-field"><label for="listing-name">Part name / number</label><input id="listing-name" name="name" required placeholder="e.g. Front brake pad set"></div></div>`:`<div class="form-row"><div class="form-field"><label for="listing-make">Make</label><input id="listing-make" name="make" required placeholder="e.g. Toyota"></div><div class="form-field"><label for="listing-model">Model / trim</label><input id="listing-model" name="model" required placeholder="e.g. Harrier 2.0 Premium"></div></div><div class="form-row"><div class="form-field"><label for="listing-year">Year</label><input id="listing-year" name="year" required type="number" min="1950" max="2027" placeholder="2020"></div><div class="form-field"><label for="listing-mileage">Mileage (km)</label><input id="listing-mileage" name="mileage" type="number" min="0" placeholder="e.g. 45000"></div></div><div class="form-row"><div class="form-field"><label for="listing-condition">Condition</label><select id="listing-condition" name="condition"><option>Locally used</option><option>Foreign used</option><option>Brand new</option><option>Certified pre-owned</option></select></div><div class="form-field"><label for="listing-body">Body type</label><select id="listing-body" name="body"><option>SUV</option><option>Saloon</option><option>Hatchback</option><option>Wagon</option><option>Pickup</option><option>Van</option><option>Other</option></select></div></div>`;openDialog(`<div class="dialog-eyebrow">Create a listing · step 2 of 2</div><h2 class="dialog-title" id="dialog-title">${part?'Add your spare part.':'Add your car.'}</h2><p class="dialog-lede">Add clear photos from your device. They’ll be stored with this listing.</p><form class="dialog-form" data-listing-form data-kind="${part?'parts':'cars'}">${fields}<div class="form-row"><div class="form-field"><label for="listing-price">Price (KES)</label><input id="listing-price" name="price" type="number" min="1" required placeholder="e.g. 2500000"></div><div class="form-field"><label for="listing-location">Location</label><input id="listing-location" name="location" required value="${esc(sellerDraft.location)}" placeholder="Town or county"></div></div><div class="form-field"><label for="listing-description">Description</label><textarea id="listing-description" name="description" required placeholder="Share the details buyers should know"></textarea></div><div class="form-field"><label for="listing-photos">Photos <span class="form-help">Choose up to 4 photos (including HEIC/HEIF), max 10 MB each.</span></label><div class="upload-zone" id="upload-zone"><span class="upload-icon">↑</span><strong>Upload photos from your device</strong><small>Choose existing photos or take a new one</small><div class="upload-actions"><label class="upload-action" for="listing-photos">Upload photo/s</label></div><input class="photo-file-control" id="listing-photos" name="photos" type="file" accept="image/jpeg,image/png,image/webp,.heic,.heif" multiple aria-label="Choose photos from this device"></div><div class="photo-previews" id="photo-preview"></div><span class="form-help">When the site is opened through the local upload server, photos are stored with the listing. Opening this file directly only saves a browser preview.</span></div><section class="listing-fee-summary" aria-label="Listing fee estimate">${part?`<strong>Parts listing fee</strong><p>Parts pricing is still to be decided.</p>`:sellerDraft.role==="Private owner"?`<strong>Private vehicle listing</strong><label for="listing-term">Choose advertising period</label><select id="listing-term" name="listing_term"><option value="7">7 days · KES 500</option><option value="30">30 days · KES 1,500</option></select><label for="listing-payment-method">Choose a payment method</label><select id="listing-payment-method" name="listing_payment_method"><option value="">Choose a payment method</option><option>M-Pesa</option><option>Airtel Money</option><option>Visa / Mastercard</option><option>PesaLink bank transfer</option><option>Apple Pay</option><option>Google Pay</option><option value="usdt-tron">USDT · Tron (TRC20)</option><option value="usdt-ethereum">USDT · Ethereum (ERC20)</option><option value="usdc-ethereum">USDC · Ethereum (ERC20)</option><option value="usdc-solana">USDC · Solana (SPL)</option><option value="bitcoin-mainnet">Bitcoin · Bitcoin mainnet</option></select>`:`<strong>Choose a broker/dealer plan</strong><label for="listing-plan">Marketplace stock capacity</label><select id="listing-plan" name="listing_plan"><option value="starter-weekly">Starter · up to 10 cars · KES 750/week</option><option value="starter-monthly">Starter · up to 10 cars · KES 2,250/month</option><option value="growth">Growth · up to 50 cars · request a quote</option><option value="pro">Pro · up to 150 cars · request a quote</option><option value="fleet">Fleet · up to 300 cars · request a quote</option></select><label for="listing-payment-method">Preferred payment method</label><select id="listing-payment-method" name="listing_payment_method"><option value="">Choose a payment method</option><option>M-Pesa</option><option>Airtel Money</option><option>Visa / Mastercard</option><option>PesaLink bank transfer</option><option>Apple Pay</option><option>Google Pay</option><option value="usdt-tron">USDT · Tron (TRC20)</option><option value="usdt-ethereum">USDT · Ethereum (ERC20)</option><option value="usdc-ethereum">USDC · Ethereum (ERC20)</option><option value="usdc-solana">USDC · Solana (SPL)</option><option value="bitcoin-mainnet">Bitcoin · Bitcoin mainnet</option></select><p>Monthly price is about 25% lower than paying weekly. Larger capacity prices require a confirmed quote.</p>`}<p class="form-help fee-checkout-note">M-Pesa sends a payment prompt to your number. Other supported methods open secure Paystack checkout. Crypto payments are not connected.</p></section><button class="button button-dark form-submit" type="submit">Add listing to marketplace <span>↗</span></button><button class="back-link" type="button" id="back-to-seller">← Back to seller details</button></form>`);
  const form = dialogContent.querySelector('[data-listing-form]');
  if (!part && customerAccount) {
    form.dataset.submission = crypto.randomUUID().replaceAll('-', '');
    if (sellerDraft.role !== 'Private owner') configureAllowance(form);
  }
}

async function configureAllowance(form) {
  const button = form.querySelector('button[type="submit"]');
  const panel = form.querySelector('.listing-fee-summary');
  button.disabled = true;
  form.dataset.checking = 'true';
  try {
    const plan = await customerApi('/api/account/allowance');
    if (!form.isConnected) return;
    if (plan.remaining) {
      form.dataset.allowance = 'true';
      panel.innerHTML = allowanceMarkup(plan);
      button.textContent = 'Use 1 slot and save car';
    }
    delete form.dataset.checking;
    button.disabled = false;
  } catch (error) {
    panel.textContent = 'Could not check your plan. Reopen the form before paying.';
  }
}

function renderPhotoPreview(){const box=$('#photo-preview');if(!box)return;previewUrls.forEach(url=>URL.revokeObjectURL(url));previewUrls=selectedPhotos.map(file=>URL.createObjectURL(file));box.innerHTML=selectedPhotos.map((file,i)=>`<div class="photo-preview"><img src="${previewUrls[i]}" alt="Selected listing photo ${i+1}"><button type="button" data-remove-photo="${i}" aria-label="Remove ${esc(file.name)}">×</button><span>${esc(file.name)}</span></div>`).join('')}
function addPhotoFiles(chosen){const valid=chosen.filter(file=>(file.type.startsWith('image/')||/\.(heic|heif)$/i.test(file.name))&&file.size<=10*1024*1024);if(valid.length!==chosen.length)showToast('Choose image files up to 10 MB each.');const available=Math.max(0,4-selectedPhotos.length);selectedPhotos=[...selectedPhotos,...valid.slice(0,available)];if(valid.length>available)showToast('A listing can have up to 4 photos.');renderPhotoPreview()}
function selectPhotos(input){addPhotoFiles([...input.files]);input.value=''}
function compressPhoto(file){return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onerror=()=>reject(new Error('Could not read photo'));reader.onload=()=>{const image=new Image();image.onerror=()=>reject(new Error('Could not decode photo'));image.onload=()=>{const scale=Math.min(1,1600/image.width,1200/image.height);const canvas=document.createElement('canvas');canvas.width=Math.round(image.width*scale);canvas.height=Math.round(image.height*scale);const context=canvas.getContext('2d');context.fillStyle='#ffffff';context.fillRect(0,0,canvas.width,canvas.height);context.drawImage(image,0,0,canvas.width,canvas.height);resolve(canvas.toDataURL('image/jpeg',.78))};image.src=reader.result};reader.readAsDataURL(file)})}
async function collectHostedListingFee(form,values){const part=form.dataset.kind==='parts';if(part)return '';const plan=sellerDraft.role==='Private owner'?`private-${values.listing_term||'7'}`:values.listing_plan;const method=values.listing_payment_method||'';if(!sellerDraft.email)throw new Error('Add an email address to receive the payment receipt.');if(!method)throw new Error('Choose a payment method before continuing.');if(method.startsWith('usdt-')||method.startsWith('usdc-')||method.startsWith('bitcoin-'))throw new Error('Crypto checkout is not configured yet. No payment was taken and no photos were uploaded.');if(['growth','pro','fleet'].includes(plan))throw new Error('This stock capacity needs a confirmed price quote before listing. No photos were uploaded.');const checkout=window.open('about:blank','drive-market-checkout');if(!checkout)throw new Error('Your browser blocked the payment window. Allow pop-ups for Drive Market, then retry.');try{const response=await fetch('/api/listing-payments/initialize',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:sellerDraft.email,seller_type:sellerDraft.role,account_required:!!customerAccount,plan,payment_method:method})});const initialized=await response.json().catch(()=>({}));if(!response.ok)throw new Error(initialized.error||`Could not start payment (HTTP ${response.status}).`);const destination = new URL(initialized.authorization_url);
    if (destination.origin !== 'https://checkout.paystack.com') {
      throw new Error('Unexpected payment address. Checkout stopped.');
    }
    checkout.opener = null;
    checkout.location.replace(destination.href);
    const deadline=Date.now()+5*60*1000;while(Date.now()<deadline){await new Promise(resolve=>setTimeout(resolve,4000));const checked=await fetch(`/api/listing-payments/verify?reference=${encodeURIComponent(initialized.reference)}`,{cache:'no-store'});const result=await checked.json().catch(()=>({}));if(!checked.ok)throw new Error(result.error||'Could not verify payment. Your photos were not uploaded.');if(result.status==='paid'){try{checkout.close()}catch{}return initialized.reference}}throw new Error('Payment is not confirmed yet. Keep the checkout open and try again; no photos were uploaded.')}catch(error){try{checkout.close()}catch{}throw error}}
dialogContent.addEventListener('change',event=>{
  if(event.target.name!=='listing_payment_method')return;
  const form=event.target.closest('form');
  if(!form)return;
  form.querySelector('.mpesa-phone-field')?.remove();
  const note=form.querySelector('.fee-checkout-note');
  if(event.target.value==='M-Pesa'&&note){
    const field=document.createElement('div');
    field.className='form-field mpesa-phone-field';
    field.innerHTML='<label for="listing-mpesa-phone">M-Pesa number to receive the prompt</label><input id="listing-mpesa-phone" name="mpesa_phone" type="tel" required placeholder="0712345678" autocomplete="tel">';
    field.querySelector('input').value=sellerDraft?.phone||'';
    note.before(field);
  }
});

async function collectListingFee(form,values){
  if(form.dataset.kind==='parts')return '';
  if(values.listing_payment_method!=='M-Pesa')return collectHostedListingFee(form,values);
  const plan=sellerDraft.role==='Private owner'?`private-${values.listing_term||'7'}`:values.listing_plan;
  const phone=(values.mpesa_phone||'').replace(/[\s()\-]/g,'');
  if(!sellerDraft.email)throw new Error('Add an email address to receive the payment receipt.');
  if(!/^(?:\+?254|0)[17]\d{8}$/.test(phone))throw new Error('Enter a valid Kenyan M-Pesa number, such as 0712345678.');
  const status=form.querySelector('.submit-status');
  const cacheKey=`driveMarketMpesa:${sellerDraft.email}:${sellerDraft.role}:${plan}:${phone}`;
  let requestId=sessionStorage.getItem(cacheKey);
  if(!requestId){
    requestId=Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');
    sessionStorage.setItem(cacheKey,requestId);
  }
  const response=await fetch('/api/listing-payments/initialize',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:sellerDraft.email,seller_type:sellerDraft.role,account_required:!!customerAccount,plan,payment_method:'M-Pesa',phone,request_id:requestId})});
  const initialized=await response.json().catch(()=>({}));
  if(initialized.status==='failed')sessionStorage.removeItem(cacheKey);
  if(!response.ok)throw new Error(initialized.error||'Could not start the M-Pesa request.');
  const deadline=Date.now()+190000;
  const message=initialized.test_mode?'Paystack test mode simulates M-Pesa using 0710000000. No real phone prompt is sent.':'Check your phone for the M-Pesa prompt and approve the payment.';
  while(Date.now()<deadline){
    if(status)status.textContent=message+' Waiting for payment confirmation…';
    await new Promise(resolve=>setTimeout(resolve,10000));
    let checked;
    try{checked=await fetch(`/api/listing-payments/verify?reference=${encodeURIComponent(initialized.reference)}`,{cache:'no-store'});}catch{continue}
    const result=await checked.json().catch(()=>({}));
    if(!checked.ok){
      if(status)status.textContent='Payment verification unavailable. Retrying the same request. No photos uploaded.';
      if(result.retryable===false)throw new Error(result.error);
      continue;
    }
    if(result.status==='paid')return initialized.reference;
    if(['used','expired'].includes(result.status)){
      sessionStorage.removeItem(cacheKey);
      throw new Error('This payment has been used or expired. Check My account before another payment.');
    }
    if(result.status==='failed'){
      sessionStorage.removeItem(cacheKey);
      throw new Error('The M-Pesa payment failed or expired. You can request a new prompt.');
    }
  }
  throw new Error('Payment is still unconfirmed. Retry to check the same request before starting another. No photos were uploaded.');
}

async function publishLocalListing(form){
  if(form.dataset.checking || form.querySelector('button[type="submit"]').disabled)return;
  const covered=form.dataset.allowance==='true';
  if(selectedPhotos.length===0){showToast('Add at least one photo to continue.');$('#listing-photos').focus();return}
  if(location.protocol==='file:'){showToast('Open Drive Market at http://127.0.0.1:8010 to publish a listing.');return}
  const values=Object.fromEntries(new FormData(form).entries());
  const part=form.dataset.kind==='parts';
  const role=sellerDraft.role;
  const sellerType=part?'Parts seller':role==='Organization / fleet'?'Organization':role;
  const sellerName=role==='Broker / agent'&&!sellerDraft.brokerPublic?'Private broker profile':((sellerDraft.organization||'').trim()||sellerDraft.name);
  const payload=new FormData();
  payload.append('kind',part?'parts':'cars');
  payload.append('year',values.year||'');
  payload.append('make',values.make||'');
  payload.append('model',values.model||'');
  payload.append('price',values.price||'');
  payload.append('location',values.location||'');
  payload.append('condition',values.condition||'');
  payload.append('description',values.description||'');
  payload.append('seller_type',role);
  payload.append('seller_name',sellerName);
  payload.append('seller_phone',sellerDraft.phone);
  payload.append('seller_email',sellerDraft.email||'');
  payload.append('broker_public',String(sellerDraft.brokerPublic));
  const ownerToken=makeOwnerToken();
  payload.append('owner_token',ownerToken);
  if(customerAccount)payload.append('account_required','true');
  payload.append('body',values.body||'');
  payload.append('category',values.category||'');
  payload.append('name',values.name||'');
  payload.append('mileage',values.mileage||'');
  for(const photo of selectedPhotos)payload.append('images',photo,photo.name);

  const button=form.querySelector('button[type="submit"]');
  const originalButton=button.innerHTML;
  let status=form.querySelector('.submit-status');
  if(!status){status=document.createElement('p');status.className='submit-status';status.setAttribute('role','status');button.before(status)}
  button.disabled=true;
  button.innerHTML=part||covered?'Preparing upload…':'Start secure payment…';
  status.textContent=part||covered?'Preparing listing and photos…':'Complete and verify the advertising fee first. Your photos will not be uploaded before payment confirmation.';
  try{
    if(form.dataset.submission)payload.append('submission_id',form.dataset.submission);
    if(covered)payload.append('use_allowance','true');
    const paymentReference=covered?'':await collectListingFee(form,values);
    if(paymentReference)payload.append('payment_reference',paymentReference);
    button.innerHTML='Uploading photos…';
    status.textContent=part||covered?'Uploading listing details and photos…':'Payment verified. Uploading listing details and photos…';
    const serverListing=await new Promise((resolve,reject)=>{
      const request=new XMLHttpRequest();
      request.open('POST','/api/listings');
      request.responseType='json';
      request.timeout=120000;
      request.upload.onprogress=event=>{if(event.lengthComputable){const percent=Math.round(event.loaded/event.total*100);status.textContent=percent<100?`Uploading photos… ${percent}%`:'Photos uploaded. Saving your listing…';button.innerHTML=percent<100?`Uploading… ${percent}%`:'Saving listing…'}};
      request.onload=()=>{let data=request.response;if(!data){try{data=JSON.parse(request.responseText)}catch{data={}}}if(request.status>=200&&request.status<300){resolve(data)}else{reject(new Error(data.error||`Upload server returned HTTP ${request.status}.`))}};
      request.onerror=()=>reject(new Error('Could not reach the upload server. Check that Drive Market is running, then retry.'));
      request.ontimeout=()=>reject(new Error('The upload took too long. Try fewer or smaller photos, then retry.'));
      request.onabort=()=>reject(new Error('The upload was cancelled. You can retry.'));
      request.send(payload);
    });
    if(!serverListing?.id)throw new Error('The server did not confirm that it saved the listing. Check server.log before retrying.');
    if(values.listing_payment_method==='M-Pesa'){
      const plan=role==='Private owner'?`private-${values.listing_term||'7'}`:values.listing_plan;
      const phone=(values.mpesa_phone||'').replace(/[\s()\-]/g,'');
      sessionStorage.removeItem(`driveMarketMpesa:${sellerDraft.email}:${role}:${plan}:${phone}`);
    }
    if(!customerAccount){try{const tokens=JSON.parse(localStorage.getItem('driveMarketOwnerTokens')||'{}');tokens[serverListing.id]=ownerToken;localStorage.setItem('driveMarketOwnerTokens',JSON.stringify(tokens))}catch{}}
    const listing={...serverListing,ownerToken:customerAccount?'':ownerToken,sellerType:serverListing.sellerType==='Organization / fleet'?'Organization':serverListing.sellerType};
    if(listing.status!=='hidden')(part?parts:cars).unshift(listing);
    selectedPhotos=[];
    previewUrls.forEach(url=>URL.revokeObjectURL(url));
    previewUrls=[];
    sellerDraft=null;
    closeDialog();
    setMode(part?'parts':'cars',true);
    showToast(listing.status==='hidden'?'Listing saved as hidden.':'Listing and photos uploaded successfully.');
  }catch(error){
    status.textContent=error.message||'The listing could not be uploaded. Your details and photos are still here; retry when ready.';
    showToast(error.message||'The listing could not be uploaded. Please retry.');
  }finally{
    button.disabled=false;
    button.innerHTML=originalButton;
  }
}async function loadDemoListings(){try{const response=await fetch('/api/demo-listings');if(!response.ok)return;const demos=await response.json();const addedCars=demos.filter(item=>item.mode==='cars');const addedParts=demos.filter(item=>item.mode==='parts');cars=[...addedCars,...cars.filter(item=>!item.demo&&!addedCars.some(sample=>sample.id===item.id))];parts=[...addedParts,...parts.filter(item=>!item.demo&&!addedParts.some(sample=>sample.id===item.id))];render()}catch{}}async function loadServerListings(){try{const response=await fetch('/api/listings');if(!response.ok)return;const records=await response.json();records.reverse().forEach(item=>{if(item.sellerType==='Organization / fleet')item.sellerType='Organization';const target=item.mode==='parts'?parts:cars;if(!target.some(existing=>existing.id===item.id))target.unshift(item)});render()}catch{}}function loadLocalListings(){try{const records=JSON.parse(localStorage.getItem('driveMarketLocalListings')||'[]');records.reverse().forEach(item=>{if((item.mode==='parts'?parts:cars).some(existing=>existing.id===item.id))return;(item.mode==='parts'?parts:cars).unshift(item)});render()}catch{}}
async function deleteListing(id){const item=findListing(id);if(!item)return;const token=ownerTokenFor(item);if(!token){showToast('This device does not have the owner key for this listing.');return}if(!window.confirm(`Delete your ${item.make} ${item.model} listing? This cannot be undone.`))return;try{const response=await fetch(`/api/listings/${encodeURIComponent(id)}`,{method:'DELETE',headers:{'X-Listing-Owner-Token':token}});let result={};try{result=await response.json()}catch{}if(!response.ok)throw new Error(result.error||'The listing could not be deleted.');cars=cars.filter(listing=>listing.id!==id);parts=parts.filter(listing=>listing.id!==id);state.saved.delete(id);try{localStorage.setItem('driveMarketSaved',JSON.stringify([...state.saved]))}catch{showToast('Changes to saved listings only last on this page.')}try{const tokens=JSON.parse(localStorage.getItem('driveMarketOwnerTokens')||'{}');delete tokens[id];localStorage.setItem('driveMarketOwnerTokens',JSON.stringify(tokens))}catch{}closeDialog();render();showToast('Your listing and its photos were deleted.')}catch(error){showToast(error.message||'Could not delete this listing. Please retry.')}}
document.addEventListener('click',event=>{const button=event.target.closest('[data-delete-listing]');if(button){event.stopPropagation();deleteListing(button.dataset.deleteListing)}});
function quoteForm(isPart=false){state.mode=isPart?'parts':'cars';setMode(state.mode,false);openDialog(`<div class="dialog-eyebrow">${isPart?'Parts request':'Dealer quote'}</div><h2 class="dialog-title" id="dialog-title">Tell sellers what you need.</h2><p class="dialog-lede">Share a few details so relevant sellers can prepare an offer. This prototype will not send the request yet.</p><form class="dialog-form" data-demo-form data-success="Your request is prepared. Seller routing will be connected in the next build."><div class="form-row"><div class="form-field"><label for="quote-name">Your name</label><input id="quote-name" required placeholder="Full name"></div><div class="form-field"><label for="quote-phone">Phone number</label><input id="quote-phone" required type="tel" placeholder="+254 7xx xxx xxx"></div></div><div class="form-row"><div class="form-field"><label for="quote-vehicle">${isPart?'Vehicle make / model':'Vehicle make / model'}</label><input id="quote-vehicle" required placeholder="e.g. Toyota Harrier"></div><div class="form-field"><label for="quote-budget">Budget (KES)</label><input id="quote-budget" type="number" min="0" placeholder="Optional"></div></div><div class="form-field"><label for="quote-details">${isPart?'Part needed and fitment details':'What are you looking for?'}</label><textarea id="quote-details" required placeholder="Add condition, year, trim or other details"></textarea></div><button class="button button-dark form-submit" type="submit">Prepare request <span>↗</span></button></form>`)}
function syncSellerFields(){const role=$('#seller-role');if(!role)return;const business=['Dealership','Organization / fleet','Parts seller'].includes(role.value);$('#organization-field').classList.toggle('hidden',!business);$('#organization-name').required=business;$('#broker-field').classList.toggle('hidden',role.value!=='Broker / agent')}
function toggleSave(id){if(state.saved.has(id)){state.saved.delete(id);showToast('Removed from saved listings.')}else{state.saved.add(id);showToast('Saved for later.')}try{localStorage.setItem('driveMarketSaved',JSON.stringify([...state.saved]))}catch{showToast('Changes to saved listings only last on this page.')}render()}

document.addEventListener('click',event=>{const mode=event.target.closest('[data-mode]');if(mode){setMode(mode.dataset.mode);return}const nav=event.target.closest('[data-mode-link]');if(nav){event.preventDefault();setMode(nav.dataset.modeLink,true);return}const fav=event.target.closest('[data-favorite]');if(fav){event.stopPropagation();toggleSave(fav.dataset.favorite);return}const open=event.target.closest('[data-open]');if(open){detail(open.dataset.open);return}const ask=event.target.closest('[data-inquire]');if(ask){const id=ask.dataset.inquire;inquiry(id);return}const buy=event.target.closest('[data-buy]');if(buy){payment(buy.dataset.buy);return}const save=event.target.closest('#open-sell,#sell-bottom,#cta-sell')||event.target.closest('[data-open-sell]');if(save){event.preventDefault();sellForm(save.dataset.openSell||'');return}const req=event.target.closest('#request-quote');if(req){quoteForm(false);return}if(event.target.closest('#request-part')){quoteForm(true);return}if(event.target.closest('#browse-parts')){setMode('parts',true);return}if(event.target.closest('#cta-browse')){setMode('cars',true);return}if(event.target.closest('#show-saved')){showSaved();return}const filter=event.target.closest('[data-seller]');if(filter){state.seller=filter.dataset.seller;$$('[data-seller]').forEach(b=>b.classList.toggle('selected',b===filter));render();return}if(event.target.closest('#clear-filters')){state.query='';state.location='';state.budget='';state.seller='';$('#search-input').value='';$('#location-select').value='';$('#budget-select').value='';$$('[data-seller]').forEach(b=>b.classList.toggle('selected',!b.dataset.seller));render();return}if(event.target.closest('#sort-button')){state.sort=state.sort==='newest'?'price-asc':state.sort==='price-asc'?'price-desc':'newest';$('#sort-button').innerHTML='Sort: '+({newest:'Newest', 'price-asc':'Price low to high','price-desc':'Price high to low'}[state.sort])+' <span>⌄</span>';render();return}const paymentOption=event.target.closest('[data-method]');if(paymentOption){$$('[data-method]').forEach(b=>b.classList.toggle('selected',b===paymentOption));$('#payment-note').textContent=`${paymentOption.dataset.method} selected. This is a preview only; checkout and provider integration are not active.`;return}if(event.target.closest('#dialog-close'))closeDialog();if(event.target.closest('#load-more'))showToast('You’re viewing all sample listings in this prototype.');});
$('#search-form').addEventListener('submit',e=>{e.preventDefault();state.query=$('#search-input').value.trim();state.location=$('#location-select').value;state.budget=$('#budget-select').value;setMode(state.mode,true)});
$$('.popular-search').forEach(button=>button.addEventListener('click',()=>{const q=button.dataset.query;$('#search-input').value=q.includes('under')?'':q;if(q.includes('under'))$('#budget-select').value='2000000';state.query=$('#search-input').value.trim();state.budget=$('#budget-select').value;render();$('#cars').scrollIntoView({behavior:'smooth'})}));
$('#menu-toggle').addEventListener('click',()=>{const nav=$('.main-nav');const open=nav.classList.toggle('open');$('#menu-toggle').setAttribute('aria-expanded',String(open))});
$('#seller-filters').addEventListener('click',e=>{if(e.target.closest('[data-seller]')){$$('[data-seller]').forEach(b=>b.classList.toggle('selected',b===e.target.closest('[data-seller]')))}});
$('#dialog-content').addEventListener('change',e=>{if(e.target.id==='seller-role')syncSellerFields();if(['seller-photos','seller-camera','listing-photos','listing-camera'].includes(e.target.id))selectPhotos(e.target)});
$('#dialog-content').addEventListener('dragover',e=>{const zone=e.target.closest('.upload-zone');if(zone){e.preventDefault();zone.classList.add('dragover')}});
$('#dialog-content').addEventListener('dragleave',e=>{const zone=e.target.closest('.upload-zone');if(zone)zone.classList.remove('dragover')});
$('#dialog-content').addEventListener('drop',e=>{const zone=e.target.closest('.upload-zone');if(!zone)return;e.preventDefault();zone.classList.remove('dragover');addPhotoFiles([...e.dataTransfer.files])});
$('#dialog-content').addEventListener('click',e=>{if(e.target.closest('#choose-photos')){$('#listing-photos').click();return}if(e.target.closest('#take-photo')){$('#listing-camera').click();return}const remove=e.target.closest('[data-remove-photo]');if(remove){const index=Number(remove.dataset.removePhoto);selectedPhotos.splice(index,1);renderPhotoPreview()}if(e.target.closest('#back-to-seller'))sellForm(sellerDraft?.role||'')});
$('#dialog-content').addEventListener('submit',e=>{if(e.target.matches('[data-seller-form]')){e.preventDefault();if(selectedPhotos.length===0){showToast('Upload at least one photo from your device before continuing.');return}const values=Object.fromEntries(new FormData(e.target).entries());sellerDraft={...values,brokerPublic:e.target.querySelector('[name="broker-public"]')?.checked??true};showListingForm();return}if(e.target.matches('[data-listing-form]')){e.preventDefault();publishLocalListing(e.target);return}if(!e.target.matches('[data-demo-form]'))return;e.preventDefault();const message=e.target.dataset.success;dialogContent.innerHTML=`<div class="success-box"><div class="success-icon">✓</div><h3>All set for now.</h3><p>${esc(message)}</p></div>`});
dialog.addEventListener('click',e=>{if(e.target===dialog)closeDialog()});
function showSaved(){const items=[...cars,...parts].filter(item=>state.saved.has(item.id));if(!items.length){openDialog('<div class="dialog-eyebrow">Your shortlist</div><h2 class="dialog-title" id="dialog-title">Nothing saved yet.</h2><p class="dialog-lede">Tap the heart on a car or part to keep it here while you browse.</p><button class="button button-dark" id="dialog-close">Keep browsing <span>↗</span></button>');return}openDialog(`<div class="dialog-eyebrow">Your shortlist</div><h2 class="dialog-title" id="dialog-title">Saved listings</h2><p class="dialog-lede">${items.length} listing${items.length===1?'':'s'} saved in this browser.</p><div style="display:grid;gap:9px">${items.map(item=>`<button class="payment-option" style="width:100%" data-open="${esc(item.id)}"><span><strong>${esc(item.make+' '+item.model)}</strong><small>${money(item.price)} · ${esc(item.location)} · ${esc(item.sellerName)}</small></span></button>`).join('')}</div>`) }
setMode('cars');loadDemoListings();loadLocalListings();loadServerListings();

















function removeExpiredCars(){
  const remaining=cars.filter(item=>!item.expiresAt||Date.parse(item.expiresAt)>Date.now());
  if(remaining.length!==cars.length){cars=remaining;render();}
}
setInterval(removeExpiredCars,30000);
window.addEventListener('focus',removeExpiredCars);
