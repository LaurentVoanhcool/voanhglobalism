const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];

const state = {
  prenom: "",
  prenomSauve: "",
  config: null,
  auth: { connecte: false, besoin_compte: true },
  proposition: null,
  typeDemande: "article",
  generationIAEnAttente: false,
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
  $("#code-resultat").classList.add("hidden");
  $("#proposition-card").classList.add("hidden");
  $("#memoire-etat").textContent = "";
  pauseScene();
}

function afficherFlotte(cles) {
  state.clesArmees = Boolean(cles && cles.length);
  $("#flotte").innerHTML = (cles || []).map((cle) => `
    <div class="cle ${cle.quarantaine ? "malade" : ""}">
      <strong>${esc(cle.label)}</strong><br>${esc(cle.rpm_utilise)}/${esc(cle.rpm)} rpm · ${esc(cle.parallel || 2)} parallèle · ${esc(cle.en_vol)} en vol · ${esc(cle.appels)} appels
      ${cle.modeles?.length ? `<br><small>Modèles : ${esc(cle.modeles.slice(0, 3).join(", "))}</small>` : ""}
      <br><small>Image : ${esc(cle.image_modele || "défaut")} · ${esc(cle.image_rpm || 6)} rpm</small>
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
  if (mission.portail) {
    afficherCode({ portail: mission.portail, mission: mission.id });
    return;
  }
  $("#code-resultat").classList.add("hidden");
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

const CHAMPS_QUESTIONNAIRE = {
  prenom: "cfg-prenom", nom_assistant: "cfg-nom-assistant", contexte: "cfg-contexte",
  langue: "cfg-langue", public_cible: "cfg-public", domaine: "cfg-domaine",
  ton: "cfg-ton", format_prefere: "cfg-format", but_llm: "cfg-but",
  valeurs: "cfg-valeurs", contraintes: "cfg-contraintes",
  sources_privilegiees: "cfg-sources", agents_souhaites: "cfg-agents",
  workflows_souhaites: "cfg-workflows",
};

function remplirQuestionnaire(config) {
  Object.entries(CHAMPS_QUESTIONNAIRE).forEach(([cle, id]) => {
    const element = $(`#${id}`);
    if (!element) return;
    const valeur = cle === "valeurs" && Array.isArray(config[cle]) ? config[cle].join(", ") : config[cle];
    element.value = valeur || (cle === "langue" ? "fr" : cle === "nom_assistant" ? "STAR-IA" : "");
  });
}

function reponsesQuestionnaire() {
  const reponses = {};
  Object.entries(CHAMPS_QUESTIONNAIRE).forEach(([cle, id]) => {
    reponses[cle] = $(`#${id}`)?.value.trim() || "";
  });
  return reponses;
}

function afficherResumeConfig(config) {
  const resume = $("#config-resume");
  if (!resume) return;
  const lignes = [
    ["Assistant", config.nom_assistant || "STAR-IA"],
    ["Contexte", config.contexte || "libre"],
    ["Domaine", config.domaine || "tous domaines"],
    ["Public", config.public_cible || "utilisateur"],
    ["But", config.but_llm || "non défini"],
    ["Format", config.format_prefere || "libre"],
    ["Agents", (config.agents || []).map((agent) => agent.nom).join(", ") || "universels"],
    ["Workflows", (config.workflows || []).map((workflow) => workflow.nom).join(", ") || "universels"],
  ];
  resume.innerHTML = lignes.map(([label, valeur]) => `<p><strong>${esc(label)} :</strong> ${esc(valeur)}</p>`).join("");
}

function appliquerConfig(config) {
  if (!config) return;
  state.prenomSauve = config.prenom || "";
  state.prenom = config.prenom || "";
  if (config.phrases) {
    if (config.phrases.loading_texte) $("#loading-texte").textContent = config.phrases.loading_texte;
    if (config.phrases.bouton_article && $("#go-article")) $("#go-article").textContent = config.phrases.bouton_article;
    if (config.phrases.analyse_titre) $("#analyse-titre").textContent = config.phrases.analyse_titre;
    if (config.phrases.memoire_titre) $("#memoire-summary").textContent = config.phrases.memoire_titre;
    if (config.phrases.agents_titre && $("#agents-titre")) $("#agents-titre").textContent = config.phrases.agents_titre;
  }
  $("#brand-subtitle").textContent = config.nom_assistant || "votre assistant configurable";
  const flag = $("#brand-flag");
  if (flag) flag.classList.toggle("hidden", config.pays_cle !== "algerie");
  remplirQuestionnaire(config);
  afficherResumeConfig(config);
  peuplerWorkflows(config.workflows || []);
  $("#prenom-affiche").textContent = state.prenom || "ami";
}

async function validerConfig() {
  const reponses = reponsesQuestionnaire();
  if (!reponses.prenom) {
    $("#config-etat").textContent = "Écris ton prénom pour continuer.";
    $("#config-etat").className = "form-note error";
    return;
  }
  if (!reponses.but_llm) {
    $("#config-etat").textContent = "Décris le but de ton assistant IA.";
    $("#config-etat").className = "form-note error";
    return;
  }
  $("#valider-config").disabled = true;
  try {
    const response = await fetch("/api/config/questionnaire", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reponses, generer: true }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Configuration refusée");
    state.config = data.config;
    appliquerConfig(data.config);
    peuplerWorkflows(data.workflows || data.config.workflows || []);
    const generation = data.generation_ia || {};
    state.generationIAEnAttente = generation.statut === "cles_requises";
    let message = "Questionnaire et agents enregistrés !";
    let classe = "form-note success";
    if (generation.statut === "ok") {
      message = `L'IA a créé ${generation.agents.length} agents et ${generation.workflows.length} workflows dédiés.`;
    } else if (generation.statut === "erreur") {
      message = `Configuration de base enregistrée, génération IA indisponible : ${generation.erreur}`;
      classe = "form-note error";
    } else if (generation.statut === "cles_requises") {
      message = "Configuration enregistrée. Ajoute des clés Agnes pour générer les agents automatiquement.";
    }
    $("#config-etat").textContent = message;
    $("#config-etat").className = classe;
    await delai(600);
    frame(state.clesArmees ? "frame-question" : "frame-cles");
  } catch (error) {
    $("#config-etat").textContent = error.message;
    $("#config-etat").className = "form-note error";
  } finally {
    $("#valider-config").disabled = false;
  }
}

function modifierQuestionnaire() {
  remplirQuestionnaire(state.config || {});
  frame("frame-config");
}

async function decouvrirRssConfig() {
  const button = $("#decouvrir-rss-config");
  button.disabled = true;
  button.textContent = "RECHERCHE OPEN WEB…";
  $("#rss-config-resultat").textContent = "Recherche de sites avec flux RSS/Atom…";
  try {
    const response = await fetch("/api/annuaire/decouvrir", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        sujet: $("#cfg-domaine").value.trim() || $("#cfg-but").value.trim(),
        categorie: $("#cfg-contexte").value.trim(), langue: $("#cfg-langue").value.trim() || "fr",
        limite: 10,
      }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Découverte refusée");
    const entrees = data.entrees || [];
    $("#rss-config-resultat").innerHTML = entrees.length ? `
      <p><strong>${entrees.length} flux valides ajoutés à l'annuaire.</strong></p>
      ${entrees.map((entree) => `<p><a href="${esc(urlSure(entree.flux))}" target="_blank" rel="noopener">${esc(entree.nom)}</a> — ${esc(entree.categorie || entree.sujet)}</p>`).join("")}`
      : "Aucun flux valide trouvé. Élargis le sujet ou réessaie plus tard.";
  } catch (error) {
    $("#rss-config-resultat").textContent = error.message;
  } finally {
    button.disabled = false;
    button.textContent = "DÉCOUVRIR DES SITES RSS POUR MON SUJET";
  }
}

// ————— Admin : phrases —————
async function chargerAdmin() {
  try {
    const response = await fetch("/api/admin/config");
    const admin = await response.json();
    rendrePhrases(admin.phrases);
    rendrePrompts(admin.prompts);
    rendreAgentsAdmin(admin.agents || []);
    rendreWorkflowsAdmin(admin.workflows || []);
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
    agents_titre: "Titre des agents et workflows",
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
    agent: "Prompt générique des agents Agnes",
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

function rendreAgentsAdmin(agents) {
  $("#agents-list").innerHTML = `
    <p class="muted">JSON modifiable : id, nom, role, mission, prompt et actif.</p>
    <textarea id="agents-json" rows="14" style="font-family:monospace;font-size:.78rem">${esc(JSON.stringify(agents, null, 2))}</textarea>
    <button id="sauvegarder-agents" class="primary" type="button">SAUVEGARDER LES AGENTS</button>
    <p id="agents-etat" class="form-note"></p>`;
  $("#sauvegarder-agents").addEventListener("click", async () => {
    try {
      const agents = JSON.parse($("#agents-json").value);
      const response = await fetch("/api/config/agents", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ agents }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.erreur || "Agents refusés");
      $("#agents-etat").textContent = "Agents sauvegardés.";
      $("#agents-etat").className = "form-note success";
      await chargerConfig();
    } catch (error) {
      $("#agents-etat").textContent = error.message;
      $("#agents-etat").className = "form-note error";
    }
  });
}

function rendreWorkflowsAdmin(workflows) {
  $("#workflows-list").innerHTML = `
    <p class="muted">JSON modifiable : etapes = identifiants des agents, mode = sequential ou parallel.</p>
    <textarea id="workflows-json" rows="14" style="font-family:monospace;font-size:.78rem">${esc(JSON.stringify(workflows, null, 2))}</textarea>
    <button id="sauvegarder-workflows" class="primary" type="button">SAUVEGARDER LES WORKFLOWS</button>
    <p id="workflows-etat" class="form-note"></p>`;
  $("#sauvegarder-workflows").addEventListener("click", async () => {
    try {
      const workflows = JSON.parse($("#workflows-json").value);
      const response = await fetch("/api/config/workflows", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ workflows }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.erreur || "Workflows refusés");
      $("#workflows-etat").textContent = "Workflows sauvegardés.";
      $("#workflows-etat").className = "form-note success";
      await chargerConfig();
    } catch (error) {
      $("#workflows-etat").textContent = error.message;
      $("#workflows-etat").className = "form-note error";
    }
  });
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
    if (state.generationIAEnAttente && state.config?.config_complete) {
      state.generationIAEnAttente = false;
      const generationResponse = await fetch("/api/config/questionnaire", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reponses: reponsesQuestionnaire(), generer: true }),
      });
      const generationData = await generationResponse.json();
      if (generationResponse.ok) {
        state.config = generationData.config;
        appliquerConfig(state.config);
        $("#cles-etat").textContent = "Clés enregistrées et presets IA générés pour ton environnement.";
      }
    } else {
      $("#cles-etat").textContent = `${data.cles} clé(s) enregistrée(s) localement.`;
    }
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

let resultatWorkflow = null;

function peuplerWorkflows(workflows) {
  const liste = Array.isArray(workflows) ? workflows : [];
  const options = liste.map((workflow) => `<option value="${esc(workflow.id)}">${esc(workflow.nom)}</option>`).join("");
  ["#workflow-question", "#workflow-reecriture"].forEach((selector) => {
    const select = $(selector);
    if (!select) return;
    const valeur = select.value;
    select.innerHTML = options || '<option value="">Aucun workflow</option>';
    if (valeur && liste.some((workflow) => workflow.id === valeur)) select.value = valeur;
  });
  const agents = state.config?.agents || [];
  const agentSelect = $("#agent-question");
  if (agentSelect) {
    const valeur = agentSelect.value;
    agentSelect.innerHTML = agents.map((agent) => `<option value="${esc(agent.id)}">${esc(agent.nom)}</option>`).join("") || '<option value="">Aucun agent</option>';
    if (valeur && agents.some((agent) => agent.id === valeur)) agentSelect.value = valeur;
  }
  if ($("#agents-disponibles")) {
    $("#agents-disponibles").textContent = agents.length ? `Agents actifs : ${agents.map((agent) => agent.nom).join(", ")}` : "Agents universels disponibles.";
  }
}

async function chargerWorkflows() {
  try {
    const response = await fetch("/api/workflows");
    const data = await response.json();
    peuplerWorkflows(data.workflows || []);
  } catch (_) {}
}

function afficherResultatWorkflow(data) {
  resultatWorkflow = data;
  const etapes = (data.steps || []).map((step) => `
    <div class="workflow-step">
      <strong>${esc(step.agent)}</strong>
      <p>${esc(step.resultat || step.erreur || "")}</p>
    </div>`).join("");
  $("#workflow-resultat").innerHTML = `
    <h4>${esc(data.nom || "Workflow")}</h4>
    <div>${etapes}</div>
    <p class="workflow-final"><strong>Résultat final :</strong> ${esc(data.resultat || "")}</p>`;
  $("#utiliser-workflow").classList.toggle("hidden", !data.resultat);
}

async function testerWorkflow() {
  const texte = $("#question").value.trim();
  const workflowId = $("#workflow-question").value;
  if (!texte || !workflowId) {
    $("#workflow-resultat").textContent = "Écris une question et choisis un workflow.";
    return;
  }
  const button = $("#tester-workflow");
  button.disabled = true;
  button.textContent = "EXÉCUTION…";
  $("#workflow-resultat").textContent = "Les agents Agnes travaillent…";
  try {
    const response = await fetch("/api/workflows/executer", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ workflow_id: workflowId, texte, mode: "question" }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Workflow refusé");
    afficherResultatWorkflow(data);
  } catch (error) {
    $("#workflow-resultat").textContent = error.message;
    $("#utiliser-workflow").classList.add("hidden");
  } finally {
    button.disabled = false;
    button.textContent = "TESTER SUR MA QUESTION";
  }
}

async function testerAgent() {
  const texte = $("#question").value.trim();
  const agentId = $("#agent-question").value;
  if (!texte || !agentId) {
    $("#workflow-resultat").textContent = "Écris une question et choisis un agent.";
    return;
  }
  const button = $("#tester-agent");
  button.disabled = true;
  button.textContent = "EXÉCUTION…";
  $("#workflow-resultat").textContent = "L'agent Agnes travaille…";
  try {
    const response = await fetch("/api/agents/executer", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ agent_id: agentId, texte, mode: "question" }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Agent refusé");
    afficherResultatWorkflow({
      nom: data.nom, resultat: data.resultat,
      steps: [{ agent: data.nom, resultat: data.resultat }],
    });
  } catch (error) {
    $("#workflow-resultat").textContent = error.message;
    $("#utiliser-workflow").classList.add("hidden");
  } finally {
    button.disabled = false;
    button.textContent = "TESTER CET AGENT";
  }
}

function utiliserResultatWorkflow() {
  if (!resultatWorkflow?.resultat) return;
  $("#question").value = resultatWorkflow.resultat;
  $("#question").dispatchEvent(new Event("input"));
  $("#question").focus();
}

// ————— Authentification locale —————
function adapterAuth(etat) {
  state.auth = etat || { connecte: false, besoin_compte: true };
  $(".nav-options").classList.add("hidden");
  const premier = Boolean(etat?.besoin_compte);
  $("#auth-inscrire").classList.remove("hidden");
  $("#auth-connexion").classList.toggle("hidden", premier);
  $("#auth-titre").innerHTML = premier ? "Crée ton espace<br><em>local</em>" : "Bon retour<br><em>parmi nous</em>";
  $("#auth-etat").textContent = premier ? "Choisis un pseudo et un PIN de 4 chiffres pour commencer." : "Connecte-toi avec ton pseudo et ton PIN.";
}

async function chargerApresConnexion() {
  const [flotte, configuration] = await Promise.all([
    fetch("/api/flotte").then((r) => r.json()),
    fetch("/api/config").then((r) => r.json()),
  ]);
  state.config = configuration;
  state.auth.connecte = true;
  connecterEvenements();
  $(".nav-options").classList.remove("hidden");
  $("#nav-deconnexion").classList.remove("hidden");
  appliquerConfig(configuration);
  chargerWorkflows();
  if (flotte.armee) afficherFlotte(flotte.cles);
  rafraichirHistorique();
  rafraichirStats();
  if (!configuration.config_complete) frame("frame-config");
  else if (!flotte.armee) { mode("CLÉS REQUISES"); frame("frame-cles"); }
  else frame("frame-question");
}

async function authentifier(inscription) {
  const pseudo = $("#auth-pseudo").value.trim();
  const pin = $("#auth-pin").value.trim();
  if (pseudo.length < 2 || !/^\d{4}$/.test(pin)) {
    $("#auth-etat").textContent = "Entre un pseudo et un PIN contenant exactement 4 chiffres.";
    $("#auth-etat").className = "form-note error";
    return;
  }
  const bouton = inscription ? $("#auth-inscrire") : $("#auth-connexion");
  bouton.disabled = true;
  try {
    const response = await fetch(inscription ? "/api/auth/inscrire" : "/api/auth/connexion", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pseudo, pin }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Authentification refusée");
    $("#auth-pin").value = "";
    await chargerApresConnexion();
  } catch (error) {
    $("#auth-etat").textContent = error.message;
    $("#auth-etat").className = "form-note error";
  } finally {
    bouton.disabled = false;
  }
}

async function deconnecter() {
  await fetch("/api/auth/deconnexion", { method: "POST" });
  window.location.reload();
}

async function initialiserAuth() {
  try {
    const etat = await (await fetch("/api/auth/etat")).json();
    if (!etat.connecte) {
      adapterAuth(etat);
      frame("frame-auth");
      return;
    }
    await chargerApresConnexion();
  } catch (_) {
    mode("SERVEUR LOCAL");
    $(".nav-options").classList.add("hidden");
    frame("frame-auth");
  }
}

// ————— Modèles Agnes —————
async function decouvrirModeles() {
  const bouton = $("#modeles");
  bouton.disabled = true;
  $("#cles-etat").textContent = "Interrogation des modèles Agnes…";
  try {
    const response = await fetch("/api/flotte/modeles", { method: "POST" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Découverte impossible");
    afficherFlotte(data.cles || []);
    $("#cles-etat").textContent = "Modèles et capacités image actualisés.";
  } catch (error) {
    $("#cles-etat").textContent = error.message;
    $("#cles-etat").className = "form-note error";
  } finally {
    bouton.disabled = false;
  }
}

// ————— Proposition et mission —————
function rendreProposition(proposition) {
  state.proposition = proposition;
  $("#proposition-card").classList.remove("hidden");
  $("#proposition-source").textContent = `${proposition.source === "ia" ? "Proposition créée par l'IA" : "Catalogue de ta base locale"} · ${proposition.explication || ""}`;
  $("#proposition-agents").innerHTML = (proposition.agents || []).map((agent, index) => `
    <label class="suggestion-item"><input type="checkbox" data-agent="${index}" ${agent.selectionne ? "checked" : ''}>
    <strong>${esc(agent.nom)}</strong> — ${esc(agent.role || agent.mission || "")}</label>`).join("");
  $("#proposition-workflows").innerHTML = (proposition.workflows || []).map((workflow, index) => `
    <label class="suggestion-item"><input type="checkbox" data-workflow="${index}" ${workflow.selectionne ? "checked" : ''}>
    <strong>${esc(workflow.nom)}</strong> — ${esc(workflow.mode || "sequential")}</label>`).join("");
  $("#proposition-etat").textContent = "Coche les agents et workflows à utiliser, puis lance le travail.";
  $("#proposition-etat").className = "form-note";
}

async function demanderProposition(typeDemande) {
  const question = $("#question").value.trim();
  if (!question) { $("#proposition-etat").textContent = "Écris d'abord ta question."; return; }
  if (!state.clesArmees) { frame("frame-cles"); return; }
  if (!state.config?.config_complete) { frame("frame-config"); return; }
  state.typeDemande = typeDemande;
  state.proposition = null;
  $("#proposition-agents").innerHTML = "";
  $("#proposition-workflows").innerHTML = "";
  const boutons = [$("#go-article"), $("#go-code")];
  boutons.forEach((b) => { b.disabled = true; });
  $("#proposition-card").classList.remove("hidden");
  $("#proposition-etat").textContent = "L'IA analyse ta demande et prépare les agents/workflows…";
  try {
    const response = await fetch("/api/mission/propositions", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, type_demande: typeDemande }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Proposition refusée");
    rendreProposition(data.proposition);
  } catch (error) {
    $("#proposition-etat").textContent = error.message;
    $("#proposition-etat").className = "form-note error";
  } finally {
    boutons.forEach((b) => { b.disabled = false; });
  }
}

async function lancerSelection() {
  if (!state.proposition) return;
  const agents = [...document.querySelectorAll("#proposition-agents input[data-agent]:checked")]
    .map((input) => state.proposition.agents[Number(input.dataset.agent)]).filter(Boolean);
  const workflowsSelectionnes = [...document.querySelectorAll("#proposition-workflows input[data-workflow]:checked")]
    .map((input) => state.proposition.workflows[Number(input.dataset.workflow)]).filter(Boolean);
  if (!agents.length && !workflowsSelectionnes.length) {
    $("#proposition-etat").textContent = "Coche au moins un agent ou un workflow.";
    $("#proposition-etat").className = "form-note error";
    return;
  }
  const question = state.proposition.question || $("#question").value.trim();
  clearTimeout(state.analyseTimer);
  arreterParole();
  reinitialiserMission();
  frame("frame-mission");
  log(`Mission ${state.typeDemande} pour ${state.prenom || "ami"} : ${question}`, "sys");
  $("#lancer-selection").disabled = true;
  try {
    const response = await fetch("/api/mission", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question, prenom: state.prenom, type_demande: state.typeDemande,
        agents_selectionnees: agents, workflows_selectionnes: workflowsSelectionnes,
      }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Mission refusée");
    state.mission = data.mission;
    state.typeDemande = data.type_demande || state.typeDemande;
    $("#mission-status span").textContent = "EN COURS";
  } catch (error) {
    log(error.message, "err");
    $("#mission-status span").textContent = "ERREUR";
  } finally {
    $("#lancer-selection").disabled = false;
  }
}

function afficherCode(resultat) {
  const portail = resultat.portail || {};
  const erreurs = (portail.checks || []).filter((c) => !c.ok);
  state.missionLivrable = resultat.mission || state.missionLivrable;
  $("#code-resultat").innerHTML = `
    <h2>Ton code source est prêt</h2>
    <p>${esc(portail.avertissement || "Les fichiers ont été validés localement.")}</p>
    <p><a class="primary" href="${esc(portail.preview || '#')}" target="_blank" rel="noopener">Ouvrir l'aperçu local</a></p>
    <p><strong>${(portail.files || []).length} fichier(s)</strong> : ${esc((portail.files || []).join(", "))}</p>
    ${erreurs.length ? `<p class="form-note error">${erreurs.length} contrôle(s) à revoir.</p>` : ""}`;
  $("#code-resultat").classList.remove("hidden");
  $("#actions-livrable").classList.add("hidden");
  $("#mission-status span").textContent = "CODE LIVRÉ";
  mode("CODE LIVRÉ");
}

async function reecrire(id, consignes, workflowId = "") {
  reinitialiserMission(); frame("frame-mission");
  const response = await fetch(`/api/mission/${id}/reecrire`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ consignes, workflow_id: workflowId }),
  });
  const data = await response.json();
  if (!response.ok) log(data.erreur || "Réécriture refusée", "err");
}

$("#reecriture-go").addEventListener("click", () => {
  if (state.missionLivrable) reecrire(state.missionLivrable, $("#reecriture-consignes").value);
});

$("#workflow-reecriture-go").addEventListener("click", () => {
  const workflowId = $("#workflow-reecriture").value;
  if (state.missionLivrable && workflowId) {
    $("#workflow-reecriture-etat").textContent = "Workflow de réécriture en cours…";
    reecrire(state.missionLivrable, $("#reecriture-consignes").value, workflowId);
  }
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
  if (state.missionLivrable && scene.titre) {
    const key = `scene/${state.missionLivrable}/${state.sceneIdx}`;
    if (!decors.has(key)) {
      const response = await fetch(`/api/mission/${state.missionLivrable}/scene/${state.sceneIdx}.svg`);
      decors.set(key, response.ok ? await response.text() : "");
    }
    if (decors.get(key)) return decors.get(key);
  }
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

function rendreAnnuaire(entrees) {
  $("#annuaire-list").innerHTML = (entrees || []).map((entree) => `
    <article class="media-card ${entree.disponible === 1 ? "ok" : entree.disponible === 0 ? "off" : "wait"}">
      <div class="media-head"><div><h3>${esc(entree.nom)}</h3><span>${esc(entree.categorie || "Divers")}${entree.sujet ? ` · ${esc(entree.sujet)}` : ""}</span></div><span class="availability ${entree.disponible === 1 ? "ok" : entree.disponible === 0 ? "off" : "wait"}">${entree.disponible === 1 ? "XML valide" : entree.disponible === 0 ? "invalide" : "à tester"}</span></div>
      <p>${esc(entree.description || "Flux RSS/Atom")}</p>
      <div class="media-links"><a href="${esc(urlSure(entree.flux))}" target="_blank" rel="noopener">Flux RSS/Atom ↗</a><a href="${esc(urlSure(entree.site))}" target="_blank" rel="noopener">Site ↗</a><button type="button" data-test-annuaire="${esc(entree.id)}">Tester</button></div>
      ${entree.erreur ? `<p class="media-error">${esc(entree.erreur)}</p>` : ""}
    </article>`).join("") || '<p class="muted empty-state">Aucun site. Lance une découverte ou ajoute un flux manuellement.</p>';
}

async function chargerAnnuaire() {
  const sujet = $("#annuaire-sujet").value.trim();
  const categorie = $("#annuaire-categorie").value.trim();
  const response = await fetch(`/api/annuaire?sujet=${encodeURIComponent(sujet)}&categorie=${encodeURIComponent(categorie)}`);
  const data = await response.json();
  rendreAnnuaire(data.entrees || []);
}

async function decouvrirAnnuaire() {
  const button = $("#annuaire-decouvrir");
  button.disabled = true;
  button.textContent = "RECHERCHE…";
  $("#annuaire-etat").textContent = "Recherche ouverte de flux RSS/Atom…";
  try {
    const response = await fetch("/api/annuaire/decouvrir", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        sujet: $("#annuaire-sujet").value.trim(), categorie: $("#annuaire-categorie").value.trim(),
        langue: state.config?.langue || "fr", limite: 15,
      }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Découverte refusée");
    $("#annuaire-etat").textContent = `${data.total || 0} nouveau(x) flux valide(s) ajouté(s).`;
    await chargerAnnuaire();
  } catch (error) {
    $("#annuaire-etat").textContent = error.message;
  } finally {
    button.disabled = false;
    button.textContent = "DÉCOUVRIR";
  }
}

async function ajouterAnnuaireManuel() {
  const button = $("#annuaire-manual-ajouter");
  button.disabled = true;
  try {
    const response = await fetch("/api/annuaire/ajouter", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        nom: $("#annuaire-manual-nom").value.trim(), site: $("#annuaire-manual-site").value.trim(),
        flux: $("#annuaire-manual-flux").value.trim(), categorie: $("#annuaire-manual-categorie").value.trim(),
        sujet: $("#annuaire-manual-sujet").value.trim(),
      }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Ajout refusé");
    $("#annuaire-etat").textContent = "Site et flux ajoutés à l'annuaire.";
    await chargerAnnuaire();
  } catch (error) {
    $("#annuaire-etat").textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

async function testerAnnuaire(identifiant) {
  const response = await fetch(`/api/annuaire/${encodeURIComponent(identifiant)}/tester`, { method: "POST" });
  const data = await response.json();
  $("#annuaire-etat").textContent = response.ok ? (data.entree.disponible ? "Flux XML valide." : "Flux invalide.") : data.erreur;
  await chargerAnnuaire();
}

async function ajouterConnaissanceManuelle() {
  const button = $("#kb-manual-ajouter");
  button.disabled = true;
  try {
    const response = await fetch("/api/connaissances/ajouter", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url: $("#kb-manual-url").value.trim(), titre: $("#kb-manual-titre").value.trim(),
        media: $("#kb-manual-media").value.trim(), categorie: $("#kb-manual-categorie").value.trim(),
        texte: $("#kb-manual-texte").value.trim(),
      }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Ajout refusé");
    $("#kb-manual-etat").textContent = "Connaissance ajoutée à la base.";
    $("#kb-manual-etat").className = "form-note success";
    $("#kb-manual-url").value = ""; $("#kb-manual-titre").value = ""; $("#kb-manual-texte").value = "";
    await chargerConnaissances();
  } catch (error) {
    $("#kb-manual-etat").textContent = error.message;
    $("#kb-manual-etat").className = "form-note error";
  } finally {
    button.disabled = false;
  }
}

async function importerLegacy() {
  const button = $("#kb-importer-legacy");
  button.disabled = true;
  try {
    const response = await fetch("/api/connaissances/importer-legacy", { method: "POST" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.erreur || "Import refusé");
    $("#kb-manual-etat").textContent = data.importe ? `${data.medias} média(s) et ${data.connaissances} connaissance(s) importé(s).` : "Aucune ancienne base distincte trouvée.";
    await chargerConnaissances();
  } catch (error) {
    $("#kb-manual-etat").textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

// ————— Navigation —————
$("#nav-atelier").addEventListener("click", () => frame(state.mission ? "frame-mission" : state.config?.config_complete ? "frame-question" : state.clesArmees ? "frame-config" : "frame-cles"));
$("#nav-config").addEventListener("click", () => frame("frame-config-avancee"));
$("#nav-admin").addEventListener("click", async () => { frame("frame-admin"); await chargerAdmin(); });
$("#nav-connaissances").addEventListener("click", async () => { frame("frame-connaissances"); await chargerConnaissances(); });
$("#nav-medias").addEventListener("click", async () => { frame("frame-medias"); await chargerMedias(); });
$("#nav-annuaire").addEventListener("click", async () => { frame("frame-annuaire"); await chargerAnnuaire(); });
$("#kb-actualiser").addEventListener("click", chargerConnaissances);
$("#kb-classifier").addEventListener("click", classerConnaissances);
$("#kb-category").addEventListener("change", chargerConnaissances);
$("#kb-search").addEventListener("keydown", (event) => { if (event.key === "Enter") chargerConnaissances(); });
$("#tester-medias").addEventListener("click", testerMedias);
$("#theme").addEventListener("click", () => appliquerTheme(document.documentElement.dataset.theme === "nuit" ? "lumiere" : "nuit"));

// ————— Événements SSE —————
let sources = null;
function connecterEvenements() {
  if (sources) sources.close();
  sources = new EventSource("/api/events");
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
      if (ev.type_demande) state.typeDemande = ev.type_demande;
      log(`Mission n°${ev.mission} — ${ev.question}`, "sys"); break;
    case "code_en_cours": log("Les agents sélectionnés préparent les fichiers du code…", "sys"); break;
    case "code_livre": log(`★ Code terminé en ${ev.duree} s`, "sys"); afficherCode({ ...ev, mission: ev.mission }); rafraichirHistorique(); break;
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
    case "workflow_debut": log(`Workflow ${ev.nom || ev.workflow} démarré`, "sys"); break;
    case "workflow_agent_debut": log(`Agent ${ev.agent || (ev.agents || []).join(", ")} en cours…`); break;
    case "workflow_agent_fin": log(`✔ Agent ${ev.agent} a terminé`); break;
    case "workflow_fin": log(`Workflow ${ev.nom || ev.workflow} terminé`, "sys"); break;
    case "workflow_erreur": log(`Workflow ${ev.agent || ev.workflow} : ${ev.texte}`, "err"); break;
    case "portail_genere": log(`Portail ${ev.id} généré · ${ev.fichiers} fichiers`, "sys"); break;
    case "generation_question":
      log(`Agents créés pour la question : ${(ev.agents || []).join(", ") || "agents universels"} · Workflow : ${ev.workflow || "non généré"}`, "sys");
      if (ev.explication) log(ev.explication);
      if (ev.erreur) log(`Génération dédiée indisponible : ${ev.erreur}`, "err");
      break;
    case "agents_question_resultat": log(`Apport des spécialistes : ${ev.texte}`, "sys"); break;
    case "generation_erreur": log(`Agents de la question : ${ev.texte}`, "err"); break;
    case "connaissance_ajoutee": log(`Connaissance manuelle ajoutée : ${ev.titre}`, "sys"); rafraichirStats(); break;
    case "legacy_importe": log(`Ancienne base : ${ev.medias || 0} média(s), ${ev.connaissances || 0} connaissance(s) importée(s)`, "sys"); rafraichirStats(); break;
    case "erreur": log(ev.texte, "err"); $("#mission-status span").textContent = "ERREUR"; break;
  }
  };
}

// ————— Événements —————
$("#armer").addEventListener("click", armer);
$("#valider-config").addEventListener("click", validerConfig);
$("#decouvrir-rss-config").addEventListener("click", decouvrirRssConfig);
$("#annuaire-decouvrir").addEventListener("click", decouvrirAnnuaire);
$("#annuaire-manual-ajouter").addEventListener("click", ajouterAnnuaireManuel);
$("#annuaire-actualiser").addEventListener("click", chargerAnnuaire);
$("#kb-manual-ajouter").addEventListener("click", ajouterConnaissanceManuelle);
$("#kb-importer-legacy").addEventListener("click", importerLegacy);
$("#annuaire-list").addEventListener("click", (event) => {
  const button = event.target.closest("button[data-test-annuaire]");
  if (button) testerAnnuaire(button.dataset.testAnnuaire);
});
$("#modifier-questionnaire").addEventListener("click", modifierQuestionnaire);
$("#reset-config").addEventListener("click", resetConfig);
$("#cfg-prenom").addEventListener("keydown", (event) => { if (event.key === "Enter") validerConfig(); });
$("#go-article").addEventListener("click", () => demanderProposition("article"));
$("#go-code").addEventListener("click", () => demanderProposition("code"));
$("#lancer-selection").addEventListener("click", lancerSelection);
$("#auth-inscrire").addEventListener("click", () => authentifier(true));
$("#auth-connexion").addEventListener("click", () => authentifier(false));
$("#nav-deconnexion").addEventListener("click", deconnecter);
$("#modeles").addEventListener("click", decouvrirModeles);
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

initialiserAuth();
