(() => {
  const byId = (id) => document.getElementById('accent-' + id);
  if (!byId('library')) return;
  const language = byId('language'), speaker = byId('speaker'), prompt = byId('prompt');
  const query = byId('query'), random = byId('random'), status = byId('status');
  const guide = byId('guide'), preview = byId('reference'), result = byId('output');
  const record = byId('record'), stop = byId('stop'), file = byId('file'), generate = byId('generate');
  let choices = [], catalog, reference, pending = false, capturing = false, revision = 0;

  function option(value, label) {
    return new Option(label, value);
  }

  function playSource(player, url = '') {
    if (player.src.startsWith('blob:')) URL.revokeObjectURL(player.src);
    if (url) player.src = url;
    else player.removeAttribute('src');
    player.load();
  }

  function buttons() {
    generate.disabled = pending || capturing || !reference || !prompt.value;
    record.disabled = capturing || pending;
    file.disabled = capturing || pending;
  }

  function endpoint(action) {
    return '/api/accent-library/' + encodeURIComponent(speaker.value) + '/' +
      encodeURIComponent(prompt.value) + '/' + action;
  }

  function selectGuide() {
    revision++;
    const text = catalog.prompts[speaker.value]?.[prompt.value];
    byId('example').hidden = !text;
    byId('sentence').textContent = text || '';
    playSource(guide, text ? endpoint('guide') : '');
    playSource(result);
    result.hidden = true;
    status.textContent = pending ? 'Finishing the previous example…' :
      choices.length ? `${choices.length.toLocaleString()} matching sentences` : 'No matching sentences.';
    buttons();
  }

  function showOptions(id) {
    const show = choices.slice(0, 80);
    const selected = choices.find(([key]) => key === id);
    if (selected && !show.includes(selected)) show.unshift(selected);
    prompt.replaceChildren(...show.map(([key, text]) => option(key, text)));
    if (selected) prompt.value = id;
    prompt.disabled = random.disabled = !choices.length;
    selectGuide();
  }

  function filter(id = prompt.value) {
    const terms = query.value.trim().toLowerCase().split(/\s+/);
    choices = Object.entries(catalog.prompts[speaker.value] || {}).filter(([, text]) =>
      terms.every((term) => text.toLowerCase().includes(term)));
    showOptions(id);
  }

  function showSpeakers() {
    speaker.replaceChildren(...catalog.speakers.filter((item) => item.language === language.value)
      .map((item) => option(item.code, `${item.code} · ${item.voice}`)));
    filter();
  }

  function useReference(blob) {
    revision++;
    reference = blob;
    playSource(preview, blob ? URL.createObjectURL(blob) : '');
    playSource(result);
    preview.hidden = !blob;
    result.hidden = true;
    buttons();
  }

  const recorder = new window.AccentMicrophoneRecorder({
    maxSeconds: 12,
    onLevel({seconds}) {
      const label = `Recording… ${Math.floor(seconds)} / 12 seconds`;
      if (status.textContent !== label) status.textContent = label;
    },
    onState(state) {
      capturing = state !== 'idle';
      stop.disabled = !['recording', 'requesting'].includes(state);
      if (state === 'recording') status.textContent = 'Recording…';
      buttons();
    },
    onRecording(blob) {
      useReference(blob);
      file.value = '';
      status.textContent = 'Recording ready. Play it back or generate an example.';
    },
    onError(message) { status.textContent = message; },
  });
  record.onclick = () => recorder.start();
  stop.onclick = () => recorder.stop();
  file.onchange = () => {
    const blob = file.files[0];
    if (blob && blob.size > 10 * 1024 * 1024) {
      file.value = '';
      useReference(null);
      status.textContent = 'Choose an audio file no larger than 10 MB.';
    } else if (blob) {
      useReference(blob);
      status.textContent = 'Voice reference ready.';
    }
  };
  query.oninput = () => filter();
  language.onchange = showSpeakers;
  speaker.onchange = () => filter();
  prompt.onchange = selectGuide;
  random.onclick = () => {
    const others = choices.filter(([id]) => id !== prompt.value);
    if (others.length) showOptions(others[Math.floor(Math.random() * others.length)][0]);
  };
  generate.onclick = async () => {
    pending = true;
    buttons();
    playSource(result);
    result.hidden = true;
    status.textContent = 'Generating an example in your voice…';
    const generation = revision;
    try {
      const response = await fetch(endpoint('convert'), {
        method: 'POST',
        headers: {'Content-Type': reference.type || 'application/octet-stream',
          'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]').content},
        body: reference,
      });
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || 'Could not generate the example.');
      }
      const blob = await response.blob();
      if (generation === revision) {
        playSource(result, URL.createObjectURL(blob));
        result.hidden = false;
        status.textContent = 'Your example is ready.';
      }
    } catch (error) {
      if (generation === revision) status.textContent = error.message;
    } finally {
      pending = false;
      if (generation !== revision) selectGuide();
      buttons();
    }
  };
  window.addEventListener('pagehide', (event) => {
    if (!event.persisted) recorder.dispose();
  });

  fetch('/api/accent-library').then((response) => {
    if (!response.ok) throw new Error('Could not load the accent library. Try signing in again.');
    return response.json();
  }).then((data) => {
    catalog = data;
    if (!data.speakers.length) {
      status.textContent = 'No guides are installed. Set ACCENT_COACH_L2_ARCTIC_DIR to the folder containing the speaker ZIPs and restart Accent Coach.';
      return;
    }
    const allLanguages = new Set(data.speakers.map((item) => item.language));
    language.replaceChildren(...[...allLanguages].map((name) => option(name, name)));
    byId('controls').hidden = false;
    showSpeakers();
  }).catch((error) => { status.textContent = error.message; });
})();
