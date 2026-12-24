const localFixture = false;
const el = id => document.getElementById(id);
const say = text => { el("message").textContent = text; };
const money = row => row.currency + " " + (row.amount / 100).toFixed(2);
let session = "", selection = null, busy = false, expiry;

async function api(path, body, headers = {}) {
  if (session) headers.Authorization = "Bearer " + session;
  const response = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    body: body === null ? "" : JSON.stringify(body),
    headers, credentials: "omit", redirect: "error", mode: "same-origin", cache: "no-store"
  });
  if (!response.ok) throw Error();
  return path.startsWith("/download/") ? response : response.json();
}

function action(node, callback) {
  node.addEventListener(node.tagName === "FORM" ? "submit" : "click", async event => {
    event.preventDefault();
    if (busy) return;
    busy = true;
    say("Working…");
    try { await callback(); }
    catch {
      say("Request unconfirmed. Check orders before retrying. Sign in again if needed or ask the operator for help.");
    } finally { busy = false; }
  });
}

function choose() {
  selection = null;
  el("review").hidden = true;
  const item = offers[el("offer").value];
  el("description").textContent = item.scope + " One ." + item.ext + " file.";
  el("choice").hidden = !item.field;
  el("choice").querySelector("span").textContent = "Sample " + item.field;
  el("option").replaceChildren(...item.options.map(([label], i) => new Option(label, i)));
}
for (const [key, item] of Object.entries(offers))
  el("offer").add(new Option(item.title + " · " + money(item), key));
choose();
el("offer").onchange = choose;
el("option").onchange = () => { selection = null; el("review").hidden = true; };

action(el("selectOffer"), () => {
  const key = el("offer").value;
  const item = offers[key];
  const [label, fields] = item.options[el("option").value] || ["", null];
  selection = {key, fields, requestKey: crypto.randomUUID().replaceAll('-', '')};
  el("summary").textContent = [item.title, label, "." + item.ext, money(item)].filter(Boolean).join(" · ");
  el("review").hidden = false;
  el("confirm").focus();
  say("Check the sample and price. No charge.");
});
action(el("confirm"), async () => {
  const {key, fields, requestKey} = selection;
  const item = offers[key];
  const row = await api("/orders", fields, {"X-Kind": item.kind, "X-Offer": key, "Idempotency-Key": requestKey});
  choose();
  if (row.amount !== item.amount || row.currency !== item.currency || row.offer_id !== key) throw Error();
  await refresh();
});

function button(parent, label, callback) {
  const node = document.createElement("button");
  node.textContent = label;
  parent.append(node);
  action(node, callback);
}
function orderCard(row) {
  const card = document.createElement("article");
  card.className = "card";
  const heading = document.createElement("h3");
  const item = offers[row.offer_id];
  heading.textContent = [item?.title || row.offer_id, money(row), row.status, row.id].join(" · ");
  card.append(heading);
  if (row.status === "pending" && item && row.currency === item.currency && row.amount === item.amount) {
    if (localFixture) {
      button(card, "Rehearse checkout", async () => {
        const result = await api("/checkout", {id: row.id, email: "fixture@example.invalid"});
        if (!/^https:\/\/checkout\.paystack\.com\/[a-zA-Z0-9_-]+$/.test(result.url)) throw Error();
        say("Local checkout initialized. Await independent verification.");
      });
    } else card.append("Provider checkout disabled. Ask the test operator for reconciliation.");
  }
  if (row.status === "ready") {
    const grant = document.createElement("input");
    grant.type = "password";
    grant.autocomplete = "off";
    grant.setAttribute("aria-label", "Single-use grant for " + row.id);
    card.append(grant);
    button(card, "Download once", async () => {
      const token = grant.value;
      grant.value = "";
      if (!token) throw Error();
      const response = await api("/download/" + row.id, undefined, {"X-Grant": token});
      const filename = response.headers.get("Content-Disposition")?.match(/autoforge\.(fods|fodt|pdf|xlsx|docx|zip)"/);
      const bytes = await response.arrayBuffer();
      const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
      const hex = Array.from(hash, n => n.toString(16).padStart(2, "0")).join("");
      if (!filename || hex !== response.headers.get("X-Artifact-SHA256")) throw Error();
      const link = document.createElement("a");
      link.download = "autoforge." + filename[1];
      link.href = URL.createObjectURL(new Blob([bytes]));
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
      await refresh();
    });
  }
  const topic = document.createElement("select");
  topic.setAttribute("aria-label", "Support topic for " + row.id);
  for (const value of topics) topic.add(new Option(value));
  card.append(topic);
  button(card, "Request support", async () => {
    const result = await api("/support", {id: row.id, topic: topic.value});
    say("Operator review requested. Reference " + result.ticket);
    card.lastElementChild.disabled = true;
    el("message").scrollIntoView();
  });
  return card;
}
async function refresh() {
  const rows = await api("/my-orders");
  el("orders").replaceChildren(...rows.map(orderCard));
  say(rows.length ? "Orders refreshed." : "No orders yet.");
}
action(el("refresh"), refresh);
action(el("login"), async () => {
  const data = Object.fromEntries(new FormData(el("login")));
  el("login").reset();
  session = (await api("/login", data)).session;
  expiry = setTimeout(() => {
    clearDesk();
    say("Session ended. Sign in again to check your orders.");
  }, 890000);
  el("login").hidden = true;
  el("desk").hidden = false;
  await refresh();
});
function clearDesk() {
  clearTimeout(expiry);
  session = "";
  el("orders").replaceChildren();
  el("offer").selectedIndex = 0;
  choose();
  el("desk").hidden = true;
  el("login").hidden = false;
  say("");
}
window.addEventListener("pagehide", clearDesk);
action(el("logout"), async () => {
  let confirmed = false;
  try {
    await api("/logout", {});
    confirmed = true;
  } catch {
    // Clear the local view even if the server is unavailable.
  } finally {
    clearDesk();
  }
  say(confirmed ? "Signed out." : "Local session cleared. Server sign-out unconfirmed. Contact the operator.");
});
