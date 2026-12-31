// Without this file the page still reads whole: the picture shows the tools already left out, and the command can be selected by hand.
{
  const load = document.querySelector('.load'), sum = load.querySelector('.sum b'), said = load.querySelector('.sum span');
  for (const b of load.querySelectorAll('.pick button')) b.addEventListener('click', () => {
    const all = b.value === 'all'; load.classList.toggle('all', all);
    for (const o of load.querySelectorAll('.pick button')) o.setAttribute('aria-pressed', o === b);
    sum.textContent = all ? '29,400' : '13,200'; said.textContent = all ? '토큰 정도, 도구를 모두 넣었을 때' : '토큰 정도, 안 쓰는 도구를 뺐을 때';
  });
  // open the folded output where the fold is, so the errors kept from the middle are in view
  const pre = document.querySelector('.term pre'); pre.scrollTop = pre.querySelector('.n').offsetTop - pre.offsetTop - 110;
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
