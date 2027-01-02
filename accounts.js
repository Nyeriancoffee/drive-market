"use strict";
let customerAccount = null;
const customerCategories = ["Buyer", "Private owner", "Broker / agent", "Dealership", "Organization / fleet", "Parts seller"];

async function customerApi(path, options = {}) {
  const response = await fetch(path, { ...options, cache: "no-store", headers: { "Content-Type": "application/json", ...options.headers } });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(payload.error || "Request failed (HTTP " + response.status + ").");
    error.status = response.status;
    throw error;
  }
  return payload;
}

function setCustomer(account) {
  customerAccount = account;
  document.querySelector("#open-account").textContent = account ? "My account" : "Sign in / Sign up";
}

async function refreshCustomer() {
  try { setCustomer(await customerApi("/api/account/me")); }
  catch (error) { if (error.status === 401) setCustomer(null); }
}

function customerForm(register = false, reset = false) {
  openDialog(`${reset ? "" : `<div class="account-switch" role="group" aria-label="Account access">
    <button type="button" aria-pressed="${!register}" id="account-login">Sign in</button>
    <button type="button" aria-pressed="${register}" id="account-register">Sign up</button>
  </div>`}
    <h2 class="dialog-title" id="dialog-title">${reset ? "Reset your password" : register ? "Create your account" : "Welcome back"}</h2>
    <p class="dialog-lede">${reset ? "Use your private recovery code and choose a new password." : register ? "Choose the category that describes how you use Drive Market." : "Sign in to manage your Drive Market account."}</p>
    <form class="dialog-form" id="customer-form">
      ${register ? `<div class="form-field"><label for="customer-name">Full name</label><input id="customer-name" name="name" autocomplete="name" required minlength="2" maxlength="100"></div>
      <div class="form-field"><label for="customer-category">Account category</label><select id="customer-category" name="category" required>${customerCategories.map(role => '<option>' + esc(role) + '</option>').join("")}</select></div>
      <div class="form-field hidden" id="customer-organization-field"><label for="customer-organization">Business / organization name</label><input id="customer-organization" name="organization" autocomplete="organization" maxlength="160"></div>` : ""}
      <div class="form-field"><label for="customer-email">Email address</label><input id="customer-email" name="email" type="email" autocomplete="email" required maxlength="254"></div>
      <div class="form-field"><label for="customer-password">${reset ? "New password" : "Password"}</label><input id="customer-password" name="password" type="password" autocomplete="${register || reset ? "new-password" : "current-password"}" required maxlength="128" ${register || reset ? 'minlength="12"' : ''}>${register ? '<span class="form-help">Use at least 12 characters. Choose a unique password.</span>' : ''}</div>
      ${register || reset ? `<div class="form-field" id="code-box" ${reset ? "" : "hidden"}>
        <label for="customer-code">${reset ? "Recovery code" : "Email verification code"}</label>
        <input id="customer-code" name="code" autocomplete="one-time-code" maxlength="100" ${reset ? "required" : ""}>
        <button type="button" class="back-link" id="request-code" hidden>Email me a code</button></div>` :
        '<button type="button" class="back-link" id="forgot">Forgot password?</button>'}
      <p class="account-message" role="status"></p>
      <button class="button button-dark form-submit" type="submit">${reset ? "Reset password" : register ? "Create account" : "Sign in"}</button>
      ${reset ? '<button class="back-link" type="button" id="customer-toggle">Back to sign in</button>' : ""}
    </form>`);
  const form = document.querySelector("#customer-form");
  const switchMode = next => {
    const email = form.elements.email.value;
    customerForm(next);
    document.querySelector("#customer-email").value = email;
  };
  if (reset) form.querySelector("#customer-toggle").onclick = () => switchMode(false);
  else {
    document.querySelector("#account-login").onclick = () => register && switchMode(false);
    document.querySelector("#account-register").onclick = () => !register && switchMode(true);
  }
  if (!register && !reset) form.querySelector("#forgot").onclick = () => customerForm(false,true);
  else {
    const send = form.querySelector("#request-code");
    const message = form.querySelector(".account-message");
    customerApi("/api/account/options").then(options => {
      if (!options.mail) return;
      send.hidden = false;
      form.querySelector("#code-box").hidden = false;
      form.elements.code.required = true;
    }).catch(() => {});
    send.onclick = async () => {
      if (!form.elements.email.reportValidity()) return;
      send.disabled = true;
      try {
        await customerApi("/api/account/code", {method:"POST", body:JSON.stringify({
          email:form.elements.email.value, purpose:reset ? "reset" : "register"
        })});
        message.textContent = "Check your email. Your code expires in 10 minutes.";
      } catch (error) { message.textContent = error.message; }
      finally { send.disabled = false; }
    };
  }
  if (register) {
    const role = form.elements.category;
    role.onchange = () => {
      const business = ["Dealership", "Organization / fleet", "Parts seller"].includes(role.value);
      const shown = business || role.value === "Broker / agent";
      document.querySelector("#customer-organization-field").classList.toggle("hidden", !shown);
      form.elements.organization.required = business;
      if (!shown) form.elements.organization.value = "";
    };
    role.onchange();
  }
  form.onsubmit = async event => {
    event.preventDefault();
    const message = form.querySelector(".account-message");
    const button = form.querySelector('[type="submit"]');
    button.disabled = true;
    message.textContent = "Please wait…";
    try {
      const data = Object.fromEntries(new FormData(form));
      const action = reset ? "reset" : register ? "register" : "login";
      const account = await customerApi("/api/account/" + action, { method:"POST", body:JSON.stringify(data) });
      const recovery = account.recovery;
      delete account.recovery;
      setCustomer(account);
      if (recovery) {
        openDialog(`<h2 class="dialog-title" id="dialog-title">Save your recovery code</h2>
          <p class="dialog-lede">Store this code in your password manager. You can use it once to reset your password. We won’t show it again.</p>
          <div class="account-profile"><code style="overflow-wrap:anywhere;user-select:all">${esc(recovery)}</code></div>
          <button class="button button-dark" id="account-continue">Continue to my account</button>`);
        document.querySelector("#account-continue").onclick = customerDashboard;
        return;
      }
      await customerDashboard();
    } catch (error) { message.textContent = error.message; }
    finally { button.disabled = false; }
  };
}

function planDate(value) {
  return new Date(value).toLocaleString('en-KE', {dateStyle:'medium', timeStyle:'short', timeZone:'Africa/Nairobi'}) + ' EAT';
}

function allowanceMarkup(plan) {
  return `<strong>Starter · ${Number(plan.remaining)} of 10 car slots left</strong>
    <progress max="10" value="${10-Number(plan.remaining)}" style="display:block;width:100%;accent-color:#17533c;margin:10px 0" aria-label="Car slots used"></progress>
    <small>All cars expire ${esc(planDate(plan.expiresAt))}. Deleting a car does not restore its slot.</small>`;
}

async function customerDashboard() {
  if (!customerAccount) return customerForm();
  const account = customerAccount;
  openDialog(`<h2 class="dialog-title" id="dialog-title">My account</h2>
    <div class="account-profile"><strong>${esc(account.name)}</strong><span>${esc(account.category)}</span><span>${esc(account.email)}</span>${account.organization ? '<span>'+esc(account.organization)+'</span>' : ''}</div>
    <div id="account-plan" hidden></div>
    <div class="account-actions">${account.category !== "Buyer" ? '<button class="button button-dark" id="customer-sell">Create a listing</button>' : '<button class="button button-dark" id="customer-browse">Browse marketplace</button>'}
      <button class="outline-button" id="customer-logout">Sign out</button></div>
    <h3 class="account-subtitle">${account.category === "Buyer" ? "Your activity" : "My listings"}</h3>
    <div id="customer-listings" class="account-listings" aria-live="polite">Loading…</div><p class="account-message" role="status"></p>`);
  const panel = document.querySelector("#customer-listings");
  const message = panel.nextElementSibling;
  document.querySelector("#customer-logout").onclick = async () => {
    try { await customerApi("/api/account/logout", {method:"POST",body:"{}"}); setCustomer(null); closeDialog(); }
    catch (error) { message.textContent = error.message; }
  };
  if (account.category === "Buyer") {
    document.querySelector("#customer-browse").onclick = () => closeDialog();
    panel.textContent = "Browse cars and parts or save favourites on this device.";
    return;
  }
  document.querySelector("#customer-sell").onclick = () => sellForm(account.category);
  try {
    const planPanel = document.querySelector("#account-plan");
    if (["Dealership","Broker / agent","Organization / fleet"].includes(account.category)) {
      customerApi("/api/account/allowance").then(plan => {
        planPanel.hidden = false;
        planPanel.className = "listing-fee-summary";
        planPanel.innerHTML = plan.remaining ? allowanceMarkup(plan) : "<strong>No remaining car slots</strong><p>Choose a Starter plan when you list your next car.</p>";
      }).catch(() => { planPanel.hidden=false; planPanel.textContent="Plan details unavailable."; });
    }
    const listings = await customerApi("/api/account/listings");
    panel.innerHTML = listings.length ? listings.map(item => `<article class="account-listing">
      <div><strong>${esc(item.make)} ${esc(item.model)}</strong><small>KES ${Number(item.price).toLocaleString("en-KE")} · ${item.status === "active" ? "Visible" : item.status === "expired" ? "Expired" : "Hidden"}${item.expiresAt ? "<br>"+(item.status==="expired"?"Ended ":"Ends ")+esc(planDate(item.expiresAt)) : ""}</small></div>
      <button type="button" class="outline-button" data-owned-listing="${esc(item.id)}">Delete</button></article>`).join("") : "You have not published any listings from this account yet.";
    panel.onclick = async event => {
      const button = event.target.closest("[data-owned-listing]");
      if (!button || !confirm("Permanently delete this listing and its photos?")) return;
      button.disabled = true;
      try {
        await customerApi("/api/listings/" + encodeURIComponent(button.dataset.ownedListing), {method:"DELETE"});
        cars = cars.filter(item => item.id !== button.dataset.ownedListing);
        parts = parts.filter(item => item.id !== button.dataset.ownedListing);
        state.saved.delete(button.dataset.ownedListing);
        render();
        await customerDashboard();
      } catch (error) { message.textContent = error.message; button.disabled = false; }
    };
  } catch (error) { panel.textContent = error.message; if (error.status === 401) { setCustomer(null); customerForm(); } }
}

document.querySelector("#open-account").addEventListener("click", () => {
  if (customerAccount) customerDashboard(); else customerForm();
});
if (location.pathname === "/signup") {
  customerForm(true);
  history.replaceState(null, "", "/");
}
refreshCustomer();
