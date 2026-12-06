// 体育日刊 · 交互脚本源码（TypeScript）
// 编译：npm run build  ->  build/app.js（由 render.py 注入模板）

type State = { cat: string; sub: string };

function attr(el: Element, name: string): string {
  return el.getAttribute(name) || '';
}

(function (): void {
  const chips = Array.from(document.querySelectorAll<HTMLElement>('.chip'));
  const subs = Array.from(document.querySelectorAll<HTMLElement>('.sb'));
  const state: State = { cat: 'all', sub: '' };

  function apply(): void {
    const { cat, sub } = state;

    document.querySelectorAll<HTMLElement>('.ev').forEach((el) => {
      const okCat = cat === 'all' || attr(el, 'data-cat') === cat;
      const okSub = !sub || attr(el, 'data-sub') === sub;
      el.classList.toggle('hide', !(okCat && okSub));
    });

    subs.forEach((b) => {
      b.classList.toggle('on', attr(b, 'data-sub') === sub && attr(b, 'data-cat') === cat);
    });
    chips.forEach((c) => c.classList.toggle('on', attr(c, 'data-f') === cat));

    // 隐藏没有可见赛事的二级项目标题与大类色条
    document.querySelectorAll<HTMLElement>('.grid').forEach((grid) => {
      const rows = Array.from(grid.children) as HTMLElement[];
      rows.forEach((row, i) => {
        if (!row.classList.contains('catrow')) return;
        let n = 0;
        for (let j = i + 1; j < rows.length; j++) {
          const r = rows[j];
          if (r.classList.contains('catrow')) break;
          if (r.classList.contains('subrow')) {
            let m = 0;
            for (let k = j + 1; k < rows.length; k++) {
              const q = rows[k];
              if (q.classList.contains('subrow') || q.classList.contains('catrow')) break;
              if (q.classList.contains('ev') && !q.classList.contains('hide')) m++;
            }
            r.classList.toggle('hide', m === 0);
            n += m;
          }
        }
        row.classList.toggle('hide', n === 0);
      });
    });

    document.querySelectorAll<HTMLElement>('.group').forEach((g) => {
      g.classList.toggle('hide', g.querySelectorAll('.ev:not(.hide)').length === 0);
    });
    document.querySelectorAll<HTMLElement>('.day').forEach((d) => {
      const vis = d.querySelectorAll('.ev:not(.hide)').length;
      d.classList.toggle('hide', vis === 0);
      const cnt = d.querySelector<HTMLElement>('.dayhead .cnt');
      if (cnt) cnt.textContent = `${vis} 场`;
    });
  }

  chips.forEach((c) => {
    c.addEventListener('click', () => {
      state.cat = attr(c, 'data-f');
      state.sub = '';
      apply();
    });
  });

  subs.forEach((b) => {
    b.addEventListener('click', () => {
      const s = attr(b, 'data-sub');
      if (state.sub === s && state.cat === attr(b, 'data-cat')) {
        state.sub = '';
      } else {
        state.cat = attr(b, 'data-cat');
        state.sub = s;
      }
      apply();
    });
  });

  // 时间分区：点击滚动定位 + 滚动时高亮当前区
  const zn = Array.from(document.querySelectorAll<HTMLElement>('.zn'));
  const zsecs = Array.from(document.querySelectorAll<HTMLElement>('.day[data-z]'));
  function zoneSync(): void {
    const y = window.scrollY + 130;
    let cur = 0;
    zsecs.forEach((s, i) => { if (s.offsetTop <= y) cur = i; });
    const active = zsecs[cur] ? attr(zsecs[cur], 'data-z') : '';
    zn.forEach((a) => a.classList.toggle('on', attr(a, 'data-z') === active));
  }
  window.addEventListener('scroll', zoneSync, { passive: true });
  zoneSync();

  // 电视直播频道切换
  const tvt = Array.from(document.querySelectorAll<HTMLElement>('.tvt'));
  tvt.forEach((b) => {
    b.addEventListener('click', () => {
      const d = attr(b, 'data-d');
      tvt.forEach((x) => x.classList.toggle('on', x === b));
      document.querySelectorAll<HTMLElement>('.tvday').forEach((p) => {
        p.classList.toggle('hide', attr(p, 'data-d') !== d);
      });
    });
  });

  // 让每个频道自动滚到"正在播"的位置
  document.querySelectorAll<HTMLElement>('.tvlist').forEach((list) => {
    const now = list.querySelector<HTMLElement>('.tvrow.now');
    if (now) list.scrollTop = Math.max(0, now.offsetTop - 90);
  });
})();
