// notebox web client: a search box and a "new note" form.
const results = document.querySelector('#results');

export async function search(q) {
  const res = await fetch(`/api/search?q=${encodeURIComponent(q)}`);
  const notes = await res.json();
  results.innerHTML = notes.map(n => `<li>${n.title}</li>`).join('');
}

export async function saveNote(title, body, tags) {
  const res = await fetch('/api/notes', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title, body, tags }),
  });
  return res.json();
}
