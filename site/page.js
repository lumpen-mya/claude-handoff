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
  // the star window says which button to press on GitHub; it opens from the star and install buttons, and after the first copy if it has not been shown for installing yet
  const ask = document.getElementById('ask'); let asked = false;
  const open = (install, copied) => {
    asked ||= install;
    document.getElementById('ask-title').textContent = install ? '설치하는 김에 응원도 해 주실래요?' : '별 하나로 응원해 주세요';
    document.getElementById('ask-close').textContent = copied ? '그냥 명령어만 복사할게요' : install ? '그냥 설치할게요' : '닫기';
    ask.showModal();
  };
  for (const a of document.querySelectorAll('[data-cheer]')) a.addEventListener('click', e => {
    if (!ask.showModal || e.metaKey || e.ctrlKey || e.shiftKey) return;
    e.preventDefault(); open(false);
  });
  // the link itself still scrolls to the commands behind the window
  for (const a of document.querySelectorAll('a[href="#install"]')) a.addEventListener('click', () => { if (ask.showModal) open(true); });
  for (const id of ['ask-star', 'ask-close']) document.getElementById(id).addEventListener('click', () => ask.close());
  ask.addEventListener('click', e => { if (e.target === ask) ask.close(); });
  for (const b of document.querySelectorAll('button.copy')) b.addEventListener('click', async () => {
    if (b.dataset.busy) return;
    const was = b.textContent, code = document.querySelector(`code[data-t=${document.querySelector('.tabs input:checked').value}]`);
    const say = text => { b.textContent = text; b.dataset.busy = 1; setTimeout(() => { b.textContent = was; delete b.dataset.busy; }, 2200); };
    b.dataset.busy = 1;
    const ok = await navigator.clipboard.writeText(code.textContent.trim()).then(() => true, () => false);
    if (!ok) getSelection().selectAllChildren(code);
    // the command is copied before the window opens; the button says so once the window is out of the way
    if (ok && !asked && ask.showModal) { ask.addEventListener('close', () => say('복사했어요'), { once: true }); open(true, true); }
    else say(ok ? '복사했어요' : '직접 복사해 주세요');
  });
}
