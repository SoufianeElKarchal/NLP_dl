
const form = document.getElementById("summaryForm");
const sourceText = document.getElementById("sourceText");

const summarizeBtn = document.getElementById("summarizeBtn");
const clearBtn = document.getElementById("clearBtn");
const copyBtn = document.getElementById("copyBtn");

const counter = document.getElementById("counter");

const loader = document.getElementById("loader");
const error = document.getElementById("error");

const result = document.getElementById("result");
const summary = document.getElementById("summary");

const processingTime = document.getElementById("processingTime");
const tokenCount = document.getElementById("tokenCount");

// Éléments de l'historique

const historyList = document.getElementById("historyList");
const historyCount = document.getElementById("historyCount");
const newSummaryBtn = document.getElementById("newSummaryBtn");
const clearHistoryBtn = document.getElementById("clearHistoryBtn");

let history = [];
let selectedId = null;
let busy = false;


// Compter les mots et les caractères

function updateCounter() {

    const text = sourceText.value.trim();

    const words = text
        ? text.split(/\s+/).length
        : 0;

    counter.textContent =
        `${words} mots · ${sourceText.value.length} caractères`;
}

sourceText.addEventListener("input", updateCounter);


// Afficher une erreur

function showError(message) {

    error.textContent = message;
    error.hidden = false;
}


// Bloquer les actions pendant une requête

function setBusy(value) {

    busy = value;

    summarizeBtn.disabled = value;
    clearBtn.disabled = value;
    sourceText.disabled = value;

    newSummaryBtn.disabled = value;

    clearHistoryBtn.disabled =
        value || history.length === 0;

    historyList.querySelectorAll("button")
        .forEach(function (button) {
            button.disabled = value;
        });
}


// Communication avec Spring Boot

async function apiRequest(url, options = {}) {

    const response = await fetch(url, {
        ...options,
        credentials: "same-origin",
        cache: "no-store"
    });

    if (!response.ok) {

        const data = await response.json()
            .catch(() => null);

        throw new Error(
            data?.message ||
            `Erreur du serveur (HTTP ${response.status}).`
        );
    }

    return response;
}


// Vérifier et afficher le résultat

function displayResult(data) {

    if (
        !data ||
        data.status !== "success" ||
        typeof data.summary !== "string" ||
        !Array.isArray(data.generated_tokens) ||
        !data.metadata ||
        typeof data.metadata.processing_time_seconds !== "number"
    ) {
        throw new Error(
            "La réponse du serveur est invalide."
        );
    }

    summary.textContent = data.summary;

    processingTime.textContent =
        data.metadata.processing_time_seconds
            .toFixed(3) + " s";

    tokenCount.textContent =
        data.generated_tokens.length;

    result.hidden = false;
}


// Commencer un nouveau résumé

function resetForm() {

    sourceText.value = "";

    result.hidden = true;
    error.hidden = true;

    summary.textContent = "";
    processingTime.textContent = "-";
    tokenCount.textContent = "-";

    selectedId = null;

    updateCounter();
    displayHistory();

    sourceText.focus();
}

clearBtn.addEventListener("click", resetForm);

newSummaryBtn.addEventListener("click", resetForm);


// Générer le résumé

form.addEventListener("submit", async function (event) {

    event.preventDefault();

    if (busy) {
        return;
    }

    const text = sourceText.value.trim();

    result.hidden = true;
    error.hidden = true;

    if (!text) {

        showError("Veuillez saisir un texte à résumer.");

        return;
    }

    loader.hidden = false;

    setBusy(true);

    selectedId = null;

    displayHistory();

    try {

        // Envoyer le texte au backend

        const response = await apiRequest("/api/summarize", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                text: text
            })

        });

        const data = await response.json();

        // Afficher le résultat

        displayResult(data);

        // Actualiser l'historique

        await loadHistory();

    } catch (exception) {

        showError(exception.message);

    } finally {

        loader.hidden = true;

        setBusy(false);
    }

});


// Charger l'historique depuis Spring Boot

async function loadHistory() {

    const response = await apiRequest("/api/history");

    const data = await response.json();

    if (!Array.isArray(data)) {

        throw new Error("L'historique reçu est invalide.");
    }

    history = data;

    // Vérifier si le résumé sélectionné existe encore

    if (!history.some(item => item.id === selectedId)) {

        selectedId = null;
    }

    displayHistory();
}


// Afficher l'historique dans la barre latérale

function displayHistory() {

    historyList.replaceChildren();

    historyCount.textContent = history.length;

    clearHistoryBtn.disabled =
        busy || history.length === 0;

    // Cas d'un historique vide

    if (history.length === 0) {

        const message = document.createElement("p");

        message.className = "empty-history";

        message.textContent =
            "Aucun résumé enregistré.";

        historyList.appendChild(message);

        return;
    }

    // Parcourir les anciens résumés

    history.forEach(function (item) {

        const card = document.createElement("div");

        card.className = "history-item";

        if (item.id === selectedId) {

            card.classList.add("active");
        }

        // Bouton pour ouvrir un ancien résumé

        const openBtn = document.createElement("button");

        openBtn.type = "button";
        openBtn.className = "history-open";
        openBtn.disabled = busy;

        // Aperçu du texte original

        const title = document.createElement("span");

        title.className = "history-title";

        title.textContent = item.originalText;

        title.title = item.originalText;

        title.dir = "auto";

        // Date et heure

        const date = document.createElement("span");

        date.className = "history-date";

        date.textContent = formatDate(item.createdAt);

        openBtn.appendChild(title);
        openBtn.appendChild(date);

        openBtn.addEventListener("click", function () {

            openHistoryItem(item);
        });

        // Bouton de suppression

        const deleteBtn = document.createElement("button");

        deleteBtn.type = "button";

        deleteBtn.className = "delete-history-btn";

        deleteBtn.textContent = "Supprimer";

        deleteBtn.disabled = busy;

        deleteBtn.addEventListener("click", function () {

            deleteHistoryItem(item.id);
        });

        // Ajouter la carte dans l'historique

        card.appendChild(openBtn);
        card.appendChild(deleteBtn);

        historyList.appendChild(card);

    });
}


// Formater la date et l'heure

function formatDate(value) {

    const date = new Date(value.slice(0, 23));

    return date.toLocaleString("fr-FR", {

        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit"

    });
}


// Ouvrir un ancien résumé

function openHistoryItem(item) {

    if (busy) {
        return;
    }

    error.hidden = true;

    try {

        displayResult(item.response);

        sourceText.value = item.originalText;

        selectedId = item.id;

        updateCounter();

        displayHistory();

        window.scrollTo({
            top: 0,
            behavior: "smooth"
        });

    } catch (exception) {

        showError(exception.message);
    }
}


// Supprimer un résumé de l'historique

async function deleteHistoryItem(id) {

    if (busy) {
        return;
    }

    setBusy(true);

    error.hidden = true;

    try {

        await apiRequest(
            `/api/history/${encodeURIComponent(id)}`,
            {
                method: "DELETE"
            }
        );

        if (selectedId === id) {

            selectedId = null;
        }

        await loadHistory();

    } catch (exception) {

        showError(exception.message);

    } finally {

        setBusy(false);
    }
}


// Vider tout l'historique

clearHistoryBtn.addEventListener("click", async function () {

    if (busy || history.length === 0) {
        return;
    }

    const confirmation = confirm(
        "Voulez-vous vraiment vider tout l'historique ?"
    );

    if (!confirmation) {
        return;
    }

    setBusy(true);

    error.hidden = true;

    try {

        await apiRequest("/api/history", {

            method: "DELETE"

        });

        selectedId = null;

        await loadHistory();

    } catch (exception) {

        showError(exception.message);

    } finally {

        setBusy(false);
    }

});


// Copier le résumé

copyBtn.addEventListener("click", async function () {

    try {

        await navigator.clipboard.writeText(
            summary.textContent
        );

        copyBtn.textContent = "Copié !";

        setTimeout(function () {

            copyBtn.textContent = "Copier";

        }, 1500);

    } catch (exception) {

        showError(
            "Impossible de copier automatiquement le résumé."
        );
    }

});


// Initialisation de l'application

async function initialize() {

    updateCounter();

    setBusy(true);

    try {

        await loadHistory();

    } catch (exception) {

        showError(exception.message);

    } finally {

        setBusy(false);
    }
}

initialize();
