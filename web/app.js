// Page de démonstration de l'agent RAG (P4.1, ADR-0049).
// Aucune dépendance : fetch, Web Crypto et le DOM suffisent.
"use strict";

const MAX_CHARS = 500;
const API_PATH = "/api/ask"; // même origine : CloudFront route /api/* vers le BFF, puis l'agent (P8.6c)
const FORGET_PATH = "/api/forget"; // efface la conversation de la session (P8.7)
const SESSION_KEY = "rag-session-id";
// L'assistant de la session (une microVM AgentCore) s'arrête après 300 s sans message (idle_session_timeout_s) :
// la question suivante le redémarre (~10 s). Marge de 30 s pour ne pas annoncer « rapide » à tort.
const WARM_KEY = "rag-session-warm";
const WARM_MS = 270_000;

const form = document.getElementById("ask-form");
const textarea = document.getElementById("question");
const counter = document.getElementById("counter");
const submit = document.getElementById("submit");
const result = document.getElementById("result");
const answerBox = document.getElementById("answer");
const sourcesBlock = document.getElementById("sources-block");
const sourcesList = document.getElementById("sources");
const errorBox = document.getElementById("error");
const newConversation = document.getElementById("new-conversation");
const statusLine = document.getElementById("status");

// CloudFront signe la requête vers la Function URL (OAC) ; pour un POST, il exige l'empreinte SHA-256
// du corps dans l'en-tête x-amz-content-sha256 : c'est le navigateur qui la calcule.
async function sha256Hex(text) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
}

// La réponse vient d'un modèle : elle n'est JAMAIS injectée comme HTML (une injection de prompt pourrait
// y glisser un <script>). On crée des nœuds texte ; seuls **gras**, les paragraphes, les listes « - »,
// les listes numérotées « 1. » et leurs sous-listes « - » indentées sont mis en forme.
function appendInline(parent, text) {
  text.split(/(\*\*[^*]+\*\*)/).forEach((part) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      const strong = document.createElement("strong");
      strong.textContent = part.slice(2, -2);
      parent.append(strong);
    } else if (part) {
      parent.append(document.createTextNode(part));
    }
  });
}

function renderAnswer(container, text) {
  container.replaceChildren();
  let list = null; // liste en cours (ul ou ol) : ses éléments peuvent être séparés par des lignes vides
  let sublist = null; // sous-liste « - » indentée, sous le dernier élément de la liste en cours
  for (const line of text.split("\n")) {
    const numbered = line.match(/^\s*(\d+)[.)]\s+(.*)$/);
    const bullet = line.match(/^(\s*)[-•]\s+(.*)$/);
    if (bullet && bullet[1] && list) {
      sublist ??= list.lastElementChild.appendChild(document.createElement("ul"));
      appendInline(sublist.appendChild(document.createElement("li")), bullet[2]);
    } else if (numbered || bullet) {
      const tag = numbered ? "ol" : "ul";
      if (list?.localName !== tag) {
        list = container.appendChild(document.createElement(tag));
        if (numbered) list.start = Number(numbered[1]); // une liste qui reprend après un paragraphe garde son numéro
      }
      sublist = null;
      appendInline(list.appendChild(document.createElement("li")), numbered ? numbered[2] : bullet[2]);
    } else if (line.trim()) {
      list = sublist = null; // un paragraphe termine la liste
      appendInline(container.appendChild(document.createElement("p")), line);
    }
  }
}

function formatSource(source) {
  const article = /^\d/.test(source.article) ? `article ${source.article}` : source.article;
  const pages = String(source.pages).includes("-") ? `pages ${source.pages}` : `page ${source.pages}`;
  return `${source.texte} — ${article}, alinéas ${source.alineas} (${pages})`;
}

function renderSources(sources) {
  sourcesList.replaceChildren(...sources.map((s) => {
    const li = document.createElement("li");
    li.textContent = formatSource(s);
    return li;
  }));
  sourcesBlock.hidden = sources.length === 0;
}

const ERRORS = {
  403: "Accès refusé. Si vous avez envoyé beaucoup de questions, patientez quelques minutes.",
  429: "Beaucoup de questions en ce moment : réessayez dans une minute.",
  500: "Le service a rencontré une erreur. Réessayez plus tard.",
  503: "Le service est momentanément indisponible. Réessayez plus tard.",
};

// 429 : Lambda a refusé faute d'exécution libre (ReservedFunctionConcurrentInvocationLimitExceeded, constaté) ; la
// fonction n'a PAS tourné, donc réessayer ne pose pas la question deux fois (ni ne la paie deux fois). Le WAF, lui,
// bloque en 403 : ce n'est pas le même cas, et on n'y réessaie pas. Attentes croissantes, puis le message ERRORS[429].
const BUSY_RETRIES_MS = [3_000, 6_000, 10_000];

class BusyError extends Error {}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

// Compte à rebours dans la ligne d'état, puis retour au message précédent.
async function waitBeforeRetry(ms) {
  const previous = statusLine.textContent;
  for (let left = Math.ceil(ms / 1000); left > 0; left--) {
    statusLine.textContent = `Beaucoup de questions en ce moment : nouvel essai dans ${left} s…`;
    await sleep(1000);
  }
  statusLine.textContent = previous;
}

async function askWithRetry(question) {
  for (let attempt = 0; ; attempt++) {
    try {
      return await ask(question);
    } catch (error) {
      if (!(error instanceof BusyError) || attempt >= BUSY_RETRIES_MS.length) {
        throw error;
      }
      await waitBeforeRetry(BUSY_RETRIES_MS[attempt]);
    }
  }
}

function showError(message) {
  errorBox.textContent = message;
  errorBox.hidden = false;
}

// Une conversation = un onglet : l'identifiant vit dans sessionStorage, effacé à la fermeture de l'onglet. Il est
// aléatoire et ne dit rien du visiteur ; l'agent s'en servira pour se souvenir de la conversation (P8.7).
function sessionId() {
  try {
    let id = sessionStorage.getItem(SESSION_KEY);
    if (!id) {
      id = crypto.randomUUID(); // 36 caractères : le Runtime en exige au moins 33
      sessionStorage.setItem(SESSION_KEY, id);
    }
    return id;
  } catch {
    return crypto.randomUUID(); // stockage indisponible (navigation privée stricte) : une session par question
  }
}

// L'assistant de CETTE session a-t-il répondu il y a moins de WARM_MS ? Sinon, il démarre : on prévient le visiteur.
function isWarm() {
  try {
    const warm = JSON.parse(sessionStorage.getItem(WARM_KEY) || "null");
    return warm?.id === sessionId() && Date.now() < warm.until;
  } catch {
    return false;
  }
}

function markWarm() {
  try {
    sessionStorage.setItem(WARM_KEY, JSON.stringify({ id: sessionId(), until: Date.now() + WARM_MS }));
  } catch {
    // stockage indisponible : chaque question est annoncée comme un démarrage, ce qui reste vrai
  }
}

async function ask(question) {
  const body = JSON.stringify({ question });
  const response = await fetch(API_PATH, {
    method: "POST",
    headers: {
      "content-type": "application/json",
      "x-amz-content-sha256": await sha256Hex(body),
      "x-session-id": sessionId(),
    },
    body,
  });
  let payload = {};
  try {
    payload = await response.json();
  } catch {
    // corps non JSON (page d'erreur du WAF ou de CloudFront) : on garde le statut
  }
  if (response.status === 429) {
    throw new BusyError(ERRORS[429]);
  }
  if (!response.ok) {
    // 400 : message explicite de l'API (question vide, trop longue…) ; sinon, message générique
    throw new Error([400, 503].includes(response.status) && payload.error ? payload.error : ERRORS[response.status] || ERRORS[500]);
  }
  return payload;
}

// « Nouvelle conversation » : l'agent efface les échanges de la session, puis la page en commence une autre.
async function forgetConversation() {
  const body = "{}";
  const response = await fetch(FORGET_PATH, {
    method: "POST",
    headers: {
      "content-type": "application/json",
      "x-amz-content-sha256": await sha256Hex(body),
      "x-session-id": sessionId(),
    },
    body,
  });
  if (!response.ok) {
    throw new Error(ERRORS[response.status] || ERRORS[500]);
  }
  try {
    sessionStorage.removeItem(SESSION_KEY); // la prochaine question ouvre une nouvelle session
  } catch {
    // stockage indisponible : chaque question a déjà sa propre session
  }
}

newConversation.addEventListener("click", async () => {
  errorBox.hidden = true;
  newConversation.disabled = true;
  try {
    await forgetConversation();
    result.hidden = true;
    textarea.value = "";
    updateCounter();
    textarea.focus();
  } catch (error) {
    showError(error instanceof TypeError ? "Connexion impossible. Vérifiez votre réseau." : error.message);
  } finally {
    newConversation.disabled = false;
  }
});

function updateCounter() {
  counter.textContent = `${textarea.value.length} / ${MAX_CHARS}`;
}

textarea.addEventListener("input", updateCounter);

document.querySelectorAll(".example").forEach((button) => {
  button.addEventListener("click", () => {
    textarea.value = button.textContent;
    updateCounter();
    form.requestSubmit();
  });
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = textarea.value.trim();
  errorBox.hidden = true;
  if (!question) {
    showError("Écrivez une question.");
    return;
  }
  submit.disabled = true;
  submit.textContent = "Recherche…";
  statusLine.textContent = isWarm()
    ? "Recherche dans la Constitution…"
    : "Démarrage de l'assistant : une dizaine de secondes pour ce premier message…";
  statusLine.hidden = false;
  result.hidden = true;
  try {
    const data = await askWithRetry(question);
    markWarm();
    renderAnswer(answerBox, data.answer);
    renderSources(data.sources || []);
    result.hidden = false;
  } catch (error) {
    showError(error instanceof TypeError ? "Connexion impossible. Vérifiez votre réseau." : error.message);
  } finally {
    statusLine.hidden = true;
    submit.disabled = false;
    submit.textContent = "Demander";
  }
});
