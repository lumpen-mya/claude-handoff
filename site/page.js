// Without this file the page still reads whole: the picker is plain HTML, and the command can be selected by hand.
{
  // the first copy also asks for a star, once per visit; the command is already copied by then
  const ask = document.getElementById('ask'); let asked = false;
  for (const id of ['ask-star', 'ask-close']) document.getElementById(id).addEventListener('click', () => ask.close());
  ask.addEventListener('click', e => { if (e.target === ask) ask.close(); });
  for (const b of document.querySelectorAll('button.copy')) b.addEventListener('click', async () => {
    if (b.dataset.busy) return;
    const was = b.textContent, code = document.querySelector(`code[data-t=${document.querySelector('.tabs input:checked').value}]`); b.dataset.busy = 1;
    const ok = await navigator.clipboard.writeText(code.textContent.trim()).then(() => true, () => false);
    if (!ok) getSelection().selectAllChildren(code);
    b.textContent = ok ? '복사했어요' : '직접 복사해 주세요';
    setTimeout(() => { b.textContent = was; delete b.dataset.busy; }, 2200);
    if (ok && !asked && ask.showModal) { asked = true; ask.showModal(); }
  });
}
