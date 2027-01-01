/*
 * Interface locale de MedAnonymize.
 *
 * Deux modes :
 *   - « Extraction + anonymisation » : le serveur pseudonymise, l'utilisateur corrige ;
 *   - « Extraction seule »           : texte brut, balisage entièrement manuel.
 *
 * Le second existe parce que l'anonymisation automatique peut rater : mieux vaut un
 * repli manuel explicite qu'un résultat incomplet qu'on croit fiable.
 */

const DEFAULT_TAGS = [
  '<NOM>', '<DATE>', '<DATE_NAISSANCE>', '<NIR>', '<IPP>', '<NDA>',
  '<HOPITAL>', '<ADRESSE>', '<VILLE>', '<CODE_POSTAL>', '<TELEPHONE>',
  '<EMAIL>', '<AGE>', '<PROFESSION>', '<ID_ASSURANCE>', '<IBAN>',
];

const state = {
  mode: 'anonymize',
  tags: DEFAULT_TAGS,
  detected: [],
  suspicions: [],
  history: [],
};

const $ = (id) => document.getElementById(id);
const editor = $('editor');

/*
 * Les balises sont du texte littéral (« <NOM> ») et non des éléments : sans
 * surlignage, impossible de repérer d'un coup d'œil ce qui a été masqué dans un
 * compte rendu de plusieurs milliers de caractères.
 *
 * On rend donc le contenu en HTML avec les balises entourées de <mark>, tout en
 * lisant toujours le texte via `textContent` — qui restitue exactement la chaîne
 * d'origine, y compris si l'utilisateur a édité librement.
 */
const TAG_PATTERN = /&lt;(?:[A-Z_]{2,24}|(?:NOM|PRENOM)_[1-9][0-9]*)&gt;/g;

function escapeHtml(text) {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function setEditorText(text) {
  let html = escapeHtml(text).replace(TAG_PATTERN, (tag) => `<mark>${tag}</mark>`);
  // Les passages douteux sont surlignes par leur texte : les offsets serveur ne
  // survivent pas aux corrections manuelles, mais le texte reste reperable.
  const vus = new Set();
  state.suspicions.forEach((s) => {
    if (vus.has(s.texte)) return;
    vus.add(s.texte);
    const echappe = escapeHtml(s.texte).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    html = html.replace(
      new RegExp(`(?<!<[^>]*)${echappe}`, 'g'),
      `<mark class="suspect" title="${escapeHtml(s.raison)}">${escapeHtml(s.texte)}</mark>`
    );
  });
  editor.innerHTML = html;
}

function getEditorText() {
  return editor.textContent;
}

/* ------------------------------------------------------------------ Mode */

document.querySelectorAll('.toggle-btn').forEach((button) => {
  button.addEventListener('click', () => {
    document.querySelectorAll('.toggle-btn').forEach((other) => {
      other.classList.toggle('active', other === button);
      other.setAttribute('aria-checked', String(other === button));
    });
    state.mode = button.dataset.mode;

    $('mode-hint').textContent = state.mode === 'anonymize'
      ? 'Le texte est extrait puis pseudonymisé automatiquement. Vous pourrez corriger le résultat à la main.'
      : "Le texte est extrait tel quel, sans masquage : à vous de poser les balises. Le contenu affiché reste identifiant.";

    document.querySelectorAll('.option-group select, #generalise').forEach((input) => {
      input.disabled = state.mode === 'extract';
    });
  });
});

/* ------------------------------------------------------------------ Envoi */

const dropZone = $('drop-zone');
const fileInput = $('file-input');

dropZone.addEventListener('click', () => fileInput.click());
fileInput.addEventListener('change', () => {
  if (fileInput.files.length) upload(fileInput.files[0]);
});

['dragenter', 'dragover'].forEach((event) => {
  dropZone.addEventListener(event, (e) => {
    e.preventDefault();
    dropZone.classList.add('dragging');
  });
});
['dragleave', 'drop'].forEach((event) => {
  dropZone.addEventListener(event, (e) => {
    e.preventDefault();
    dropZone.classList.remove('dragging');
  });
});
dropZone.addEventListener('drop', (e) => {
  const file = e.dataTransfer.files[0];
  if (file) upload(file);
});

function show(element, visible) {
  element.classList.toggle('hidden', !visible);
}

async function upload(file) {
  if (!file.name.toLowerCase().endsWith('.pdf')) {
    fail('Le fichier doit être un PDF.');
    return;
  }

  show($('error-box'), false);
  show($('warning-box'), false);
  show($('editor-section'), false);
  show($('stats-bar'), false);
  show($('removed-box'), false);
  $('removed-list').textContent = '';
  show($('loader'), true);
  $('loader-text').textContent = state.mode === 'anonymize'
    ? 'Extraction et pseudonymisation en cours…'
    : 'Extraction en cours…';

  const form = new FormData();
  form.append('file', file);
  form.append('show_removed', 'true');
  form.append('anonymize', state.mode === 'anonymize' ? 'true' : 'false');
  form.append('date_mode', $('date-mode').value);
  form.append('age_mode', $('age-mode').value);
  form.append('generalise', $('generalise').checked ? 'true' : 'false');

  try {
    const response = await fetch('/api/anonymize', { method: 'POST', body: form });
    const payload = await response.json();
    if (!response.ok) {
      fail(payload.detail || `Erreur ${response.status}`);
      return;
    }
    render(payload);
  } catch (error) {
    fail(`Impossible de contacter le service local : ${error.message}`);
  } finally {
    show($('loader'), false);
  }
}

function fail(message) {
  const box = $('error-box');
  box.textContent = message;
  show(box, true);
}

/* ----------------------------------------------------------------- Rendu */

function render(payload) {
  state.tags = payload.tags && payload.tags.length ? payload.tags : DEFAULT_TAGS;
  state.detected = payload.detected || [];
  state.suspicions = payload.suspicions || [];
  state.history = [];
  $('undo-btn').disabled = true;

  setEditorText(payload.anonymized_markdown);
  $('pane-title').textContent = payload.anonymized_mode
    ? 'Texte pseudonymisé'
    : 'Texte extrait — non anonymisé';
  editor.classList.toggle('is-raw', !payload.anonymized_mode);

  $('stat-total').textContent = payload.total_phi;
  $('stat-total-label').textContent = payload.anonymized_mode
    ? 'Entités masquées'
    : 'Entités détectées, non masquées';

  const chips = $('stat-chips');
  chips.innerHTML = '';
  Object.entries(payload.stats || {}).forEach(([tag, count]) => {
    const chip = document.createElement('span');
    chip.className = 'chip';
    chip.textContent = `${tag} × ${count}`;
    chips.appendChild(chip);
  });

  const details = [`${payload.pages} page(s)`];
  if (payload.ocr_used) details.push('OCR utilisé — le texte peut comporter des erreurs de lecture');
  if (payload.removed_lines) {
    details.push(`${payload.removed_lines} ligne(s) du PDF non reprise(s) dans ce texte`);
  }
  if (payload.illegible_lines) details.push(`${payload.illegible_lines} passage(s) illisible(s)`);
  if (payload.annotations) details.push(`${payload.annotations} annotation(s) intégrée(s)`);
  $('editor-sub').textContent = details.join(' · ');

  const warnings = [];
  if (!payload.anonymized_mode) {
    warnings.push(
      "Mode extraction seule : le texte affiché contient encore les données identifiantes. "
      + 'Posez les balises avant toute diffusion.'
    );
  }
  // Les identifiants de l'en-tete administratif sont ecartes, pas masques : sans ce
  // message, « 0 entite masquee » s'afficherait sur un document qui en contient.
  if (payload.discarded_phi) {
    warnings.push(
      `${payload.discarded_phi} identifiant(s) se trouvaient dans l'en-tête administratif, `
      + "écarté du corps du compte rendu. Ils ne figurent pas dans le texte de sortie, "
      + "mais ils ne sont pas comptés comme masqués."
    );
  }
  if (state.suspicions.length) {
    const apercu = state.suspicions.slice(0, 6).map((s) => `« ${s.texte} »`).join(', ');
    warnings.push(
      `${state.suspicions.length} passage(s) probablement mal reconnus par l'OCR, `
      + `surlignés dans le texte : ${apercu}. `
      + "Ils ne sont pas corrigés automatiquement — corriger une valeur biologique "
      + "reviendrait à inventer une donnée. Vérifiez-les sur le document d'origine."
    );
  }
  if (payload.metadata_phi && payload.metadata_phi.length) {
    warnings.push(
      `Le PDF d'origine porte des identifiants dans ses métadonnées (${payload.metadata_phi.join(', ')}). `
      + "Le texte exporté est traité, mais le fichier PDF source reste à protéger."
    );
  }
  if (payload.removed_lines || payload.illegible_lines) {
    warnings.push(
      'Une partie du PDF ne figure pas dans ce texte (en-tête, signature, répétition, '
      + "pagination ou passage illisible). Comparez avec le PDF d'origine."
    );
  }
  const removed = payload.removed_text || [];
  // textContent : ces lignes viennent du PDF et peuvent contenir une identité.
  // Elles restent hors de l'éditeur, donc hors de la copie et du téléchargement.
  $('removed-list').textContent = removed.join('\n');
  show($('removed-box'), removed.length > 0);
  if (warnings.length) {
    $('warning-box').innerHTML = warnings.map((w) => `<p>${w}</p>`).join('');
    show($('warning-box'), true);
  }

  renderTagPalette();
  renderEntities();
  show($('stats-bar'), true);
  show($('editor-section'), true);
  $('editor-section').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

/* --------------------------------------------------------- Palette et pose */

function renderTagPalette() {
  const container = $('tag-chips');
  container.innerHTML = '';
  state.tags.forEach((tag) => {
    const chip = document.createElement('button');
    chip.type = 'button';
    chip.className = 'tag-chip';
    chip.textContent = tag;
    chip.draggable = true;
    chip.title = `Remplacer la sélection par ${tag}`;

    chip.addEventListener('click', () => applyTag(tag));
    chip.addEventListener('dragstart', (event) => {
      event.dataTransfer.setData('text/plain', tag);
      event.dataTransfer.effectAllowed = 'copy';
      chip.classList.add('dragging');
    });
    chip.addEventListener('dragend', () => chip.classList.remove('dragging'));

    container.appendChild(chip);
  });
}

editor.addEventListener('dragover', (event) => {
  event.preventDefault();
  event.dataTransfer.dropEffect = 'copy';
  editor.classList.add('drop-target');
});
editor.addEventListener('dragleave', () => editor.classList.remove('drop-target'));

editor.addEventListener('drop', (event) => {
  event.preventDefault();
  editor.classList.remove('drop-target');
  const tag = event.dataTransfer.getData('text/plain');
  if (!tag || !tag.startsWith('<')) return;

  // Une balise lâchée hors d'une sélection remplacerait un texte vide : on retombe
  // sur le mot survolé, ce qui correspond à l'intention dans la quasi-totalité des cas.
  const selection = window.getSelection();
  if (!selection || selection.isCollapsed) {
    selectWordAtPoint(event.clientX, event.clientY);
  }
  applyTag(tag);
});

function selectWordAtPoint(x, y) {
  let range = null;
  if (document.caretRangeFromPoint) {
    range = document.caretRangeFromPoint(x, y);
  } else if (document.caretPositionFromPoint) {
    const position = document.caretPositionFromPoint(x, y);
    if (position) {
      range = document.createRange();
      range.setStart(position.offsetNode, position.offset);
      range.collapse(true);
    }
  }
  if (!range || range.startContainer.nodeType !== Node.TEXT_NODE) return;

  const text = range.startContainer.textContent;
  let start = range.startOffset;
  let end = start;
  while (start > 0 && !/\s/.test(text[start - 1])) start -= 1;
  while (end < text.length && !/\s/.test(text[end])) end += 1;
  if (start === end) return;

  const wordRange = document.createRange();
  wordRange.setStart(range.startContainer, start);
  wordRange.setEnd(range.startContainer, end);
  const selection = window.getSelection();
  selection.removeAllRanges();
  selection.addRange(wordRange);
}

function applyTag(tag) {
  const selection = window.getSelection();
  if (!selection || selection.rangeCount === 0 || selection.isCollapsed) {
    flashHint('Sélectionnez d’abord le texte à remplacer.');
    return;
  }
  const range = selection.getRangeAt(0);
  if (!editor.contains(range.commonAncestorContainer)) {
    flashHint('La sélection doit se trouver dans le texte de sortie.');
    return;
  }

  pushHistory();
  range.deleteContents();
  range.insertNode(document.createTextNode(tag));
  selection.removeAllRanges();
  // Re-rendu pour surligner la balise qui vient d'être posée.
  setEditorText(getEditorText());

  // Le remplacement manuel invalide les offsets serveur : on retire l'entité
  // correspondante de la liste plutôt que d'afficher des positions fausses.
  refreshEntityStatus();
  updateSelectionHint();
}

function pushHistory() {
  state.history.push(getEditorText());
  if (state.history.length > 50) state.history.shift();
  $('undo-btn').disabled = false;
}

$('undo-btn').addEventListener('click', () => {
  const previous = state.history.pop();
  if (previous === undefined) return;
  setEditorText(previous);
  $('undo-btn').disabled = state.history.length === 0;
  refreshEntityStatus();
});

editor.addEventListener('input', refreshEntityStatus);
document.addEventListener('selectionchange', updateSelectionHint);

function updateSelectionHint() {
  const selection = window.getSelection();
  const hint = $('selection-hint');
  if (!hint) return;
  if (!selection || selection.isCollapsed || !editor.contains(selection.anchorNode)) {
    hint.textContent = 'Aucune sélection';
    hint.classList.remove('active');
    return;
  }
  const text = selection.toString();
  hint.textContent = `« ${text.length > 30 ? `${text.slice(0, 30)}…` : text} »`;
  hint.classList.add('active');
}

function flashHint(message) {
  const hint = $('selection-hint');
  hint.textContent = message;
  hint.classList.add('warn');
  setTimeout(() => hint.classList.remove('warn'), 1800);
}

/* -------------------------------------------------------------- Entités */

function renderEntities() {
  const list = $('entity-list');
  list.innerHTML = '';

  if (!state.detected.length) {
    show($('entity-empty'), true);
    return;
  }
  show($('entity-empty'), false);

  state.detected.forEach((entity, index) => {
    const item = document.createElement('li');
    item.className = 'entity-item';
    item.dataset.index = String(index);

    const label = document.createElement('span');
    label.className = 'entity-label';
    label.textContent = entity.label;

    const text = document.createElement('span');
    text.className = 'entity-text';
    text.textContent = entity.text;

    const action = document.createElement('button');
    action.type = 'button';
    action.className = 'entity-action';
    action.textContent = 'Masquer';
    action.addEventListener('click', () => replaceFirst(entity.text, entity.tag));

    item.append(label, text, action);
    list.appendChild(item);
  });
}

function replaceFirst(needle, tag) {
  const current = getEditorText();
  const position = current.indexOf(needle);
  if (position === -1) {
    flashHint('Ce fragment a déjà été modifié.');
    refreshEntityStatus();
    return;
  }
  pushHistory();
  setEditorText(current.slice(0, position) + tag + current.slice(position + needle.length));
  refreshEntityStatus();
}

function refreshEntityStatus() {
  const current = getEditorText();
  document.querySelectorAll('.entity-item').forEach((item) => {
    const entity = state.detected[Number(item.dataset.index)];
    const remaining = entity && current.includes(entity.text);
    item.classList.toggle('is-handled', !remaining);
    const action = item.querySelector('.entity-action');
    if (action) {
      action.disabled = !remaining;
      action.textContent = remaining ? 'Masquer' : 'Traité';
    }
  });
}

/* --------------------------------------------------------------- Export */

$('copy-btn').addEventListener('click', async () => {
  await navigator.clipboard.writeText(getEditorText());
  const button = $('copy-btn');
  button.textContent = 'Copié';
  setTimeout(() => { button.textContent = 'Copier'; }, 1500);
});

$('download-btn').addEventListener('click', () => {
  const blob = new Blob([getEditorText()], { type: 'text/markdown;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = 'compte_rendu_pseudonymise.md';
  link.click();
  URL.revokeObjectURL(url);
});

fetch('/health')
  .then((response) => response.json())
  .then((health) => { $('mode-banner').hidden = health.mode !== 'rules'; })
  .catch(() => {});
