// A last-known floor plan is useful offline. A last-known recommendation is not.
(() => {
  const labels = {
    not_configured: '待配置', invalid_unit: '请选单元', unverified: '待核验',
    in_transit: '在途', no_alternative: '无备选', unavailable: '暂无可用',
    busy: '请稍候', offline: '已暂停', full: '暂满',
  };
  const titles = {
    not_configured: '等待物业配置车位', invalid_unit: '请重新选择目的地',
    unverified: '车位状态待核验', in_transit: '已有车辆前往',
    no_alternative: '暂无其他已确认空位', unavailable: '暂无合适车位',
    busy: '请稍后再试', offline: '暂时无法核验车位', full: '监测车位暂满',
  };

  function floorPlanOnly(overview) {
    if (!overview) return null;
    return { site_map: overview.site_map, units: overview.units, zones: [], spot_groups: [],
      demo_mode: overview.demo_mode, total_capacity: overview.total_capacity,
      recommendation: { availability: 'offline', has_recommendation: false } };
  }

  // A successful 304 can renew connection liveness but not the observation deadline.
  // A suspended webview may delay timers, so check again at the point of playback.
  function watch(onSuspend) {
    let deadline = 0;
    let timer;
    let generation = 0;
    function suspend() {
      generation++;
      clearTimeout(timer);
      deadline = 0;
      onSuspend();
    }
    function accept(data) {
      clearTimeout(timer);
      const expiry = Number(data?.valid_until || data?.recommendation?.valid_until) * 1000;
      const needsExpiry = data?.has_recommendation || data?.recommendation?.has_recommendation;
      deadline = Math.min(Date.now() + 30000, expiry || (needsExpiry ? 0 : Infinity));
      if (deadline <= Date.now() || !navigator.onLine) {
        suspend();
        return false;
      }
      timer = setTimeout(suspend, deadline - Date.now());
      return true;
    }
    function current() {
      if (deadline && navigator.onLine && Date.now() < deadline) return true;
      if (deadline) suspend();
      return false;
    }
    window.addEventListener('offline', suspend);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) current(); });
    return { begin: () => ++generation, latest: id => id === generation, accept, current, suspend };
  }
  function renderEmpty(svg, ov) {
    if (!svg || ov.demo_mode || ov.total_capacity || ov.site_map?.source_type !== 'seed') return false;
    svg.setAttribute('viewBox', '0 0 340 240');
    svg.innerHTML = `<g text-anchor="middle" fill="#7994af">
      <rect x="147" y="68" width="46" height="46" rx="13" fill="none" stroke="#7994af" stroke-width="2"/>
      <text x="170" y="100" font-size="26" font-weight="700">P</text>
      <text x="170" y="145" font-size="15" font-weight="600">等待接入停车区</text>
      <text x="170" y="168" font-size="12">物业完成配置后，这里将显示车位分布</text></g>`;
    return true;
  }

  function rerouteButton(btn, code, reset = false) {
    if (!btn) return;
    btn.dataset.groupCode = code || '';
    btn.dataset.reset = reset ? '1' : '';
    btn.hidden = !reset && !code;
    btn.querySelector('span').textContent = reset ? '重新查找' : '换一处';
    btn.title = reset ? '清除已排除的区域，重新查找' : '推荐车位已满 · 换下一处';
    btn.setAttribute('aria-label', btn.title);
  }

  window.ParkingGuidance = { watch, floorPlanOnly, renderEmpty, rerouteButton, labels, titles };
})();
