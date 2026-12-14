const controls = {
  city: document.getElementById("filter-city"),
  delivery_zone: document.getElementById("filter-zone"),
  demand_window: document.getElementById("filter-window"),
  cuisine_type: document.getElementById("filter-cuisine"),
  vehicle_type: document.getElementById("filter-vehicle"),
};

function syncZoneOptions() {
  const selectedCity = controls.city.value;
  const currentZone = controls.delivery_zone.value;
  const allZones = selectedCity === "All"
    ? Object.values(window.CITY_ZONES).flat().sort()
    : (window.CITY_ZONES[selectedCity] || []);

  controls.delivery_zone.innerHTML = '<option value="All">All</option>';
  allZones.forEach((z) => {
    controls.delivery_zone.innerHTML += `<option value="${z}">${z}</option>`;
  });
  if (allZones.includes(currentZone)) {
    controls.delivery_zone.value = currentZone;
  }
}

async function loadSlaDashboard() {
  const params = new URLSearchParams();
  for (const [key, el] of Object.entries(controls)) {
    params.set(key, el.value);
  }
  const res = await fetch(`/api/sla?${params.toString()}`);
  const data = await res.json();
  const k = data.kpis;

  document.getElementById("kpi-orders").textContent = Number(k.total_orders).toLocaleString();
  document.getElementById("kpi-fulfill").textContent = `${k.order_fulfillment_rate_pct}%`;
  document.getElementById("kpi-cancel").textContent = `${k.cancellation_rate_pct}%`;
  document.getElementById("kpi-delivery").textContent = `${k.avg_delivery_time_mins}m`;
  document.getElementById("kpi-sla").textContent = `${k.on_time_sla_compliance_pct}%`;
  document.getElementById("kpi-peak").textContent = `${k.peak_hour_demand_share_pct}%`;

  const bWrap = document.getElementById("bottleneck-bars");
  bWrap.innerHTML = "";
  if (!data.bottlenecks.length) {
    bWrap.innerHTML = "<p style='color:#94a3b8'>No orders match selected filters.</p>";
  } else {
    data.bottlenecks.forEach((b) => {
      bWrap.innerHTML += `
        <div class="bar-row">
          <div class="bar-meta">
            <span><strong>${b.bottleneck_stage}</strong> (${b.orders} orders)</span>
            <span>${b.share_pct}%</span>
          </div>
          <div class="bar-track"><div class="bar-fill" style="width:${Math.max(b.share_pct, 2)}%"></div></div>
        </div>`;
    });
  }

  const hWrap = document.getElementById("hourly-bars");
  hWrap.innerHTML = "";
  const maxOrders = Math.max(...data.hourly.map((h) => h.orders), 1);
  data.hourly.forEach((h) => {
    const pct = Math.max(Math.round((h.orders / maxOrders) * 100), 4);
    hWrap.innerHTML += `
      <div class="hour-col" title="Hour ${h.order_hour}:00 — ${h.orders} orders (Avg dispatch ${h.avg_dispatch_mins}m)">
        <div class="hour-bar" style="height:${pct}%"></div>
        <span class="hour-label">${h.order_hour}</span>
      </div>`;
  });

  const zBody = document.getElementById("zone-body");
  zBody.innerHTML = "";
  data.zones.forEach((z) => {
    const cls = z.sla_compliance_pct < 25 ? "pill-low" : "pill-ok";
    zBody.innerHTML += `
      <tr>
        <td>${z.city}</td>
        <td>${z.delivery_zone}</td>
        <td>${z.total_orders}</td>
        <td>${z.fulfillment_rate_pct}%</td>
        <td>${z.avg_prep_mins}m</td>
        <td>${z.avg_dispatch_mins}m</td>
        <td>${z.avg_delivery_mins}m</td>
        <td><span class="${cls}">${z.sla_compliance_pct}%</span></td>
      </tr>`;
  });
}

controls.city.addEventListener("change", () => {
  syncZoneOptions();
  loadSlaDashboard();
});
["delivery_zone", "demand_window", "cuisine_type", "vehicle_type"].forEach((key) => {
  controls[key].addEventListener("change", loadSlaDashboard);
});
document.getElementById("reset-filters").addEventListener("click", () => {
  Object.values(controls).forEach((el) => { el.value = "All"; });
  syncZoneOptions();
  loadSlaDashboard();
});

loadSlaDashboard();
