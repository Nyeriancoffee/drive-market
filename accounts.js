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
  document.querySelector("#open-account").textContent = account ? "My account" : "Sign in";
}

async function refreshCustomer() {
  try { setCustomer(await customerApi("/api/account/me")); }
  catch (error) { if (error.status === 401) setCustomer(null); }
}

function customerForm(register = false) {
  openDialog(`<h2 class="dialog-title" id="dialog-title">${register ? "Create your account" : "Welcome back"}</h2>
    <p class="dialog-lede">${register ? "Choose the category that describes how you use Drive Market." : "Sign in to manage your Drive Market account."}</p>
    <form class="dialog-form" id="customer-form">
      ${register ? `<div class="form-field"><label for="customer-name">Full name</label><input id="customer-name" name="name" autocomplete="name" required minlength="2" maxlength="100"></div>
      <div class="form-field"><label for="customer-category">Account category</label><select id="customer-category" name="category" required>${customerCategories.map(role => '<option>' + esc(role) + '</option>').join("")}</select></div>
      <div class="form-field hidden" id="customer-organization-field"><label for="customer-organization">Business / organization name</label><input id="customer-organization" name="organization" autocomplete="organization" maxlength="160"></div>` : ""}
      <div class="form-field"><label for="customer-email">Email address</label><input id="customer-email" name="email" type="email" autocomplete="email" required maxlength="254"></div>
      <div class="form-field"><label for="customer-password">Password</label><input id="customer-password" name="password" type="password" autocomplete="${register ? "new-password" : "current-password"}" required maxlength="128" ${register ? 'minlength="12"' : ''}>${register ? '<span class="form-help">Use at least 12 characters. Choose a unique password.</span>' : ''}</div>
      <p class="account-message" role="status"></p>
      <button class="button button-dark form-submit" type="submit">${register ? "Create account" : "Sign in"}</button>
      <button class="back-link" type="button" id="customer-toggle">${register ? "Already have an account? Sign in" : "New to Drive Market? Create an account"}</button>
    </form>`);
  const form = document.querySelector("#customer-form");
  document.querySelector("#customer-toggle").onclick = () => customerForm(!register);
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
      setCustomer(await customerApi("/api/account/" + (register ? "register" : "login"), { method: "POST", body: JSON.stringify(data) }));
      await customerDashboard();
    } catch (error) { message.textContent = error.message; }
    finally { button.disabled = false; }
  };
}

async function customerDashboard() {
  if (!customerAccount) return customerForm();
  const account = customerAccount;
  openDialog(`<h2 class="dialog-title" id="dialog-title">My account</h2>
    <div class="account-profile"><strong>${esc(account.name)}</strong><span>${esc(account.category)}</span><span>${esc(account.email)}</span>${account.organization ? '<span>'+esc(account.organization)+'</span>' : ''}</div>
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
    const listings = await customerApi("/api/account/listings");
    panel.innerHTML = listings.length ? listings.map(item => `<article class="account-listing">
      <div><strong>${esc(item.make)} ${esc(item.model)}</strong><small>KES ${Number(item.price).toLocaleString("en-KE")} · ${item.status === "active" ? "Visible" : "Hidden"}</small></div>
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

document.querySelector("#open-account").addEventListener("click", async () => {
  await refreshCustomer();
  if (customerAccount) customerDashboard(); else customerForm();
});
refreshCustomer();
