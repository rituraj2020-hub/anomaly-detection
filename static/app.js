/**
 * AnomalyGuard — Client-Side Dashboard Logic
 * Static daily dataset mode: loads all data at once from the server
 */

// ── State ────────────────────────────────────────────────
const state = {
    orders: [],
    anomalies: [],
    stats: { total_orders: 0, total_anomalies: 0, detection_rate: 0, active_customers: 0, category_anomalies: {} },
    timelineData: [],         // hourly aggregated data
    regionStats: {},          // global region -> { orders, anomalies, spend, ... }
    dailyData: [],            // [{date, orders, anomalies, spend, anomaly_rate, has_hidden}]
    dailyAvgSpend: 0,         // 30-day avg normal spend (baseline reference)
    selectedRegion: 'US-East',
    dailyHoverIndex: -1,
    dailyBarRects: [],        // [{x, y, w, h, date, dayData}]
};

// ── Region Color Palette ─────────────────────────────────
const REGION_COLORS = {
    'US-West':       { bar: '#6366f1', glow: 'rgba(99, 102, 241, 0.3)' },
    'US-East':       { bar: '#8b5cf6', glow: 'rgba(139, 92, 246, 0.3)' },
    'EU-West':       { bar: '#06b6d4', glow: 'rgba(6, 182, 212, 0.3)' },
    'India':         { bar: '#f59e0b', glow: 'rgba(245, 158, 11, 0.3)' },
    'Asia-Pacific':  { bar: '#10b981', glow: 'rgba(16, 185, 129, 0.3)' },
    'South America': { bar: '#ec4899', glow: 'rgba(236, 72, 153, 0.3)' },
};

const REGION_ORDER = ['US-West', 'US-East', 'EU-West', 'India', 'Asia-Pacific', 'South America'];

// ── SocketIO Connection ──────────────────────────────────
const socket = io();

socket.on('connect', () => {
    console.log('🔌 Connected to AnomalyGuard server');
});

socket.on('initial_data', (data) => {
    console.log('📦 Loading static dataset...');

    state.stats = data.stats;
    updateKPIs();

    // Load last 50 orders into table
    const ordersToShow = (data.recent_orders || []).slice(-50).reverse();
    ordersToShow.forEach(order => {
        const isAnomaly = data.anomalies.some(a => a.order_id === order.order_id);
        const anomalyData = data.anomalies.find(a => a.order_id === order.order_id);
        addOrderToTable(order, isAnomaly, anomalyData);
    });

    // Load anomaly alert cards
    const anomalies = (data.anomalies || []).slice(-30);
    if (anomalies.length > 0) clearEmptyState();
    anomalies.forEach(anomaly => addAnomalyCard(anomaly, false));
    document.getElementById('anomalyCount').textContent = (data.anomalies || []).length;

    // Store global region stats (used for compensating badge on daily chart)
    if (data.region_stats) {
        state.regionStats = data.region_stats;
    }

    // Load timeline
    if (data.timeline) {
        state.timelineData = data.timeline;
        drawTimelineChart();
    }

    drawCategoryChart();

    // Update ML status
    const mlBadge = document.getElementById('mlStatus');
    mlBadge.classList.add('trained');
    mlBadge.querySelector('span:last-child').textContent = 'Isolation Forest: Active';

    // Load daily chart for default selected region
    loadDailyChart(state.selectedRegion);

    console.log(`✅ Dashboard loaded: ${state.stats.total_orders} orders, ${state.stats.total_anomalies} anomalies`);
});

// ── KPI Updates ──────────────────────────────────────────

function updateKPIs() {
    animateValue('totalOrders', state.stats.total_orders);
    animateValue('totalAnomalies', state.stats.total_anomalies);
    document.getElementById('detectionRate').textContent = state.stats.detection_rate + '%';
    animateValue('activeCustomers', state.stats.active_customers);
}

function animateValue(id, target) {
    const el = document.getElementById(id);
    const current = parseInt(el.textContent) || 0;
    if (current === target) return;

    const diff = target - current;
    const step = Math.ceil(Math.abs(diff) / 20);
    let val = current;

    const timer = setInterval(() => {
        val += diff > 0 ? step : -step;
        if ((diff > 0 && val >= target) || (diff < 0 && val <= target)) {
            val = target;
            clearInterval(timer);
        }
        el.textContent = val.toLocaleString();
    }, 20);
}

// ── Order Table ──────────────────────────────────────────

function addOrderToTable(order, isAnomaly, analysis = null) {
    const tbody = document.getElementById('orderTableBody');

    const row = document.createElement('tr');
    if (isAnomaly) row.classList.add('anomaly-row');

    const riskScore = analysis ? (analysis.risk_score || 0) : 0;

    row.innerHTML = `
        <td>${order.order_id}</td>
        <td>${order.customer_name}</td>
        <td>${order.customer_region}</td>
        <td title="${order.product_name}">${truncate(order.product_name, 22)}</td>
        <td style="${isAnomaly ? 'color: var(--accent-red); font-weight: 700;' : ''}">${order.quantity.toLocaleString()}</td>
        <td>$${order.order_total.toLocaleString(undefined, { minimumFractionDigits: 2 })}</td>
        <td>${isAnomaly
            ? `<span class="status-anomaly">⚠ ALERT ${riskScore}/100</span>`
            : '<span class="status-normal">✓ Normal</span>'
        }</td>
    `;

    tbody.appendChild(row);
}

// ── Anomaly Cards ────────────────────────────────────────

function clearEmptyState() {
    const list = document.getElementById('anomalyList');
    const empty = list.querySelector('.empty-state');
    if (empty) empty.remove();
}

function addAnomalyCard(anomaly, animate = true) {
    state.anomalies.push(anomaly);
    const list = document.getElementById('anomalyList');

    const riskLevel = getRiskLevel(anomaly.risk_score);
    const rules = anomaly.triggered_rules || [];
    const time = new Date(anomaly.timestamp).toLocaleTimeString();

    const card = document.createElement('div');
    card.className = `anomaly-card ${riskLevel}`;
    if (!animate) card.style.animation = 'none';

    card.innerHTML = `
        <div class="anomaly-header">
            <div class="anomaly-risk">
                <span class="risk-label ${riskLevel}">${riskLevel.toUpperCase()}</span>
                <span class="risk-score ${riskLevel}">${anomaly.risk_score}</span>
            </div>
            <span class="anomaly-timestamp">${time}</span>
        </div>

        <div class="anomaly-details">
            <div class="detail-item">
                <span class="detail-label">Customer</span>
                <span class="detail-value">${anomaly.customer_name}</span>
            </div>
            <div class="detail-item">
                <span class="detail-label">Region</span>
                <span class="detail-value">${anomaly.customer_region} · ${anomaly.customer_city}</span>
            </div>
            <div class="detail-item">
                <span class="detail-label">Product</span>
                <span class="detail-value">${anomaly.product_name}</span>
            </div>
            <div class="detail-item">
                <span class="detail-label">Category</span>
                <span class="detail-value">${anomaly.product_category}</span>
            </div>
            <div class="detail-item">
                <span class="detail-label">Quantity</span>
                <span class="detail-value highlight">${anomaly.quantity.toLocaleString()} units</span>
            </div>
            <div class="detail-item">
                <span class="detail-label">Order Total</span>
                <span class="detail-value highlight">$${anomaly.order_total.toLocaleString(undefined, { minimumFractionDigits: 2 })}</span>
            </div>
            <div class="detail-item">
                <span class="detail-label">Account Type</span>
                <span class="detail-value">${anomaly.account_type}</span>
            </div>
            <div class="detail-item">
                <span class="detail-label">Order ID</span>
                <span class="detail-value" style="font-family: 'JetBrains Mono', monospace; font-size: 11px;">${anomaly.order_id}</span>
            </div>
        </div>

        <div class="anomaly-rules">
            ${rules.map(r => `<span class="rule-tag" title="${r.detail}">${r.rule} (${r.severity}x)</span>`).join('')}
        </div>

        <div class="anomaly-explanation">${anomaly.explanation}</div>
    `;

    list.insertBefore(card, list.firstChild);
}

function getRiskLevel(score) {
    if (score >= 70) return 'critical';
    if (score >= 40) return 'high';
    if (score >= 20) return 'medium';
    return 'low';
}

// ═══════════════════════════════════════════════════════════
//  30-DAY DAILY REGION ANALYTICS
// ═══════════════════════════════════════════════════════════

// Region selector change handler
const regionSelector = document.getElementById('regionSelector');
if (regionSelector) {
    regionSelector.addEventListener('change', (e) => {
        state.selectedRegion = e.target.value;
        loadDailyChart(state.selectedRegion);
    });
}

async function loadDailyChart(region) {
    const loading = document.getElementById('dailyChartLoading');
    if (loading) loading.style.display = 'flex';

    try {
        const res = await fetch(`/api/region/${encodeURIComponent(region)}/daily`);
        const data = await res.json();

        state.dailyData = data.days || [];
        state.dailyAvgSpend = data.avg_spend || 0;
        state.dailyHoverIndex = -1;

        updateRegionKPIs(region);
        updateCompensatingBadge(region);
        drawDailyChart();

    } catch (err) {
        console.error('Failed to load daily data:', err);
    } finally {
        if (loading) loading.style.display = 'none';
    }
}

function updateRegionKPIs(region) {
    const days = state.dailyData;
    if (!days || days.length === 0) return;

    const totalOrders = days.reduce((s, d) => s + d.orders, 0);
    const totalSpend = days.reduce((s, d) => s + d.spend, 0);
    const totalAnomalies = days.reduce((s, d) => s + d.anomalies, 0);
    const hiddenDays = days.filter(d => d.has_hidden).length;

    document.getElementById('regionTotalOrders').textContent = totalOrders.toLocaleString();
    document.getElementById('regionTotalSpend').textContent =
        '$' + totalSpend.toLocaleString(undefined, { minimumFractionDigits: 0, maximumFractionDigits: 0 });
    document.getElementById('regionTotalAnomalies').textContent = totalAnomalies.toLocaleString();
    document.getElementById('regionHiddenCount').textContent = hiddenDays;
}

function updateCompensatingBadge(region) {
    const badge = document.getElementById('compensatingBadge');
    const countEl = document.getElementById('compensatingCount');
    if (!badge || !countEl) return;

    const days = state.dailyData;
    const hiddenDays = (days || []).filter(d => d.has_hidden).length;

    if (hiddenDays > 0) {
        countEl.textContent = hiddenDays + ' days';
        badge.style.display = 'inline-flex';
    } else {
        badge.style.display = 'none';
    }
}

function drawDailyChart() {
    const canvas = document.getElementById('dailyChart');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;

    canvas.width = canvas.offsetWidth * dpr;
    canvas.height = 260 * dpr;
    ctx.scale(dpr, dpr);

    const w = canvas.offsetWidth;
    const h = 260;
    const padding = { top: 36, right: 20, bottom: 48, left: 70 };
    const chartW = w - padding.left - padding.right;
    const chartH = h - padding.top - padding.bottom;

    ctx.clearRect(0, 0, w, h);

    const days = state.dailyData;
    if (!days || days.length === 0) {
        ctx.fillStyle = 'rgba(148, 163, 184, 0.4)';
        ctx.font = '13px Inter';
        ctx.textAlign = 'center';
        ctx.fillText('No data for this region', w / 2, h / 2);
        return;
    }

    const spendValues = days.map(d => d.spend);
    const maxSpend = Math.max(...spendValues, 1);
    const anomalyValues = days.map(d => d.anomalies);
    const maxAnomalies = Math.max(...anomalyValues, 1);

    const barGroupW = chartW / days.length;
    const barW = Math.max(Math.min(barGroupW * 0.72, 28), 6);
    const barGap = (barGroupW - barW) / 2;

    state.dailyBarRects = [];

    // Grid lines + Y labels (spend)
    const gridSteps = 4;
    ctx.strokeStyle = 'rgba(255,255,255,0.04)';
    ctx.lineWidth = 1;
    ctx.fillStyle = 'rgba(148, 163, 184, 0.4)';
    ctx.font = '9px "JetBrains Mono"';
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';

    for (let i = 0; i <= gridSteps; i++) {
        const y = padding.top + (chartH / gridSteps) * i;
        ctx.beginPath();
        ctx.moveTo(padding.left, y);
        ctx.lineTo(w - padding.right, y);
        ctx.stroke();
        const val = Math.round(maxSpend - (maxSpend / gridSteps) * i);
        ctx.fillText('$' + (val >= 1000 ? (val / 1000).toFixed(1) + 'k' : val), padding.left - 8, y);
    }

    // Y-axis title
    ctx.save();
    ctx.fillStyle = 'rgba(148, 163, 184, 0.35)';
    ctx.font = '9px Inter';
    ctx.textAlign = 'center';
    ctx.translate(14, padding.top + chartH / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.fillText('DAILY SPEND', 0, 0);
    ctx.restore();

    // Draw bars
    days.forEach((day, i) => {
        const x = padding.left + barGap + i * barGroupW;
        const barH = Math.max((day.spend / maxSpend) * chartH, 3);
        const y = padding.top + chartH - barH;
        const isHovered = state.dailyHoverIndex === i;
        const isSpike = day.anomaly_rate > 15;

        // Bar fills
        const barGradient = ctx.createLinearGradient(x, y, x, padding.top + chartH);
        if (isSpike) {
            barGradient.addColorStop(0, isHovered ? '#ef4444' : 'rgba(239,68,68,0.85)');
            barGradient.addColorStop(1, 'rgba(239,68,68,0.2)');
        } else {
            barGradient.addColorStop(0, isHovered ? '#818cf8' : '#6366f1');
            barGradient.addColorStop(1, 'rgba(99,102,241,0.25)');
        }

        // Spike glow
        if (isSpike) {
            ctx.shadowColor = 'rgba(239,68,68,0.35)';
            ctx.shadowBlur = isHovered ? 16 : 8;
        } else if (isHovered) {
            ctx.shadowColor = 'rgba(99,102,241,0.4)';
            ctx.shadowBlur = 12;
        }

        const r = Math.min(4, barH / 2);
        ctx.beginPath();
        ctx.moveTo(x + r, y);
        ctx.lineTo(x + barW - r, y);
        ctx.arcTo(x + barW, y, x + barW, y + r, r);
        ctx.lineTo(x + barW, padding.top + chartH);
        ctx.lineTo(x, padding.top + chartH);
        ctx.lineTo(x, y + r);
        ctx.arcTo(x, y, x + r, y, r);
        ctx.closePath();
        ctx.fillStyle = barGradient;
        ctx.fill();

        ctx.shadowColor = 'transparent';
        ctx.shadowBlur = 0;

        // Hover highlight outline
        if (isHovered) {
            ctx.strokeStyle = isSpike ? '#ef4444' : '#818cf8';
            ctx.lineWidth = 1.5;
            ctx.stroke();
        }

        // Anomaly count overlay — red dot on top of spike bars
        if (day.anomalies > 0) {
            const dotX = x + barW / 2;
            const dotY = y - 10;
            ctx.beginPath();
            ctx.arc(dotX, dotY, 5, 0, Math.PI * 2);
            ctx.fillStyle = 'rgba(239,68,68,0.9)';
            ctx.fill();
            ctx.fillStyle = '#fff';
            ctx.font = 'bold 7px "JetBrains Mono"';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText(day.anomalies, dotX, dotY);
        }

        // ⚡ hidden anomaly badge
        if (day.has_hidden && day.anomalies === 0) {
            ctx.fillStyle = '#fbbf24';
            ctx.font = '10px sans-serif';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'bottom';
            ctx.fillText('⚡', x + barW / 2, y - 4);
        }

        // X-axis date label (every 5 bars to avoid crowding)
        const showLabel = i === 0 || i === days.length - 1 || i % 5 === 0;
        if (showLabel) {
            const dateObj = new Date(day.date);
            const label = `${dateObj.getMonth() + 1}/${dateObj.getDate()}`;
            ctx.fillStyle = isHovered ? '#f1f5f9' : 'rgba(148,163,184,0.55)';
            ctx.font = isHovered ? '600 9px "JetBrains Mono"' : '9px "JetBrains Mono"';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'top';
            ctx.fillText(label, x + barW / 2, padding.top + chartH + 6);
        }

        // Hover tooltip: spend + anomalies
        if (isHovered) {
            const tipX = x + barW / 2;
            const tipY = Math.max(y - 30, padding.top + 4);
            const label1 = '$' + day.spend.toLocaleString(undefined, { maximumFractionDigits: 0 });
            const label2 = day.anomalies + ' anomalies';
            const bgW = 86;
            const bgH = 30;
            ctx.fillStyle = 'rgba(15,23,42,0.92)';
            ctx.beginPath();
            ctx.roundRect(tipX - bgW / 2, tipY - 2, bgW, bgH, 5);
            ctx.fill();
            ctx.strokeStyle = 'rgba(99,102,241,0.25)';
            ctx.lineWidth = 1;
            ctx.stroke();
            ctx.fillStyle = '#f1f5f9';
            ctx.font = 'bold 10px "JetBrains Mono"';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'top';
            ctx.fillText(label1, tipX, tipY + 1);
            ctx.fillStyle = day.anomalies > 0 ? '#fca5a5' : '#94a3b8';
            ctx.font = '9px "JetBrains Mono"';
            ctx.fillText(label2, tipX, tipY + 14);
        }

        // Store rect for click / hover detection
        state.dailyBarRects.push({
            x: x - barGap * 0.4,
            y: padding.top,
            w: barGroupW,
            h: chartH,
            date: day.date,
            dayData: day,
            barCenterX: x + barW / 2,
        });
    });

    // ── Avg spend baseline reference line ────────────────────
    const avgSpend = state.dailyAvgSpend;
    if (avgSpend > 0 && avgSpend <= maxSpend) {
        const avgY = padding.top + chartH - (avgSpend / maxSpend) * chartH;

        // Dashed line
        ctx.save();
        ctx.setLineDash([6, 4]);
        ctx.strokeStyle = 'rgba(251, 191, 36, 0.55)';  // amber
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(padding.left, avgY);
        ctx.lineTo(w - padding.right, avgY);
        ctx.stroke();
        ctx.setLineDash([]);

        // Label
        ctx.fillStyle = 'rgba(251, 191, 36, 0.75)';
        ctx.font = '9px "JetBrains Mono"';
        ctx.textAlign = 'left';
        ctx.textBaseline = 'bottom';
        ctx.fillText(
            'AVG $' + avgSpend.toLocaleString(undefined, { maximumFractionDigits: 0 }),
            padding.left + 4,
            avgY - 3
        );
        ctx.restore();
    }
}

// ── Daily Chart Interactivity ─────────────────────────────

(function attachDailyChartEvents() {
    const canvas = document.getElementById('dailyChart');
    if (!canvas) return;

    canvas.addEventListener('mousemove', (e) => {
        const rect = canvas.getBoundingClientRect();
        const mx = (e.clientX - rect.left) * (canvas.width / rect.width) / (window.devicePixelRatio || 1);
        const my = (e.clientY - rect.top) * (canvas.height / rect.height) / (window.devicePixelRatio || 1);

        let hovered = -1;
        state.dailyBarRects.forEach((bar, i) => {
            if (mx >= bar.x && mx <= bar.x + bar.w && my >= bar.y && my <= bar.y + bar.h) {
                hovered = i;
            }
        });

        if (hovered !== state.dailyHoverIndex) {
            state.dailyHoverIndex = hovered;
            canvas.style.cursor = hovered >= 0 ? 'pointer' : 'default';
            drawDailyChart();
        }
    });

    canvas.addEventListener('mouseleave', () => {
        state.dailyHoverIndex = -1;
        canvas.style.cursor = 'default';
        drawDailyChart();
    });

    canvas.addEventListener('click', (e) => {
        const rect = canvas.getBoundingClientRect();
        const mx = (e.clientX - rect.left) * (canvas.width / rect.width) / (window.devicePixelRatio || 1);
        const my = (e.clientY - rect.top) * (canvas.height / rect.height) / (window.devicePixelRatio || 1);

        state.dailyBarRects.forEach((bar) => {
            if (mx >= bar.x && mx <= bar.x + bar.w && my >= bar.y && my <= bar.y + bar.h) {
                openDayDrillDown(state.selectedRegion, bar.date, bar.dayData);
            }
        });
    });
})();

// ═══════════════════════════════════════════════════════════
//  DAY DRILL-DOWN MODAL
// ═══════════════════════════════════════════════════════════

async function openDayDrillDown(region, date, dayData) {
    const modal = document.getElementById('dayModal');
    const titleEl = document.getElementById('modalDayTitle');
    const subtitleEl = document.getElementById('modalDaySubtitle');
    const summaryEl = document.getElementById('modalDaySummary');
    const bodyEl = document.getElementById('dayModalBody');

    modal.style.display = 'flex';

    // Format date string nicely
    const dateObj = new Date(date + 'T12:00:00');
    const niceDate = dateObj.toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });
    const isSpike = (dayData && dayData.anomaly_rate > 15);

    titleEl.textContent = (isSpike ? '🚨 ' : '📅 ') + niceDate;
    subtitleEl.textContent = `${region} · Click a bar to explore another day`;

    // Show loading in summary and body
    summaryEl.innerHTML = '';
    bodyEl.innerHTML = `
        <div class="modal-loading">
            <div class="spinner"></div>
            <span>Loading day details...</span>
        </div>
    `;

    try {
        const res = await fetch(`/api/region/${encodeURIComponent(region)}/day/${encodeURIComponent(date)}/details`);
        const data = await res.json();

        const s = data.summary || {};

        summaryEl.innerHTML = `
            <div class="modal-day-stat">
                <span class="modal-day-stat-label">Orders</span>
                <span class="modal-day-stat-value">${(s.orders || 0).toLocaleString()}</span>
            </div>
            <div class="modal-day-stat">
                <span class="modal-day-stat-label">Revenue</span>
                <span class="modal-day-stat-value">$${(s.spend || 0).toLocaleString(undefined, {maximumFractionDigits: 0})}</span>
            </div>
            <div class="modal-day-stat">
                <span class="modal-day-stat-label">Anomalies</span>
                <span class="modal-day-stat-value ${(s.anomalies || 0) > 0 ? 'danger' : 'success'}">${s.anomalies || 0}</span>
            </div>
            <div class="modal-day-stat">
                <span class="modal-day-stat-label">Anomaly Rate</span>
                <span class="modal-day-stat-value ${(s.anomaly_rate || 0) > 15 ? 'danger' : (s.anomaly_rate || 0) > 5 ? 'warning' : 'success'}">${s.anomaly_rate || 0}%</span>
            </div>
            <div class="modal-day-stat">
                <span class="modal-day-stat-label">Customers</span>
                <span class="modal-day-stat-value">${s.unique_customers || 0}</span>
            </div>
        `;

        const customers = data.customers || [];
        if (customers.length === 0) {
            bodyEl.innerHTML = `
                <div class="modal-loading">
                    <span>No customer data found for this day.</span>
                </div>
            `;
            return;
        }

        bodyEl.innerHTML = `<div class="customer-grid">${customers.map(c => buildDayCustomerCard(c)).join('')}</div>`;

    } catch (err) {
        bodyEl.innerHTML = `
            <div class="modal-loading">
                <span style="color: var(--accent-red);">Failed to load: ${err.message}</span>
            </div>
        `;
    }
}

function buildDayCustomerCard(customer) {
    const direction = customer.deviation_direction;
    const zScore = customer.spend_z_score;
    const hasAnomalies = customer.anomaly_count > 0;

    let cardClass = 'customer-card';
    if (hasAnomalies) cardClass += ' has-anomalies';
    else if (direction === 'high') cardClass += ' flagged-high';
    else if (direction === 'low') cardClass += ' flagged-low';

    let statusTag = '';
    if (hasAnomalies) {
        statusTag = `<span class="customer-status-tag anomaly">⚠ ${customer.anomaly_count} Anomalies</span>`;
    } else if (direction === 'high') {
        statusTag = `<span class="customer-status-tag high">↑ Spend High (${zScore > 0 ? '+' : ''}${zScore}σ)</span>`;
    } else if (direction === 'low') {
        statusTag = `<span class="customer-status-tag low">↓ Spend Low (${zScore}σ)</span>`;
    } else {
        statusTag = `<span class="customer-status-tag normal">✓ Normal</span>`;
    }

    const anomalyListHTML = customer.anomalous_orders && customer.anomalous_orders.length > 0
        ? `<div class="customer-anomaly-list">
                <h4>Anomalous Orders Today</h4>
                ${customer.anomalous_orders.map(a => `
                    <div class="mini-anomaly-row">
                        <span class="mini-anomaly-id">${a.order_id || ''}</span>
                        <span class="mini-anomaly-product">${a.product_name || ''} × ${(a.quantity || 0).toLocaleString()}</span>
                        <span class="mini-anomaly-risk">${a.risk_score || 0}/100</span>
                        <div class="mini-anomaly-rules">
                            ${(a.triggered_rules || []).map(r => `<span class="mini-rule-tag">${r}</span>`).join('')}
                        </div>
                    </div>
                `).join('')}
           </div>`
        : '';

    return `
        <div class="${cardClass}">
            <div class="customer-card-header">
                <div class="customer-name-area">
                    <span class="customer-name">${customer.customer_name}</span>
                    <span class="customer-city">${customer.customer_city}</span>
                </div>
                ${statusTag}
            </div>
            <div class="customer-stats-row">
                <div class="customer-stat">
                    <span class="customer-stat-label">Orders Today</span>
                    <span class="customer-stat-value">${customer.order_count}</span>
                </div>
                <div class="customer-stat">
                    <span class="customer-stat-label">Anomalies</span>
                    <span class="customer-stat-value ${customer.anomaly_count > 0 ? 'orange' : ''}">${customer.anomaly_count}</span>
                </div>
                <div class="customer-stat">
                    <span class="customer-stat-label">Day Spend</span>
                    <span class="customer-stat-value">$${customer.total_spend.toLocaleString(undefined, {minimumFractionDigits: 2})}</span>
                </div>
                <div class="customer-stat">
                    <span class="customer-stat-label">Qty Total</span>
                    <span class="customer-stat-value">${(customer.total_quantity || 0).toLocaleString()}</span>
                </div>
                <div class="customer-stat">
                    <span class="customer-stat-label">Spend Z-Score</span>
                    <span class="customer-stat-value ${direction === 'high' ? 'red' : direction === 'low' ? 'cyan' : ''}">${zScore > 0 ? '+' : ''}${zScore}</span>
                </div>
            </div>
            ${anomalyListHTML}
        </div>
    `;
}

function closeDayModal() {
    const modal = document.getElementById('dayModal');
    if (modal) modal.style.display = 'none';
}

document.getElementById('dayModalClose')?.addEventListener('click', closeDayModal);
document.getElementById('dayModal')?.addEventListener('click', (e) => {
    if (e.target.id === 'dayModal') closeDayModal();
});
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeDayModal();
});

// ═══════════════════════════════════════════════════════════
//  TIMELINE CHART — Hourly view for static data
// ═══════════════════════════════════════════════════════════

function drawTimelineChart() {
    const canvas = document.getElementById('timelineChart');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;

    canvas.width = canvas.offsetWidth * dpr;
    canvas.height = 200 * dpr;
    ctx.scale(dpr, dpr);

    const w = canvas.offsetWidth;
    const h = 200;
    const padding = { top: 20, right: 20, bottom: 30, left: 50 };

    ctx.clearRect(0, 0, w, h);

    const data = state.timelineData;
    if (!data || data.length === 0) {
        ctx.fillStyle = 'rgba(148, 163, 184, 0.3)';
        ctx.font = '13px Inter';
        ctx.textAlign = 'center';
        ctx.fillText('Loading hourly data...', w / 2, h / 2);
        return;
    }

    const chartW = w - padding.left - padding.right;
    const chartH = h - padding.top - padding.bottom;

    const orderValues = data.map(d => d.orders);
    const anomalyValues = data.map(d => d.anomalies);
    const maxVal = Math.max(...orderValues, 1);

    // Grid lines
    ctx.strokeStyle = 'rgba(255,255,255,0.05)';
    ctx.lineWidth = 1;
    for (let i = 0; i <= 4; i++) {
        const y = padding.top + (chartH / 4) * i;
        ctx.beginPath();
        ctx.moveTo(padding.left, y);
        ctx.lineTo(w - padding.right, y);
        ctx.stroke();
    }

    // Area fill
    const gradient = ctx.createLinearGradient(0, padding.top, 0, h - padding.bottom);
    gradient.addColorStop(0, 'rgba(99, 102, 241, 0.3)');
    gradient.addColorStop(1, 'rgba(99, 102, 241, 0)');

    ctx.beginPath();
    orderValues.forEach((val, i) => {
        const x = padding.left + (i / (orderValues.length - 1)) * chartW;
        const y = padding.top + chartH - (val / maxVal) * chartH;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
    });
    ctx.lineTo(padding.left + chartW, padding.top + chartH);
    ctx.lineTo(padding.left, padding.top + chartH);
    ctx.closePath();
    ctx.fillStyle = gradient;
    ctx.fill();

    // Orders line
    ctx.beginPath();
    ctx.strokeStyle = '#6366f1';
    ctx.lineWidth = 2;
    orderValues.forEach((val, i) => {
        const x = padding.left + (i / (orderValues.length - 1)) * chartW;
        const y = padding.top + chartH - (val / maxVal) * chartH;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
    });
    ctx.stroke();

    // Anomaly dots
    anomalyValues.forEach((val, i) => {
        if (val > 0) {
            const x = padding.left + (i / (orderValues.length - 1)) * chartW;
            const y = padding.top + chartH - (orderValues[i] / maxVal) * chartH;
            ctx.beginPath();
            ctx.arc(x, y, 4, 0, Math.PI * 2);
            ctx.fillStyle = '#ef4444';
            ctx.fill();
            ctx.beginPath();
            ctx.arc(x, y, 7, 0, Math.PI * 2);
            ctx.strokeStyle = 'rgba(239, 68, 68, 0.4)';
            ctx.lineWidth = 2;
            ctx.stroke();
        }
    });

    // X labels (hourly)
    ctx.fillStyle = 'rgba(148, 163, 184, 0.6)';
    ctx.font = '9px "JetBrains Mono"';
    ctx.textAlign = 'center';
    data.forEach((d, i) => {
        if (i % 3 === 0) { // show every 3 hours
            const x = padding.left + (i / (data.length - 1)) * chartW;
            ctx.fillText(d.label, x, h - 8);
        }
    });

    // Y labels
    ctx.textAlign = 'right';
    ctx.font = '10px "JetBrains Mono"';
    for (let i = 0; i <= 4; i++) {
        const y = padding.top + (chartH / 4) * i;
        const val = Math.round(maxVal - (maxVal / 4) * i);
        ctx.fillText(val, padding.left - 8, y + 4);
    }
}

// ═══════════════════════════════════════════════════════════
//  CATEGORY DONUT CHART
// ═══════════════════════════════════════════════════════════

function drawCategoryChart() {
    const canvas = document.getElementById('categoryChart');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;

    canvas.width = canvas.offsetWidth * dpr;
    canvas.height = 200 * dpr;
    ctx.scale(dpr, dpr);

    const w = canvas.offsetWidth;
    const h = 200;
    const data = state.stats.category_anomalies || {};
    const entries = Object.entries(data);

    ctx.clearRect(0, 0, w, h);

    if (entries.length === 0) {
        ctx.fillStyle = 'rgba(148, 163, 184, 0.3)';
        ctx.font = '13px Inter';
        ctx.textAlign = 'center';
        ctx.fillText('No data yet', w / 2, h / 2);
        return;
    }

    const total = entries.reduce((sum, [, v]) => sum + v, 0);
    const colors = ['#6366f1', '#8b5cf6', '#ef4444', '#f59e0b', '#10b981', '#06b6d4', '#ec4899', '#f97316'];

    const cx = w * 0.35;
    const cy = h / 2;
    const radius = Math.min(cx - 10, cy - 10, 70);
    const innerRadius = radius * 0.55;

    let startAngle = -Math.PI / 2;

    entries.forEach(([category, count], i) => {
        const sliceAngle = (count / total) * Math.PI * 2;
        const color = colors[i % colors.length];

        ctx.beginPath();
        ctx.arc(cx, cy, radius, startAngle, startAngle + sliceAngle);
        ctx.arc(cx, cy, innerRadius, startAngle + sliceAngle, startAngle, true);
        ctx.closePath();
        ctx.fillStyle = color;
        ctx.fill();

        startAngle += sliceAngle;
    });

    // Center text
    ctx.fillStyle = '#f1f5f9';
    ctx.font = 'bold 22px "JetBrains Mono"';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(total, cx, cy - 6);
    ctx.font = '10px Inter';
    ctx.fillStyle = '#94a3b8';
    ctx.fillText('TOTAL', cx, cy + 12);

    // Legend
    const legendX = w * 0.65;
    let legendY = 20;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'top';

    entries.forEach(([category, count], i) => {
        const color = colors[i % colors.length];
        const pct = Math.round((count / total) * 100);

        ctx.fillStyle = color;
        ctx.fillRect(legendX, legendY + 2, 10, 10);

        ctx.fillStyle = '#cbd5e1';
        ctx.font = '11px Inter';
        ctx.fillText(`${truncate(category, 12)}`, legendX + 16, legendY);

        ctx.fillStyle = '#64748b';
        ctx.font = '10px "JetBrains Mono"';
        ctx.fillText(`${count} (${pct}%)`, legendX + 16, legendY + 14);

        legendY += 32;
    });
}

// ── Utilities ────────────────────────────────────────────

function truncate(str, max) {
    return str.length > max ? str.substring(0, max) + '…' : str;
}

// ── Init ─────────────────────────────────────────────────

window.addEventListener('resize', () => {
    drawTimelineChart();
    drawCategoryChart();
    drawDailyChart();
});

