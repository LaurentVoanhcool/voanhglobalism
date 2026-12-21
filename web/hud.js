const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];

const state = {
  prenom: "",
  prenomSauve: "",
  config: null,
  clesArmees: false,
  mission: null,
  missionLivrable: null,
  manifest: [],
  voixActive: true,
  formatFilm: "portrait",
  sceneIdx: 0,
  enLecture: false,
  minuterie: null,
  fileTTS: [],
  enParole: false,
  analyseTimer: null,
  analyseSequence: 0,
};
const decors = new Map();
let voixH = null;
let voixF = null;

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[char]));
}

function delai(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function frame(id) {
  $$(".frame").forEach((element) => element.classList.toggle("active", element.id === id));
  $("#chargement")?.classList.add("hidden");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function mode(texte) {
  const element = $("#mode span");
  if (element) element.textContent = texte;
}

function log(texte, classe = "") {
  const ligne = document.createElement("div");
  ligne.className = `tick ${classe}`;
  ligne.textContent = texte;
  $("#flux").prepend(ligne);
  while ($("#flux").children.length > 80) $("#flux").lastChild.remove();
}

function chargerVoix() {
  if (!("speechSynthesis" in window)) return;
  const françaises = speechSynthesis.getVoices().filter((voice) => voice.lang.startsWith("fr"));
  const toutes = françaises.length ? françaises : speechSynthesis.getVoices();
  const hommes = toutes.filter((voice) => /paul|thomas|henri|nicolas|daniel|jerome|male|homme/i.test(voice.name));
  const femmes = toutes.filter((voice) => /virginie|amelie|amélie|audrey|julie|marie|celine|céline|female|femme/i.test(voice.name));
  voixH = hommes[0] || toutes[0] || null;
  voixF = femmes[0] || toutes[1] || voixH;
}

if ("speechSynthesis" in window) {
  chargerVoix();
  speechSynthesis.onvoiceschanged = chargerVoix;
}

function parler(texte, voix = "H") {
  if (!state.voixActive || !("speechSynthesis" in window) || !texte || state.enLecture) return;
  state.fileTTS.push({ texte: String(texte).slice(0, 500), voix });
  if (state.fileTTS.length > 4) state.fileTTS = state.fileTTS.slice(-3);
  viderFileTTS();
}

function viderFileTTS() {
  if (state.enParole || !state.fileTTS.length || state.enLecture) return;
  const { texte, voix } = state.fileTTS.shift();
  state.enParole = true;
  const utterance = new SpeechSynthesisUtterance(texte);
  utterance.lang = "fr-FR";
  utterance.rate = 1.04;
  const voice = voix === "F" ? voixF : voixH;
  if (voice) utterance.voice = voice;
  utterance.onend = utterance.onerror = () => {
    state.enParole = false;
    viderFileTTS();
  };
  speechSynthesis.speak(utterance);
}

function arreterParole() {
  state.fileTTS = [];
  state.enParole = false;
  if ("speechSynthesis" in window) speechSynthesis.cancel();
}

function paroleAffichee(voix, texte) {
  $("#parole-texte").textContent = `${voix === "F" ? "IA femme" : "IA homme"} : ${texte}`;
}

function reinitialiserMission() {
  state.mission = null;
  state.missionLivrable = null;
  state.manifest = [];
  state.sceneIdx = 0;
  $("#flux").innerHTML = "";
  $("#plan").innerHTML = "";
  $("#flotte").innerHTML = "";
  $("#livrable").innerHTML = '<p class="muted">L’article apparaîtra ici, entièrement mis en page.</p>';
  $("#charts").innerHTML = "";
  $("#data-note").textContent = "";
  $("#actions-livrable").classList.add("hidden");
  $("#memoire-bloc").classList.add("hidden");
  $("#reecriture").classList.add("hidden");
  $("#export-etat").textContent = "";
  $("#reecriture-consignes").value = "";
  $("#observation").value = "";
  $("#memoire-etat").textContent = "";
  pauseScene();
}

function afficherFlotte(cles) {
  state.clesArmees = Boolean(cles && cles.length);
  $("#flotte").innerHTML = (cles || []).map((cle) => `
    <div class="cle ${cle.quarantaine ? "malade" : ""}">
      <strong>${esc(cle.label)}</strong><br>${esc(cle.rpm_utilise)}/${esc(cle.rpm)} rpm · ${esc(cle.en_vol)} en vol · ${esc(cle.appels)} appels
    </div>`).join("") || '<p class="muted">Aucune clé active.</p>';
  if (state.clesArmees) {
    mode("CLÉS ENREGISTRÉES");
    $("#cles-etat").textContent = `${cles.length} clé(s) Agnes enregistrée(s) sur cette machine.`;
    $("#cles-etat").className = "form-note success";
    $("#armer").textContent = "CONTINUER";
  }
}

function inlineMarkdown(texte) {
  return texte
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
}

function rendreMarkdown(markdown) {
  const lignes = esc(markdown || "").split("\n");
  const html = [];
  let liste = false;
  const fermerListe = () => {
    if (liste) { html.push("</ul>"); liste = false; }
  };
  for (const ligne of lignes) {
    const image = ligne.match(/^!\[([^\]]*)\]\(([^)]+)\)$/);
    if (image && /^(?:\/media\/|https:\/\/)/.test(image[2])) {
      fermerListe();
      html.push(`<img class="illus" src="${image[2]}" alt="${image[1]}" loading="lazy">`);
      continue;
    }
    if (ligne.startsWith("# ")) {
      fermerListe(); html.push(`<h1>${inlineMarkdown(ligne.slice(2))}</h1>`); continue;
    }
    if (ligne.startsWith("## ")) {
      fermerListe(); html.push(`<h2>${inlineMarkdown(ligne.slice(3))}</h2>`); continue;
    }
    if (ligne.startsWith("- ")) {
      if (!liste) { html.push("<ul>"); liste = true; }
      html.push(`<li>${inlineMarkdown(ligne.slice(2))}</li>`);
      continue;
    }
    fermerListe();
    if (ligne.trim()) html.push(`<p>${inlineMarkdown(ligne)}</p>`);
  }
  fermerListe();
  return html.join("");
}

function pousserChart(chart) {
  const bloc = document.createElement("div");
  bloc.className = "chart";
  const titre = document.createElement("h3");
  titre.textContent = chart.titre || "Donnée sourcée";
  const canvas = document.createElement("canvas");
  bloc.append(titre, canvas);
  $("#charts").appendChild(bloc);
  if (window.Chart) {
    new Chart(canvas, {
      type: chart.type === "line" ? "line" : "bar",
      data: { labels: chart.labels || [], datasets: [{
        label: chart.titre || "Valeur", data: chart.data || [],
        borderColor: "#006233", backgroundColor: "rgba(0, 98, 51, .18)", borderWidth: 2,
      }] },
      options: { responsive: true, plugins: { legend: { display: false } },
        scales: { x: { ticks: { color: "#68776e", maxRotation: 45 } }, y: { ticks: { color: "#68776e" }, beginAtZero: true } } },
    });
  }
  const note = document.createElement("p");
  note.textContent = chart.note || "";
  bloc.appendChild(note);
  (chart.sources || []).filter((source) => /^https?:\/\//.test(source)).forEach((source) => {
    const lien = document.createElement("a");
    lien.href = source;
    lien.target = "_blank";
    lien.rel = "noopener";
    lien.textContent = "Source";
    bloc.appendChild(lien);
    bloc.appendChild(document.createTextNode(" · "));
  });
}

function afficherArticle(mission) {
  $("#livrable").innerHTML = rendreMarkdown(mission.article || "");
  $("#charts").innerHTML = "";
  (mission.charts || []).forEach(pousserChart);
  $("#data-note").textContent = mission.data_note || "";
  state.manifest = mission.manifest || [];
  state.missionLivrable = mission.id || state.missionLivrable;
  $("#actions-livrable").classList.remove("hidden");
  $("#memoire-bloc").classList.remove("hidden");
  $("#reecriture").classList.remove("hidden");
  $("#animer").style.display = state.manifest.length ? "block" : "none";
  mode("ARTICLE LIVRÉ");
  $("#mission-status span").textContent = "LIVRÉ";
}

async function rafraichirHistorique() {
  try {
    const response = await fetch("/api/historique");
    const liste = await response.json();
    $("#historique").innerHTML = liste.map((entry) => `
      <div class="histo" data-id="${entry.id}">
        <span class="histo-q" title="${esc(entry.question)}">#${entry.id} — ${esc((entry.titre || entry.question).slice(0, 42))}</span>
        <span class="histo-actions">
          <button data-a="voir" type="button" title="Voir">📖</button>
          <button data-a="relancer" type="button" title="Relancer">↻</button>
          <button data-a="reecrire" type="button" title="Réécrire">♻</button>
          <button data-a="supprimer" type="button" title="Supprimer">🗑</button>
        </span>
      </div>`).join("") || '<p class="muted">Aucune mission archivée.</p>';
  } catch (_) {
    $("#historique").innerHTML = '<p class="muted">Archive indisponible.</p>';
  }
}

$("#historique").addEventListener("click", async (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  const id = Number(button.closest(".histo").dataset.id);
  const action = button.dataset.a;
  if (action === "voir") {
    const mission = await (await fetch(`/api/historique/${id}`)).json();
    if (mission.article) { frame("frame-mission"); afficherArticle(mission); }
    return;
  }
  if (action === "relancer") {
    reinitialiserMission(); frame("frame-mission");
    await fetch(`/api/historique/${id}/relancer`, { method: "POST" });
    return;
  }
  if (action === "reecrire") {
    const consignes = window.prompt("Consignes de réécriture :", "");
    if (consignes?.trim()) reecrire(id, consignes);
    return;
  }
  if (action === "supprimer") {
    await fetch(`/api/historique/${id}`, { method: "DELETE" });
    rafraichirHistorique();
  }
});

// ————— Configuration —————
async function chargerConfig() {
  try {
    const response = await fetch("/api/config");
    state.config = await response.json();
    appliquerConfig(state.config);
    return state.config;
  } catch (_) {
    return null;
  }
}

function appliquerConfig(config) {
  if (!config) return;
  state.prenomSauve = config.prenom || "";
  state.prenom = config.prenom || "";
  
  // Mettre à jour les phrases
  if (config.phrases) {
    if (config.phrases.loading_texte) $("#loading-texte").textContent = config.phrases.loading_texte;
    if (config.phrases.bouton_article) $("#go").textContent = config.phrases.bouton_article;
    if (config.phrases.analyse_titre) $("#analyse-titre").textContent = config.phrases.analyse_titre;
    if (config.phrases.memoire_titre) $("#memoire-summary").textContent = config.phrases.memoire_titre;
  }
  
  // Mettre à jour le brand
  if (config.pays_nom) {
    $("#brand-subtitle").textContent = `votre assistant ${config.pays_adjectif || ""}`;
    const flag = $("#brand-flag");
    if (flag) {
      if (config.pays_cle === "algerie") {
        flag.classList.remove("hidden");
        flag.src = "/assets/drapeau-algerie.svg";
      } else {
        flag.classList.add("hidden");
      }
    }
  }
  
  // Pré-remplir les formulaires
  if ($("#cfg-prenom")) $("#cfg-prenom").value = config.prenom || "";
  if ($("#cfg-pays")) $("#cfg-pays").value = config.pays_cle || "algerie";
  if ($("#cfg-but")) $("#cfg-but").value = config.but_llm || "";
  if ($("#adv-prenom")) $("#adv-prenom").value = config.prenom || "";
  if ($("#adv-pays")) $("#adv-pays").value = config.pays_cle || "algerie";
  if ($("#adv-but")) $("#adv-but").value = config.but_llm || "";
  
  // Afficher le prénom
  $("#prenom-affiche").textContent = state.prenom || "ami";
}

async function validerConfig() {
  const prenom = $("#cfg-prenom").value.trim();
  const pays = $("#cfg-pays").value;
  const but = $("#cfg-but").value.trim();
  if (!prenom) {
    $("#config-etat").textContent = "Écris ton prénom pour continuer.";
    $("#config-etat").className = "form-note error";
    return;
  }
  if (!but) {
    $("#config-etat").textContent = "Décris le but de ton assistant IA.";
    $("#config-etat").className = "form-note error";
    return;
  }
  $("#valider-config").disabled = true;
  try {
    const response = await fetch("/api/config/profil", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prenom, pays_cle: pays, but_llm: but, langue: "fr" }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Configuration refusée");
    state.config = data.config;
    state.prenom = data.config.prenom;
    state.prenomSauve = data.config.prenom;
    appliquerConfig(data.config);
    $("#config-etat").textContent = "Configuration enregistrée !";
    $("#config-etat").className = "form-note success";
    await delai(600);
    frame(state.clesArmees ? "frame-question" : "frame-cles");
  } catch (error) {
    $("#config-etat").textContent = error.message;
    $("#config-etat").className = "form-note error";
  } finally {
    $("#valider-config").disabled = false;
  }
}

async function sauvegarderConfigAvancee() {
  const prenom = $("#adv-prenom").value.trim();
  const pays = $("#adv-pays").value;
  const but = $("#adv-but").value.trim();
  $("#sauvegarder-config").disabled = true;
  try {
    const response = await fetch("/api/config/profil", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prenom, pays_cle: pays, but_llm: but, langue: "fr" }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Configuration refusée");
    state.config = data.config;
    appliquerConfig(data.config);
    $("#adv-config-etat").textContent = "Configuration sauvegardée !";
    $("#adv-config-etat").className = "form-note success";
  } catch (error) {
    $("#adv-config-etat").textContent = error.message;
    $("#adv-config-etat").className = "form-note error";
  } finally {
    $("#sauvegarder-config").disabled = false;
  }
}

// ————— Admin : phrases —————
async function chargerAdmin() {
  try {
    const response = await fetch("/api/admin/config");
    const admin = await response.json();
    rendrePhrases(admin.phrases);
    rendrePrompts(admin.prompts);
  } catch (_) {}
}

function rendrePhrases(phrases) {
  const labels = {
    accueil_titre: "Titre d'accueil",
    accueil_sous_titre: "Sous-titre d'accueil",
    bouton_article: "Bouton 'créer article'",
    bouton_animer: "Bouton 'animer'",
    memoire_titre: "Titre du bloc mémoire",
    question_placeholder: "Placeholder de question",
    analyse_titre: "Titre des suggestions",
    loading_texte: "Texte de chargement",
  };
  $("#phrases-list").innerHTML = Object.entries(phrases).map(([cle, valeur]) => `
    <div style="margin-bottom:12px">
      <label for="phrase-${cle}">${labels[cle] || cle}</label>
      <input id="phrase-${cle}" data-cle="${cle}" type="text" value="${esc(valeur)}" maxlength="200">
    </div>
  `).join("") + `
    <button id="sauvegarder-phrases" class="primary" type="button">SAUVEGARDER LES PHRASES</button>
  `;
  $("#sauvegarder-phrases").addEventListener("click", sauvegarderPhrases);
}

async function sauvegarderPhrases() {
  const inputs = $$("#phrases-list input[data-cle]");
  for (const input of inputs) {
    await fetch("/api/config/phrase", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cle: input.dataset.cle, valeur: input.value }),
    });
  }
  await chargerConfig();
  $("#adv-config-etat").textContent = "Phrases sauvegardées !";
  $("#adv-config-etat").className = "form-note success";
}

// ————— Admin : prompts —————
async function rendrePrompts(prompts) {
  const labels = {
    charte: "Charte éditoriale",
    maitre: "Prompt Maître (plan)",
    expert: "Prompt Expert (section)",
    critique: "Prompt Comité de lecture",
    editeur: "Prompt Éditeur (titre/chapo)",
    reecriture: "Prompt Réécriture",
    analyse_saisie: "Prompt Analyse de saisie",
    emission: "Prompt Émission (13 répliques)",
    donnees: "Prompt Extraction de données",
    classement: "Prompt Classement des articles",
  };
  $("#prompts-list").innerHTML = Object.entries(prompts).map(([cle, valeur]) => `
    <details style="margin-bottom:12px">
      <summary style="cursor:pointer;color:var(--vert);font-weight:700">${labels[cle] || cle}</summary>
      <textarea data-prompt="${cle}" rows="8" style="margin-top:8px;font-family:monospace;font-size:.82rem">${esc(valeur)}</textarea>
    </details>
  `).join("") + `
    <button id="sauvegarder-prompts" class="primary" type="button" style="margin-top:16px">SAUVEGARDER LES PROMPTS</button>
  `;
  $("#sauvegarder-prompts").addEventListener("click", sauvegarderPrompts);
}

async function sauvegarderPrompts() {
  const textareas = $$("#prompts-list textarea[data-prompt]");
  for (const textarea of textareas) {
    await fetch("/api/config/prompt", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cle: textarea.dataset.prompt, valeur: textarea.value }),
    });
  }
  await chargerConfig();
  alert("Prompts sauvegardés !");
}

async function resetConfig() {
  if (!confirm("Réinitialiser toute la configuration ?")) return;
  await fetch("/api/config/reset", { method: "POST" });
  await chargerConfig();
  frame("frame-config");
}

// ————— Clés API —————
async function armer() {
  const texte = $("#cles").value.trim();
  if (!texte && state.clesArmees) { 
    frame(state.config?.config_complete ? "frame-question" : "frame-config"); 
    return; 
  }
  if (!texte) {
    $("#cles-etat").textContent = "Colle au moins une clé commençant par sk-.";
    $("#cles-etat").className = "form-note error";
    return;
  }
  $("#armer").disabled = true;
  try {
    const response = await fetch("/api/cles", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ texte }) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Clés refusées");
    $("#cles").value = "";
    afficherFlotte(data.stats);
    $("#cles-etat").textContent = `${data.cles} clé(s) enregistrée(s) localement.`;
    $("#cles-etat").className = "form-note success";
    await delai(450);
    frame(state.config?.config_complete ? "frame-question" : "frame-config");
  } catch (error) {
    $("#cles-etat").textContent = error.message;
    $("#cles-etat").className = "form-note error";
  } finally {
    $("#armer").disabled = false;
  }
}

// ————— Analyse de saisie : suggestions de prompts —————
function suggestionItem(texte) {
  const item = document.createElement("div");
  item.className = "suggestion-item";
  item.textContent = texte;
  item.addEventListener("click", () => {
    $("#question").value = texte;
    $("#question").dispatchEvent(new Event("input"));
    $("#question").focus();
  });
  $("#analyse").appendChild(item);
}

async function analyserBrouillon() {
  const brouillon = $("#question").value.trim();
  if (brouillon.length < 12 || !state.clesArmees) return;
  const sequence = ++state.analyseSequence;
  $("#analyse").innerHTML = '<p class="muted">L\'IA analyse ton brouillon…</p>';
  try {
    const response = await fetch("/api/brouillon/analyser", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prenom: state.prenom, brouillon }),
    });
    const data = await response.json();
    if (sequence !== state.analyseSequence) return;
    if (!response.ok) throw new Error(data.erreur || "Analyse indisponible");
    $("#analyse").innerHTML = "";
    if (data.suggestions && data.suggestions.length) {
      data.suggestions.forEach((s) => suggestionItem(s));
    } else {
      $("#analyse").innerHTML = '<p class="muted">Continue d\'écrire pour obtenir des suggestions.</p>';
    }
  } catch (error) {
    if (sequence === state.analyseSequence) $("#analyse").innerHTML = `<p class="muted">${esc(error.message)}</p>`;
  }
}

function questionSaisie() {
  $("#compteur-texte").textContent = `${$("#question").value.length} caractère(s)`;
  clearTimeout(state.analyseTimer);
  state.analyseTimer = setTimeout(analyserBrouillon, 1800);
}

// ————— Mission —————
async function lancer() {
  const question = $("#question").value.trim();
  if (!question) return;
  if (!state.clesArmees) { frame("frame-cles"); return; }
  if (!state.config?.config_complete) {
    frame("frame-config");
    return;
  }
  clearTimeout(state.analyseTimer);
  arreterParole();
  reinitialiserMission();
  frame("frame-mission");
  log(`Mission pour ${state.prenom || "ami"} : ${question}`, "sys");
  $("#go").disabled = true;
  try {
    const response = await fetch("/api/mission", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, prenom: state.prenom }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Mission refusée");
    state.mission = data.mission;
    $("#mission-status span").textContent = "EN COURS";
  } catch (error) {
    log(error.message, "err");
    $("#mission-status span").textContent = "ERREUR";
  } finally {
    $("#go").disabled = false;
  }
}

async function reecrire(id, consignes) {
  reinitialiserMission(); frame("frame-mission");
  const response = await fetch(`/api/mission/${id}/reecrire`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ consignes }),
  });
  const data = await response.json();
  if (!response.ok) log(data.erreur || "Réécriture refusée", "err");
}

$("#reecriture-go").addEventListener("click", () => {
  if (state.missionLivrable) reecrire(state.missionLivrable, $("#reecriture-consignes").value);
});

$("#enrichir-memoire").addEventListener("click", async () => {
  const observation = $("#observation").value.trim();
  if (!observation) return;
  const response = await fetch("/api/memoire", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ observation }) });
  const data = await response.json();
  $("#memoire-etat").textContent = response.ok ? `Mémoire enrichie (${data.total} observation(s)).` : data.erreur;
  $("#memoire-etat").className = response.ok ? "form-note success" : "form-note error";
  if (response.ok) $("#observation").value = "";
});

// ————— Lecteur / animation —————
async function decorSvg(scene) {
  const decor = scene.decor || { type: "abstrait", palette: "nuit" };
  const key = `${decor.type}/${decor.palette}`;
  if (!decors.has(key)) decors.set(key, await (await fetch(`/api/decor/${key}`)).text());
  return decors.get(key);
}

function appliquerFormat() {
  $("#stage").classList.toggle("portrait", state.formatFilm === "portrait");
  $("#stage").classList.toggle("paysage", state.formatFilm === "paysage");
  $("#p-portrait").classList.toggle("active", state.formatFilm === "portrait");
  $("#p-paysage").classList.toggle("active", state.formatFilm === "paysage");
  $("#format-portrait").classList.toggle("active", state.formatFilm === "portrait");
  $("#format-paysage").classList.toggle("active", state.formatFilm === "paysage");
}

async function montrerScene(index) {
  if (!state.manifest.length) return;
  state.sceneIdx = Math.max(0, Math.min(state.manifest.length - 1, index));
  const scene = state.manifest[state.sceneIdx];
  const stage = $("#stage");
  stage.classList.add("transition");
  await delai(300);
  $("#scene-decor").innerHTML = await decorSvg(scene);
  const image = $("#scene-img");
  if (scene.image) {
    image.src = scene.image.startsWith("/") ? scene.image : `/media/${scene.image}`;
    image.style.display = "block";
    image.classList.remove("kb-a", "kb-b");
    void image.offsetWidth;
    image.classList.add("kb-a");
  } else image.style.display = "none";
  $("#scene-texte").textContent = `${scene.speaker || "IA"} — ${scene.texte || ""}`;
  $("#p-compteur").textContent = `${state.sceneIdx + 1} / ${state.manifest.length}`;
  $("#player-progression").style.width = `${(100 * state.sceneIdx) / Math.max(1, state.manifest.length - 1)}%`;
  stage.classList.remove("transition");
}

function delaiScene(texte) {
  return Math.max(4000, Math.min(16000, (texte.length / 15) * 1000));
}

function lireScene() {
  if (!state.manifest.length || state.enLecture) return;
  state.enLecture = true;
  $("#p-play").textContent = "⏸";
  arreterParole();
  const scene = state.manifest[state.sceneIdx];
  let avance = false;
  const suivante = () => {
    if (avance || !state.enLecture) return;
    avance = true;
    sceneSuivante();
  };
  if (state.voixActive && "speechSynthesis" in window) {
    const utterance = new SpeechSynthesisUtterance(scene.texte || "");
    utterance.lang = "fr-FR";
    utterance.rate = 1.04;
    const voice = scene.voix === "F" ? voixF : voixH;
    if (voice) utterance.voice = voice;
    utterance.onend = suivante;
    utterance.onerror = suivante;
    speechSynthesis.speak(utterance);
  } else state.minuterie = setTimeout(suivante, delaiScene(scene.texte || ""));
}

async function sceneSuivante() {
  if (!state.enLecture) return;
  if (state.sceneIdx + 1 >= state.manifest.length) { pauseScene(); return; }
  await montrerScene(state.sceneIdx + 1);
  if (state.enLecture) {
    state.enLecture = false;
    lireScene();
  }
}

function pauseScene() {
  state.enLecture = false;
  $("#p-play").textContent = "▶";
  if (state.minuterie) { clearTimeout(state.minuterie); state.minuterie = null; }
  arreterParole();
}

$("#animer").addEventListener("click", async () => {
  if (!state.manifest.length) return;
  $("#player").classList.remove("hidden");
  appliquerFormat();
  arreterParole();
  await montrerScene(0);
  state.enLecture = false;
  lireScene();
});
$("#p-play").addEventListener("click", () => state.enLecture ? pauseScene() : lireScene());
$("#p-suivant").addEventListener("click", async () => { pauseScene(); await montrerScene(state.sceneIdx + 1); });
$("#p-avant").addEventListener("click", async () => { pauseScene(); await montrerScene(state.sceneIdx - 1); });
$("#p-fermer").addEventListener("click", () => { pauseScene(); $("#player").classList.add("hidden"); });
$("#p-portrait").addEventListener("click", async () => { state.formatFilm = "portrait"; appliquerFormat(); await montrerScene(state.sceneIdx); });
$("#p-paysage").addEventListener("click", async () => { state.formatFilm = "paysage"; appliquerFormat(); await montrerScene(state.sceneIdx); });
$("#format-portrait").addEventListener("click", () => { state.formatFilm = "portrait"; appliquerFormat(); });
$("#format-paysage").addEventListener("click", () => { state.formatFilm = "paysage"; appliquerFormat(); });

async function exporterFilm() {
  if (!state.manifest.length || !state.missionLivrable) return;
  const response = await fetch(`/api/mission/${state.missionLivrable}/export`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ format: state.formatFilm }),
  });
  const data = await response.json();
  $("#export-etat").textContent = response.ok ? "Rendu MP4 lancé…" : `Export refusé : ${data.erreur || "erreur"}`;
}
$("#export-mp4").addEventListener("click", exporterFilm);
$("#p-export").addEventListener("click", exporterFilm);

// ————— Connaissances & Médias —————
function cartesStats(cible, stats) {
  const cartes = [
    ["Articles", stats.articles || 0],
    ["Catégories", (stats.categories || []).length],
    ["Flux disponibles", `${stats.medias_disponibles || 0}/${stats.medias_total || 0}`],
  ];
  $(cible).innerHTML = cartes.map(([label, value]) => `<div class="stat-card"><strong>${esc(value)}</strong><span>${esc(label)}</span></div>`).join("");
}

async function rafraichirStats() {
  try {
    const data = await (await fetch("/api/connaissances")).json();
    $("#kb-count").textContent = data.stats?.articles || 0;
    if ($("#frame-connaissances").classList.contains("active")) cartesStats("#kb-stats", data.stats || {});
  } catch (_) {}
}

function urlSure(url) {
  return /^https?:\/\//.test(url || "") ? url : "#";
}

function rendreConnaissances(items) {
  $("#connaissances").innerHTML = items.map((item) => {
    let tags = [];
    try { tags = JSON.parse(item.tags || "[]"); } catch (_) {}
    const categorie = item.categorie || "À classer";
    return `<article class="kb-card">
      <div class="kb-card-top"><span class="category">${esc(categorie)}</span><span class="source-score">${esc(item.score_source || 0)}/100</span></div>
      <h3>${esc(item.titre)}</h3>
      <p class="kb-media">${esc(item.media)} · ${esc(item.pays)}</p>
      <p>${esc((item.texte || "").slice(0, 420))}${(item.texte || "").length > 420 ? "…" : ""}</p>
      <div class="tags">${tags.map((tag) => `<span>${esc(tag)}</span>`).join("")}</div>
      <a href="${esc(urlSure(item.url))}" target="_blank" rel="noopener">Lire la source ↗</a>
    </article>`;
  }).join("") || '<p class="muted empty-state">Aucun article pour le moment. Lance une mission pour alimenter la base.</p>';
}

async function chargerConnaissances() {
  const q = $("#kb-search").value.trim();
  const categorie = $("#kb-category").value;
  const response = await fetch(`/api/connaissances?q=${encodeURIComponent(q)}&categorie=${encodeURIComponent(categorie)}`);
  const data = await response.json();
  const select = $("#kb-category");
  const actuelle = select.value;
  select.innerHTML = '<option value="">Toutes les catégories</option>' + (data.categories || []).map((cat) => `<option value="${esc(cat)}">${esc(cat)}</option>`).join("");
  select.value = actuelle;
  cartesStats("#kb-stats", data.stats || {});
  $("#kb-count").textContent = data.stats?.articles || 0;
  rendreConnaissances(data.items || []);
}

function rendreMedias(items) {
  $("#media-list").innerHTML = items.map((media) => {
    const disponible = media.disponible === 1 ? "ok" : media.disponible === 0 ? "off" : "wait";
    const score = Math.max(0, Math.min(100, Number(media.score) || 0));
    return `<article class="media-card ${disponible}">
      <div class="media-head"><div><h3>${esc(media.nom)}</h3><span>${esc(media.pays)} · ${esc(media.langue)}</span></div><span class="availability ${disponible}">${esc(media.disponible_label)}</span></div>
      <p>${esc(media.description)}</p>
      <div class="score-line"><span>Priorité globale</span><div class="score-track"><i style="width:${score}%"></i></div><strong>${score}</strong></div>
      <div class="media-meta"><span>Fiabilité ${"★".repeat(media.fiabilite || 0)}${"☆".repeat(5 - (media.fiabilite || 0))}</span><span>${media.delai_ms ? `${esc(media.delai_ms)} ms` : "non mesuré"}</span></div>
      <div class="media-links"><a href="${esc(urlSure(media.flux))}" target="_blank" rel="noopener">Flux RSS/Atom ↗</a><a href="${esc(urlSure(media.site))}" target="_blank" rel="noopener">Site ↗</a></div>
      ${media.erreur ? `<p class="media-error">${esc(media.erreur)}</p>` : ""}
    </article>`;
  }).join("");
}

async function chargerMedias() {
  const response = await fetch("/api/medias");
  const data = await response.json();
  cartesStats("#media-stats", data.stats || {});
  rendreMedias(data.medias || []);
  $("#media-list").dataset.moteursSansCle = (data.moteurs_sans_cle || []).join(",");
}

async function testerMedias() {
  const button = $("#tester-medias");
  button.disabled = true;
  button.textContent = "TEST EN COURS…";
  try {
    const response = await fetch("/api/medias/tester", { method: "POST" });
    const data = await response.json();
    cartesStats("#media-stats", data.stats || {});
    rendreMedias(data.medias || []);
  } finally {
    button.disabled = false;
    button.textContent = "TESTER LES FLUX";
  }
}

async function classerConnaissances() {
  const button = $("#kb-classifier");
  button.disabled = true;
  $("#kb-etat").textContent = "L'IA range les articles…";
  try {
    const response = await fetch("/api/connaissances/classer", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Classement refusé");
    $("#kb-etat").textContent = `${data.classes} article(s) classé(s).`;
    await chargerConnaissances();
  } catch (error) {
    $("#kb-etat").textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

// ————— Thème —————
function appliquerTheme(theme) {
  document.documentElement.dataset.theme = theme;
  try { localStorage.setItem("star-theme", theme); } catch (_) {}
  $("#theme").textContent = theme === "nuit" ? "☀️" : "🌙";
}

// ————— Navigation —————
$("#nav-atelier").addEventListener("click", () => frame(state.mission ? "frame-mission" : state.config?.config_complete ? "frame-question" : state.clesArmees ? "frame-config" : "frame-cles"));
$("#nav-config").addEventListener("click", () => frame("frame-config-avancee"));
$("#nav-admin").addEventListener("click", async () => { frame("frame-admin"); await chargerAdmin(); });
$("#nav-connaissances").addEventListener("click", async () => { frame("frame-connaissances"); await chargerConnaissances(); });
$("#nav-medias").addEventListener("click", async () => { frame("frame-medias"); await chargerMedias(); });
$("#kb-actualiser").addEventListener("click", chargerConnaissances);
$("#kb-classifier").addEventListener("click", classerConnaissances);
$("#kb-category").addEventListener("change", chargerConnaissances);
$("#kb-search").addEventListener("keydown", (event) => { if (event.key === "Enter") chargerConnaissances(); });
$("#tester-medias").addEventListener("click", testerMedias);
$("#theme").addEventListener("click", () => appliquerTheme(document.documentElement.dataset.theme === "nuit" ? "lumiere" : "nuit"));

// ————— Événements SSE —————
const sources = new EventSource("/api/events");
sources.onmessage = (event) => {
  const ev = JSON.parse(event.data);
  switch (ev.type) {
    case "systeme":
      log(ev.texte, "sys"); mode("CLÉS ENREGISTRÉES"); break;
    case "alerte":
      log(ev.texte, "err"); mode("CLÉS REQUISES"); break;
    case "config_requise":
      log(ev.texte, "err"); break;
    case "config":
      state.config = ev.config;
      appliquerConfig(ev.config);
      break;
    case "profil":
      state.prenomSauve = ev.prenom || state.prenomSauve;
      if (state.prenom) $("#prenom-affiche").textContent = state.prenom;
      break;
    case "mission":
      state.mission = ev.mission;
      log(`Mission n°${ev.mission} — ${ev.question}`, "sys"); break;
    case "plan":
      $("#plan").innerHTML = (ev.plan.plan || []).map((part) => `<div class="etape"><span class="num">§${part.n}</span> ${esc(part.titre)} <em>— ${esc(part.agent)}</em></div>`).join("");
      break;
    case "recherche": log(`⌕ ${ev.moteur} : ${ev.trouves} résultat(s)`); break;
    case "recherche_finie": log(`⌕ Recherche terminée : ${ev.total} documents · ${ev.medias || 0} via les médias`, "sys"); rafraichirStats(); break;
    case "media_flux": log(`RSS ${ev.media} : ${ev.selection} article(s) sélectionné(s)`); break;
    case "media_erreur": log(`RSS ${ev.media} : ${ev.texte}`, "err"); break;
    case "classification": log(`Base de connaissances : ${ev.total} article(s) classé(s)`, "sys"); rafraichirStats(); break;
    case "agent_debut": log(`${ev.agent} écrit §${ev.section} — ${ev.titre}`); break;
    case "agent_fin": log(`✔ ${ev.agent} — §${ev.section} (${ev.mots} mots)`); break;
    case "note": log(`✎ Relecture §${ev.section} : ${ev.score}/10`); break;
    case "flotte": if (ev.cles) afficherFlotte(ev.cles); break;
    case "image": log(`🖼 ${ev.nom} générée par Agnes`); break;
    case "dialogue": log(`${ev.agent} : ${ev.texte}`); break;
    case "tts": parler(ev.texte, ev.voix || "H"); paroleAffichee(ev.voix, ev.texte); break;
    case "livre":
      log(`★ Article terminé en ${ev.duree} s`, "sys"); afficherArticle(ev); rafraichirHistorique(); break;
    case "memoire": log(`Mémoire enrichie : ${ev.total} observation(s)`, "sys"); break;
    case "export":
      if (ev.statut === "encours") $("#export-etat").textContent = `Rendu MP4 (${ev.format}) : scène ${ev.fait}/${ev.total}…`;
      else if (ev.statut === "pret") $("#export-etat").innerHTML = `✅ Film ${esc(ev.format)} prêt — <a href="${esc(ev.film)}" download>Télécharger</a>`;
      else if (ev.statut === "echec") $("#export-etat").textContent = `Export échoué : ${ev.erreur}`;
      break;
    case "erreur": log(ev.texte, "err"); $("#mission-status span").textContent = "ERREUR"; break;
  }
};

// ————— Événements —————
$("#armer").addEventListener("click", armer);
$("#valider-config").addEventListener("click", validerConfig);
$("#sauvegarder-config").addEventListener("click", sauvegarderConfigAvancee);
$("#reset-config").addEventListener("click", resetConfig);
$("#cfg-prenom").addEventListener("keydown", (event) => { if (event.key === "Enter") validerConfig(); });
$("#go").addEventListener("click", lancer);
$("#question").addEventListener("input", questionSaisie);
$("#analyser-maintenant").addEventListener("click", analyserBrouillon);
$("#voix").addEventListener("click", () => {
  state.voixActive = !state.voixActive;
  $("#voix").textContent = state.voixActive ? "🔊 Voix : ON" : "🔇 Voix : OFF";
  if (!state.voixActive) arreterParole();
});

// ————— Initialisation —————
let themeInitial = "nuit";
try { themeInitial = localStorage.getItem("star-theme") || "nuit"; } catch (_) {}
appliquerTheme(themeInitial);
rafraichirStats();

Promise.all([
  fetch("/api/flotte").then((r) => r.json()),
  fetch("/api/config").then((r) => r.json()),
]).then(([flotte, config]) => {
  state.config = config;
  appliquerConfig(config);
  if (flotte.armee) {
    afficherFlotte(flotte.cles);
    if (config.config_complete) {
      frame("frame-question");
    } else {
      frame("frame-config");
    }
  } else {
    mode("CLÉS REQUISES");
    frame("frame-cles");
  }
  rafraichirHistorique();
}).catch(() => { mode("SERVEUR LOCAL"); frame("frame-cles"); });
