// The upload page: send the file, then poll until the thumbnails exist.
const status = document.querySelector('#status');

export async function upload(file) {
  const res = await fetch('/photos', { method: 'POST', body: file, headers: { 'Content-Type': file.type } });
  const { id } = await res.json();
  status.textContent = 'processing…';
  return poll(id);
}

async function poll(id) {
  for (;;) {
    const photo = await (await fetch(`/photos/${id}`)).json();
    if (photo.status === 'ready') { status.textContent = 'ready'; return photo; }
    await new Promise((r) => setTimeout(r, 1000));
  }
}
