// --- PC Performance Optimizer ---
    async function fetchOptimizerDiagnostics() {
      const refreshBtn = document.getElementById('btnRefreshOpt');
      if (refreshBtn) refreshBtn.innerText = '🔄 Scanning...';
      try {
        const res = await fetch('/api/optimizer/diagnostics');
        const data = await res.json();
        if (data.status !== 'success') return;

        // Health Score badge
        const scoreBadge = document.getElementById('optimizerScoreBadge');
        if (scoreBadge) {
          scoreBadge.innerText = `Health Score: ${data.health_score}/100 (${data.score_status})`;
          if (data.health_score >= 85) {
            scoreBadge.style.color = 'var(--accent-green)';
            scoreBadge.style.background = 'rgba(16, 185, 129, 0.15)';
          } else if (data.health_score >= 70) {
            scoreBadge.style.color = 'var(--accent-cyan)';
            scoreBadge.style.background = 'rgba(0, 242, 254, 0.15)';
          } else {
            scoreBadge.style.color = 'var(--accent-pink)';
            scoreBadge.style.background = 'rgba(244, 63, 94, 0.15)';
          }
        }

        // Quick Overview Card
        const qRam = document.getElementById('quickOptRam');
        if (qRam && data.memory) qRam.innerText = `${data.memory.percent_used}%`;
        const qDisk = document.getElementById('quickOptDisk');
        if (qDisk && data.disk) qDisk.innerText = `${data.disk.free_gb} GB`;
        const qTemp = document.getElementById('quickOptTemp');
        if (qTemp && data.temp_bloat) qTemp.innerText = `${data.temp_bloat.size_mb} MB`;
        const qAdvice = document.getElementById('quickOptAdvice');
        if (qAdvice) {
          if (data.recommendations && data.recommendations.length > 0) {
            qAdvice.innerText = `${data.recommendations.length} action(s) available to boost speed.`;
          } else {
            qAdvice.innerText = 'System is tuned & operating optimally.';
          }
        }

        // Diagnostic Grid Cards
        // 1. RAM
        if (data.memory) {
          const ramBadge = document.getElementById('optRamBadge');
          if (ramBadge) ramBadge.innerText = `${data.memory.percent_used}%`;
          const ramUsage = document.getElementById('optRamUsage');
          if (ramUsage) ramUsage.innerText = `${data.memory.used_gb} GB / ${data.memory.total_gb} GB`;
          const ramBar = document.getElementById('optRamBar');
          if (ramBar) ramBar.style.width = `${Math.min(100, data.memory.percent_used)}%`;
          const ramAvail = document.getElementById('optRamAvail');
          if (ramAvail) ramAvail.innerText = `Available: ${data.memory.avail_gb} GB`;
        }

        // 2. Disk
        if (data.disk) {
          const diskBadge = document.getElementById('optDiskBadge');
          if (diskBadge) diskBadge.innerText = `${Math.round(100 - data.disk.percent_used)}% Free`;
          const diskUsage = document.getElementById('optDiskUsage');
          if (diskUsage) diskUsage.innerText = `${data.disk.free_gb} GB Free`;
          const diskBar = document.getElementById('optDiskBar');
          if (diskBar) diskBar.style.width = `${Math.min(100, data.disk.percent_used)}%`;
          const diskTotal = document.getElementById('optDiskTotal');
          if (diskTotal) diskTotal.innerText = `Total: ${data.disk.total_gb} GB`;
          const diskPercent = document.getElementById('optDiskPercent');
          if (diskPercent) diskPercent.innerText = `${data.disk.percent_used}% Used`;
        }

        // 3. Temp Bloat
        if (data.temp_bloat) {
          const tempBadge = document.getElementById('optTempBadge');
          if (tempBadge) tempBadge.innerText = `${data.temp_bloat.size_mb} MB`;
          const tempSize = document.getElementById('optTempSize');
          if (tempSize) tempSize.innerText = `${data.temp_bloat.size_mb} MB Junk`;
          const tempFiles = document.getElementById('optTempFiles');
          if (tempFiles) tempFiles.innerText = `${data.temp_bloat.file_count} files in Windows Temp`;
        }

        // 4. Startup Apps
        const startupBadge = document.getElementById('optStartupBadge');
        if (startupBadge) startupBadge.innerText = `${data.startup_apps_count || 0} Apps`;
        const startupCount = document.getElementById('optStartupCount');
        if (startupCount) startupCount.innerText = `${data.startup_apps_count || 0} Active on Boot`;

        // 5. OS & Software Upgrades
        if (data.upgrades) {
          renderOptimizerUpgrades(data.upgrades);
        }

        // Render Recommendations
        const recomCount = document.getElementById('optRecomCount');
        if (recomCount) recomCount.innerText = `${data.recommendations ? data.recommendations.length : 0} Actions Available`;
        renderOptimizerRecommendations(data.recommendations || []);

        // Render Top Processes
        const procCount = document.getElementById('optProcessCount');
        if (procCount) procCount.innerText = `${data.top_processes ? data.top_processes.length : 0} Processes`;
        renderOptimizerProcesses(data.top_processes || []);

        // Load Human-in-the-Loop Windows Startup Workbench, CPU/RAM Risk-Gated Workbench, Power Diagnostics & Windows Services HITL Workbench
        if (typeof fetchStartupHitlAudit === 'function') {
          fetchStartupHitlAudit(false);
        }
        if (typeof fetchResourceHitlAudit === 'function') {
          fetchResourceHitlAudit();
        }
        if (typeof fetchPowerDiagnostics === 'function') {
          fetchPowerDiagnostics(false);
        }
        if (typeof fetchServicesHitlAudit === 'function') {
          fetchServicesHitlAudit(false);
        }

      } catch (e) {
        console.error('Error fetching optimizer diagnostics:', e);
      } finally {
        if (refreshBtn) refreshBtn.innerText = '🔄 Rescan System';
      }
    }

    function renderOptimizerUpgrades(upg) {
      if (!upg) return;
      const osInfo = upg.os_info || {};
      const osUpdates = Array.isArray(upg.os_updates)
        ? upg.os_updates
        : (Array.isArray(osInfo.pending_os_updates) ? osInfo.pending_os_updates : []);
      const swPackages = Array.isArray(upg.software_upgrades)
        ? upg.software_upgrades
        : (upg.software_upgrades && Array.isArray(upg.software_upgrades.packages) ? upg.software_upgrades.packages : []);
      const policy = upg.policy || {};
      const totalPending = Number(upg.total_pending_count !== undefined ? upg.total_pending_count : (upg.total_pending || (osUpdates.length + swPackages.length)));
      const secCount = Number(upg.security_critical_count !== undefined ? upg.security_critical_count : (upg.security_or_critical_count || 0));
      const osDisplayName = osInfo.display_version || osInfo.os_name || osInfo.os_family || 'OS';
      const osBuildStr = osInfo.build_number || osInfo.os_build || osInfo.os_version || 'Current';

      // Metric Card
      const upgBadge = document.getElementById('optUpgradesBadge');
      if (upgBadge) {
        if (totalPending === 0 && !osInfo.pending_reboot) {
          upgBadge.innerText = 'Up to Date';
          upgBadge.style.color = 'var(--accent-green)';
          upgBadge.style.background = 'rgba(16, 185, 129, 0.15)';
        } else if (secCount > 0 || osInfo.pending_reboot) {
          upgBadge.innerText = osInfo.pending_reboot ? 'Reboot Needed' : `${secCount} Critical`;
          upgBadge.style.color = 'var(--accent-pink)';
          upgBadge.style.background = 'rgba(244, 63, 94, 0.15)';
        } else {
          upgBadge.innerText = `${totalPending} Available`;
          upgBadge.style.color = 'var(--accent-amber)';
          upgBadge.style.background = 'rgba(245, 158, 11, 0.15)';
        }
      }

      const upgCount = document.getElementById('optUpgradesCount');
      if (upgCount) {
        upgCount.innerText = `${totalPending} Pending`;
      }
      const upgShortcut = document.getElementById('optShortcutUpgPill');
      if (upgShortcut) {
        upgShortcut.textContent = totalPending > 0 ? `${totalPending} Pending` : 'OK';
        upgShortcut.style.color = totalPending > 0 ? '#fde047' : '#34d399';
        upgShortcut.style.background = totalPending > 0 ? 'rgba(251,191,36,0.2)' : 'rgba(16,185,129,0.2)';
      }
      const upgOsSub = document.getElementById('optUpgradesOsSub');
      if (upgOsSub) {
        upgOsSub.innerText = `${osDisplayName} (Build ${osBuildStr})`;
      }
      const upgSecSub = document.getElementById('optUpgradesSecuritySub');
      if (upgSecSub) {
        upgSecSub.innerText = `${secCount} Security / Critical`;
      }

      // Hub Pills & Policy Checkboxes
      const osPill = document.getElementById('optOsVersionPill');
      if (osPill) {
        osPill.innerText = `🖥 ${osDisplayName} • Build ${osBuildStr}`;
      }
      const rebootPill = document.getElementById('optRebootPill');
      if (rebootPill) {
        rebootPill.style.display = osInfo.pending_reboot ? 'inline-block' : 'none';
      }

      const chkSec = document.getElementById('optPolicySecurity');
      if (chkSec && policy.auto_install_security_and_patch !== undefined) {
        chkSec.checked = !!policy.auto_install_security_and_patch;
      }
      const chkAll = document.getElementById('optPolicyAllApps');
      if (chkAll && policy.auto_install_all_software !== undefined) {
        chkAll.checked = !!policy.auto_install_all_software;
      }
      const chkOs = document.getElementById('optPolicyOsPatches');
      if (chkOs && policy.auto_install_os_patches !== undefined) {
        chkOs.checked = !!policy.auto_install_os_patches;
      }

      // Render Pending OS + Software Upgrades List
      const listEl = document.getElementById('optUpgradesList');
      if (!listEl) return;

      if (osUpdates.length === 0 && swPackages.length === 0) {
        listEl.innerHTML = `
          <div style="text-align: center; padding: 20px; color: var(--accent-green); background: rgba(16, 185, 129, 0.08); border: 1px solid rgba(16, 185, 129, 0.22); border-radius: 8px; font-size: 12.5px;">
            ✅ <strong>OS &amp; All Installed Software Up to Date!</strong> Autonomous manager checks every 12 hours silently.
          </div>
        `;
        return;
      }

      const rows = [];
      osUpdates.forEach(u => {
        const kbId = u.id || u.kb || '';
        const kbLabel = kbId ? ` (${escapeHtml(String(kbId))})` : '';
        rows.push(`
          <div style="display: flex; justify-content: space-between; align-items: center; padding: 10px 14px; background: rgba(244, 63, 94, 0.06); border: 1px solid rgba(244, 63, 94, 0.25); border-radius: 8px; gap: 10px; flex-wrap: wrap;">
            <div style="display: flex; flex-direction: column; gap: 2px;">
              <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
                <span class="badge" style="background: rgba(244, 63, 94, 0.18); color: #f87171; font-size: 10.5px;">🛡 OS Update</span>
                <strong style="color: #fff; font-size: 13px;">${escapeHtml(String(u.title || 'OS System Update'))}${kbLabel}</strong>
              </div>
              <span style="font-size: 11.5px; color: var(--text-muted);">Severity: ${escapeHtml(String(u.severity || 'Important'))} • Source: ${escapeHtml(String(u.source || 'System Update'))}</span>
            </div>
            <button class="btn" style="font-size: 11.5px; padding: 5px 12px; border-color: #f87171; color: #f87171;" onclick="runAutoUpgradeNow()">⬆️ Stage OS Patch</button>
          </div>
        `);
      });

      swPackages.forEach(pkg => {
        const isSec = pkg.category === 'Security & Critical' || pkg.is_security_or_critical;
        const isDev = pkg.category === 'Developer Tools';
        const catStyle = isSec
          ? 'background: rgba(244, 63, 94, 0.18); color: #f87171;'
          : (isDev ? 'background: rgba(56, 189, 248, 0.16); color: #38bdf8;' : 'background: rgba(168, 85, 247, 0.15); color: #c084fc;');
        const pkgId = String(pkg.id || pkg.name || '');
        rows.push(`
          <div style="display: flex; justify-content: space-between; align-items: center; padding: 10px 14px; background: rgba(255,255,255,0.025); border: 1px solid var(--card-border); border-radius: 8px; gap: 10px; flex-wrap: wrap;">
            <div style="display: flex; flex-direction: column; gap: 2px;">
              <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
                <span class="badge" style="${catStyle} font-size: 10.5px;">${escapeHtml(String(pkg.category || 'Application'))}</span>
                <strong style="color: #fff; font-size: 13px;">${escapeHtml(String(pkg.name || pkgId))}</strong>
                <span style="font-size: 11px; color: var(--text-muted); font-family: monospace;">(${escapeHtml(pkgId)})</span>
              </div>
              <span style="font-size: 11.5px; color: var(--text-muted);">Installed: <code style="color: #cbd5e1;">${escapeHtml(String(pkg.current_version || '?'))}</code> → Available: <code style="color: var(--accent-green); font-weight: 600;">${escapeHtml(String(pkg.available_version || 'Latest'))}</code> • Source: ${escapeHtml(String(pkg.source || 'winget'))}</span>
            </div>
            <button class="btn" style="font-size: 11.5px; padding: 5px 12px; border-color: var(--accent-cyan); color: var(--accent-cyan);" onclick="runAutoUpgradeNow('${escapeHtml(pkgId)}')">⬆️ Upgrade</button>
          </div>
        `);
      });

      listEl.innerHTML = rows.join('');
    }

    async function scanOptimizerUpgradesNow() {
      const btn = document.getElementById('btnOptScanUpgrades');
      const topBtn = document.getElementById('btnScanUpgradesTop');
      if (btn) { btn.innerText = '🔍 Scanning...'; btn.disabled = true; }
      if (topBtn) { topBtn.innerText = '⬆️ Scanning...'; topBtn.disabled = true; }
      try {
        const res = await fetch('/api/optimizer/upgrades?refresh=1');
        const data = await res.json();
        if (data.status === 'success') {
          renderOptimizerUpgrades(data);
          showOptimizerToast(`Upgrade scan complete: ${data.overall_status || 'Up to Date'}`, true);
        } else {
          showOptimizerToast(data.message || 'Upgrade scan returned an error.', false);
        }
      } catch (e) {
        showOptimizerToast('Failed to scan upgrades: ' + e.message, false);
      } finally {
        if (btn) { btn.innerText = '🔍 Scan Upgrades Now'; btn.disabled = false; }
        if (topBtn) { topBtn.innerText = '⬆️ Check Upgrades'; topBtn.disabled = false; }
      }
    }

    async function runAutoUpgradeNow(packageId = '') {
      const btn = document.getElementById('btnOptRunAutoUpgrade');
      if (btn) { btn.innerText = '⬆️ Upgrading Silently...'; btn.disabled = true; }
      try {
        const payload = packageId
          ? { mode: 'install_specific', package_ids: [packageId] }
          : { mode: 'auto_manage', force_scan: true };
        const res = await fetch('/api/optimizer/upgrades/run', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        showOptimizerToast(data.message || 'Autonomous upgrade run completed!', data.status === 'success' || data.status === 'partial');
        await scanOptimizerUpgradesNow();
        fetchOptimizerDiagnostics();
        if (typeof fetchLogs === 'function') fetchLogs();
      } catch (e) {
        showOptimizerToast('Failed to run upgrades: ' + e.message, false);
      } finally {
        if (btn) { btn.innerText = '⬆️ Auto-Upgrade All Now'; btn.disabled = false; }
      }
    }

    async function toggleUpgradePolicySetting(key, enabled) {
      try {
        const payload = {};
        payload[key] = !!enabled;
        const res = await fetch('/api/optimizer/upgrades/policy', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (data.status === 'success') {
          showOptimizerToast('Autonomous upgrade policy saved.', true);
        }
      } catch (e) {
        showOptimizerToast('Failed to update upgrade policy: ' + e.message, false);
      }
    }

    function renderOptimizerRecommendations(recoms) {
      const container = document.getElementById('optRecommendationsList');
      if (!container) return;
      if (!recoms || recoms.length === 0) {
        container.innerHTML = `
          <div style="text-align: center; padding: 26px; color: var(--accent-green); background: rgba(16, 185, 129, 0.08); border: 1px solid rgba(16, 185, 129, 0.2); border-radius: 8px; font-size: 13px;">
            🎉 <strong>All Systems Optimal!</strong> No critical performance bottlenecks detected.
          </div>
        `;
        return;
      }

      container.innerHTML = recoms.map(r => {
        const impactBadge = r.impact === 'High' 
          ? '<span class="badge" style="background: rgba(244, 63, 94, 0.15); color: var(--accent-pink); border: 1px solid rgba(244, 63, 94, 0.3);">High Impact</span>'
          : '<span class="badge" style="background: rgba(245, 158, 11, 0.15); color: var(--accent-amber); border: 1px solid rgba(245, 158, 11, 0.3);">Medium Impact</span>';

        return `
          <div style="display: flex; justify-content: space-between; align-items: center; padding: 14px 16px; background: rgba(255,255,255,0.03); border: 1px solid var(--card-border); border-radius: 8px; gap: 14px; flex-wrap: wrap;">
            <div style="flex: 1; min-width: 240px;">
              <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 4px;">
                <strong style="color: #fff; font-size: 13.5px;">${escapeHtml(r.title)}</strong>
                ${impactBadge}
              </div>
              <div style="font-size: 12px; color: var(--text-muted); line-height: 1.4;">${escapeHtml(r.description)}</div>
            </div>
            <button class="btn ${r.btn_class || 'btn-primary'}" style="font-size: 12px; white-space: nowrap; padding: 6px 14px;" onclick="triggerOptimizerAction('${r.action_id}')">
              ${escapeHtml(r.button_text)}
            </button>
          </div>
        `;
      }).join('');
    }

    function renderOptimizerProcesses(procs) {
      const container = document.getElementById('optProcessList');
      if (!container) return;
      if (!procs || procs.length === 0) {
        container.innerHTML = `<div style="text-align: center; color: var(--text-muted); padding: 20px; font-size: 12px;">No process telemetry available.</div>`;
        return;
      }

      container.innerHTML = procs.map(p => {
        const info = _describeOptimizerItem(p.name, { ramMb: Number(p.mem_mb || 0), kind: 'process' });
        return `
          <div style="padding: 9px 12px; background: rgba(255,255,255,0.025); border: 1px solid rgba(148,163,184,0.14); border-radius: 8px; font-size: 12px;">
            <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap;">
              <div style="display: flex; align-items: center; gap: 7px; flex-wrap: wrap;">
                <span style="color: #38bdf8; font-family: monospace; font-size: 10.5px;">#${p.pid}</span>
                <strong style="color: #f8fafc;">${escapeHtml(p.name)}</strong>
                <span class="badge" style="font-size: 9.5px; background: ${info.recColor}20; color: ${info.recColor}; border: 1px solid ${info.recColor}44;">💡 ${escapeHtml(info.recBadge)}</span>
              </div>
              <div style="display: flex; align-items: center; gap: 8px;">
                <span style="font-weight: 700; color: ${Number(p.mem_mb || 0) >= 250 ? '#fda4af' : 'var(--accent-cyan)'}; font-family: monospace;">${p.mem_mb} MB</span>
                <button type="button" class="btn" style="font-size: 9.5px; padding: 2px 7px;" onclick="jumpToOptimizerSection('${info.jumpTarget || 'optCpuMemHitlCard'}')" title="Jump to HITL controls for this item">Manage →</button>
              </div>
            </div>
            <div style="font-size: 11px; color: #cbd5e1; margin-top: 4px; line-height: 1.4;">
              <span style="color: #94a3b8;">📖 What it does:</span> ${escapeHtml(info.description)}
            </div>
            <div style="font-size: 11px; color: ${info.recColor}; margin-top: 2px; line-height: 1.4;">
              <strong>💡 Recommendation:</strong> ${escapeHtml(info.recommendation)}
            </div>
          </div>
        `;
      }).join('');
    }

    function showOptimizerToast(msg, isSuccess = true) {
      const banner = document.getElementById('optimizerActionBanner');
      const text = document.getElementById('optimizerActionBannerText');
      if (!banner || !text) return;
      banner.style.display = 'flex';
      text.innerText = msg;
      if (isSuccess) {
        banner.style.background = 'rgba(16, 185, 129, 0.15)';
        banner.style.border = '1px solid rgba(16, 185, 129, 0.4)';
        banner.style.color = '#34d399';
      } else {
        banner.style.background = 'rgba(239, 68, 68, 0.15)';
        banner.style.border = '1px solid rgba(239, 68, 68, 0.4)';
        banner.style.color = '#f87171';
      }
      setTimeout(() => {
        if (banner) banner.style.display = 'none';
      }, 6000);
    }

    async function triggerOptimizerAction(actionId) {
      if (actionId === 'clean_temp') return runCleanTemp();
      if (actionId === 'flush_dns') return runFlushDns();
      if (actionId === 'purge_caches') return runPurgeDevCaches();
      if (actionId === 'optimize_ram') return runOptimizeRam();
      if (actionId === 'open_startup') return runOpenStartupSettings();
      if (actionId === 'manage_upgrades') return runAutoUpgradeNow();
    }

    async function runCleanTemp() {
      try {
        const res = await fetch('/api/optimizer/clean_temp', { method: 'POST', headers: {'Content-Type': 'application/json'} });
        const data = await res.json();
        showOptimizerToast(data.message || 'Cleaned temp files!', data.status === 'success');
        fetchOptimizerDiagnostics();
        fetchLogs();
      } catch (e) {
        showOptimizerToast('Failed to clean temp: ' + e.message, false);
      }
    }

    async function runFlushDns() {
      try {
        const res = await fetch('/api/optimizer/flush_dns', { method: 'POST', headers: {'Content-Type': 'application/json'} });
        const data = await res.json();
        showOptimizerToast(data.message || 'DNS Cache Flushed!', data.status === 'success');
        fetchOptimizerDiagnostics();
        fetchLogs();
      } catch (e) {
        showOptimizerToast('Failed to flush DNS: ' + e.message, false);
      }
    }

    async function runPurgeDevCaches() {
      try {
        const res = await fetch('/api/optimizer/purge_caches', { method: 'POST', headers: {'Content-Type': 'application/json'} });
        const data = await res.json();
        showOptimizerToast(data.message || 'Dev Caches Purged!', data.status === 'success');
        fetchOptimizerDiagnostics();
        fetchLogs();
      } catch (e) {
        showOptimizerToast('Failed to purge caches: ' + e.message, false);
      }
    }

    async function runOptimizeRam() {
      try {
        const res = await fetch('/api/optimizer/optimize_ram', { method: 'POST', headers: {'Content-Type': 'application/json'} });
        const data = await res.json();
        showOptimizerToast(data.message || 'RAM Optimized!', data.status === 'success');
        fetchOptimizerDiagnostics();
        fetchLogs();
      } catch (e) {
        showOptimizerToast('Failed to optimize RAM: ' + e.message, false);
      }
    }

    async function runOpenStartupSettings() {
      try {
        const res = await fetch('/api/optimizer/open_startup', { method: 'POST', headers: {'Content-Type': 'application/json'} });
        const data = await res.json();
        showOptimizerToast(data.message || 'Opened Startup Settings.', data.status === 'success');
        fetchLogs();
      } catch (e) {
        showOptimizerToast('Failed to open startup settings: ' + e.message, false);
      }
    }

    async function runCompleteOptimization() {
      const btn = document.getElementById('btnAutoTune');
      if (btn) {
        btn.innerText = '⚡ Tuning PC...';
        btn.disabled = true;
      }
      try {
        const res = await fetch('/api/optimizer/auto_tune', { method: 'POST', headers: {'Content-Type': 'application/json'} });
        const data = await res.json();
        showOptimizerToast(data.message || '1-Click Optimization complete!', data.status === 'success');
        fetchOptimizerDiagnostics();
        fetchLogs();
      } catch (e) {
        showOptimizerToast('Optimization failed: ' + e.message, false);
      } finally {
        if (btn) {
          btn.innerText = '⚡ 1-Click Complete Tuning';
          btn.disabled = false;
        }
      }
    }

    // --- Human-in-the-Loop Windows Startup Optimizer ---
    const StartupHitlState = {
      audit: null,
      filter: 'all',
    };

    function _optEsc(s) {
      if (typeof escapeHtml === 'function') return escapeHtml(String(s == null ? '' : s));
      return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    function _optEscJs(s) {
      return _optEsc(String(s == null ? '' : s).replace(/\\/g, '\\\\').replace(/'/g, "\\'"));
    }

    // --- Plain-English Item Knowledge & Personalized Optimization Recommender ($0.00 Local) ---
    const _OPT_ITEM_CATALOG = [
      { match: /dell\.?techhub|delltechhub/i, desc: 'Dell OEM background suite (spawns multiple Analytics, Instrumentation, DataManager & Diagnostics sub-agents).', rec: 'Set DellTechHub service to Manual in Windows Services — typically reclaims 800–1,200 MB RAM and heavy background CPU.', badge: 'Set Service Manual', color: '#34d399', jump: 'optServicesHitlCard' },
      { match: /supportassist/i, desc: 'Dell SupportAssist telemetry, hardware scan & warranty background agent.', rec: 'Set SupportAssistAgent service to Manual — reclaims ~370 MB RAM immediately; you can still launch Dell updates manually.', badge: 'Set Service Manual', color: '#34d399', jump: 'optServicesHitlCard' },
      { match: /dellclientmanagement|dell\.?coreservices|dell\.?update/i, desc: 'Dell OEM companion update/client management background helper.', rec: 'Set DellClientManagementService to Manual to stop background RAM & CPU wakeups.', badge: 'Set Service Manual', color: '#34d399', jump: 'optServicesHitlCard' },
      { match: /hpprintscandoctor|hp\s*print/i, desc: 'HP Print Scan Doctor background printer troubleshooter.', rec: 'Set HPPrintScanDoctorService to Manual — only needed if actively troubleshooting an HP printer.', badge: 'Set Service Manual', color: '#34d399', jump: 'optServicesHitlCard' },
      { match: /nvtelemetry/i, desc: 'NVIDIA usage telemetry uploader service.', rec: 'Disable NvTelemetryContainer — saves background overhead without affecting NVIDIA GPU drivers.', badge: 'Disable Service', color: '#34d399', jump: 'optServicesHitlCard' },
      { match: /diagtrack/i, desc: 'Windows Connected User Experiences & Telemetry collector.', rec: 'Disable DiagTrack service to stop background telemetry RAM/disk/network usage.', badge: 'Disable Service', color: '#34d399', jump: 'optServicesHitlCard' },
      { match: /msedgewebview2/i, desc: 'Embedded Microsoft Edge WebView2 runtime used by Windows Widgets, Office, Teams, and desktop apps.', rec: 'Safe for Low-Risk Auto RAM Trim / Lower Priority; close unused Widgets or Teams panels if RAM stays high.', badge: 'Trim RAM (Low Risk)', color: '#34d399', jump: 'optCpuMemHitlCard' },
      { match: /^chrome(\.exe)?$/i, desc: 'Google Chrome browser process (tabs, extensions & GPU renderer).', rec: 'Close unused tabs, enable Chrome Memory Saver, or click Trim RAM in CPU/RAM HITL (avoid Kill if you have unsaved forms).', badge: 'Trim RAM / Close Tabs', color: '#fbbf24', jump: 'optCpuMemHitlCard' },
      { match: /^msedge(\.exe)?$/i, desc: 'Microsoft Edge browser process (tabs, sleeping tabs & sidebar apps).', rec: 'Enable Sleeping Tabs or click Trim RAM / Lower Priority when idle instead of Force Kill.', badge: 'Trim RAM / Close Tabs', color: '#fbbf24', jump: 'optCpuMemHitlCard' },
      { match: /^firefox(\.exe)?$/i, desc: 'Mozilla Firefox browser process.', rec: 'Close inactive tabs or click Trim RAM in CPU/RAM HITL to reclaim cached pages safely.', badge: 'Trim RAM', color: '#fbbf24', jump: 'optCpuMemHitlCard' },
      { match: /^(code|antigravity|agy|cursor|devenv|pycharm64|idea64)(\.exe)?$/i, desc: 'Code editor / AI IDE workspace (language servers, extensions & active project buffers).', rec: 'Keep running while coding — use Trim RAM or Pause only when away; save files before closing.', badge: 'Keep Active / Trim RAM', color: '#fb923c', jump: 'optCpuMemHitlCard' },
      { match: /^(python|pythonw)(\.exe)?$/i, desc: 'Python runtime (hosts Personal Agentic Fleet server or local automation scripts).', rec: 'Keep AFCC server running; for other idle Python scripts, use Trim RAM or close finished terminals.', badge: 'Keep AFCC / Review Others', color: '#38bdf8', jump: 'optCpuMemHitlCard' },
      { match: /^node(\.exe)?$/i, desc: 'Node.js runtime (powers IDE tooling, local dev servers, or WhatsApp bridge).', rec: 'Keep active bridges/IDE helpers running; stop abandoned dev servers you are no longer using.', badge: 'Keep Active / Stop Idle', color: '#fbbf24', jump: 'optCpuMemHitlCard' },
      { match: /^(msmpeng|nissrv|mpdefendercoreservice|securityhealthservice|windefend)/i, desc: 'Microsoft Defender real-time antivirus & malware protection engine.', rec: 'Keep running (Protected Security Core) — never disable; schedule full scans for overnight hours.', badge: 'Keep (Protected)', color: '#fda4af', jump: 'optCpuMemHitlCard' },
      { match: /^(searchindexer|searchhost|searchprotocolhost|searchfilterhost)/i, desc: 'Windows Search file & email content indexer.', rec: 'Low-Risk Auto-Trim/BelowNormal works safely; or set WSearch service to Manual if you rarely use Windows Search.', badge: 'Trim / Set Manual', color: '#fbbf24', jump: 'optServicesHitlCard' },
      { match: /^sysmain/i, desc: 'Windows SysMain (Superfetch) app preloader.', rec: 'Often uses 150+ MB RAM & heavy CPU on older laptops — safe to test setting SysMain to Manual (1-click rollback).', badge: 'Set Service Manual', color: '#fbbf24', jump: 'optServicesHitlCard' },
      { match: /^(explorer|dwm|sihost|shellexperiencehost|startmenuexperiencehost|ctfmon)/i, desc: 'Core Windows desktop shell, taskbar, window compositor & input manager.', rec: 'Keep running (Core Windows UI) — do not terminate.', badge: 'Keep (Core OS)', color: '#fda4af', jump: 'optCpuMemHitlCard' },
      { match: /^(svchost|services|lsass|csrss|wininit|winlogon|smss|system|registry|memcompression)/i, desc: 'Windows Kernel / Service Host core operating system process.', rec: 'Hard-shielded OS process — optimize individual services inside Windows Services HITL instead of killing svchost.', badge: 'Protected Core', color: '#fda4af', jump: 'optServicesHitlCard' },
      { match: /^(onedrive|dropbox|googledrive|icloud)/i, desc: 'Cloud file synchronization client running continuously at boot.', rec: 'Delay startup by +60s (or disable auto-start if you sync occasionally) to speed up login and reduce background RAM.', badge: 'Delay +60s / Review', color: '#34d399', jump: 'optStartupHitlCard' },
      { match: /^(teams|slack|discord|zoom|skype|whatsapp|telegram|spotify|steam|epicgames)/i, desc: 'Optional desktop chat, media, or gaming app that stays resident in RAM.', rec: 'Disable or Delay (+60s) at Windows Startup and Pause/Close when not actively using it.', badge: 'Disable at Startup / Pause', color: '#34d399', jump: 'optStartupHitlCard' },
      { match: /^(winword|excel|powerpnt|outlook|onenote|officeclicktorun|clicktorunsvc)/i, desc: 'Microsoft 365 / Office application or Click-to-Run runtime.', rec: 'Keep running while editing documents; save & close unused Office windows to reclaim RAM.', badge: 'Keep While Editing', color: '#fb923c', jump: 'optCpuMemHitlCard' },
      { match: /^(adobe|acrobat|acrotray|ccxprocess|cclibrary)/i, desc: 'Adobe Acrobat / Creative Cloud background updater or helper.', rec: 'Safe to Disable at Startup or Trim RAM — Adobe apps still open normally when clicked.', badge: 'Disable Startup / Trim', color: '#34d399', jump: 'optStartupHitlCard' },
      { match: /^(realtek|ravbg|rtkaudio|waves|igfx|nvdisplay|nvcontainer|iastor|synaptics|elan|intel)/i, desc: 'Hardware driver / audio / graphics / storage utility for your laptop.', rec: 'Keep enabled so speakers, display, Wi-Fi, touchpad, and storage drivers work reliably.', badge: 'Keep (Hardware Driver)', color: '#38bdf8', jump: 'optStartupHitlCard' },
      { match: /^(googleupdate|edgeupdate|microsoftedgeupdate|widgets|widgetservice|phoneexperience|yourphone|gamebar)/i, desc: 'Optional background updater, Windows Widgets, Phone Link, or Xbox Game Bar helper.', rec: 'Safe to Trim RAM, Lower Priority, or Disable at Startup/Services for lower idle RAM.', badge: 'Safe to Optimize', color: '#34d399', jump: 'optStartupHitlCard' },
      { match: /^tailscale/i, desc: 'Tailscale encrypted mesh VPN connecting your phone and laptop privately.', rec: 'Keep running if you use mobile/remote access to AFCC.', badge: 'Keep (VPN)', color: '#38bdf8', jump: 'optServicesHitlCard' },
      { match: /^(pwsh|powershell|cmd|windowsterminal|git|conhost)/i, desc: 'Command-line terminal or Git automation shell.', rec: 'Keep active coding terminals; close unused shell windows to reclaim memory.', badge: 'Keep Active / Close Idle', color: '#fb923c', jump: 'optCpuMemHitlCard' },
    ];

    function _describeOptimizerItem(name, opts = {}) {
      const raw = String(name || '').trim();
      for (const entry of _OPT_ITEM_CATALOG) {
        if (entry.match.test(raw)) {
          return {
            description: entry.desc,
            recommendation: entry.rec,
            recBadge: entry.badge,
            recColor: entry.color,
            jumpTarget: entry.jump,
          };
        }
      }
      const ram = Number(opts.ramMb || 0);
      const tier = String(opts.riskTier || '').toLowerCase();
      if (tier === 'very_high' || opts.protected) {
        return {
          description: 'Protected Windows OS, security, or core system component.',
          recommendation: 'Keep running — hard-shielded to prevent system instability.',
          recBadge: 'Keep (Protected)',
          recColor: '#fda4af',
          jumpTarget: 'optCpuMemHitlCard',
        };
      }
      if (opts.kind === 'startup') {
        const recAct = String(opts.recommendedAction || 'review');
        if (recAct === 'disable') {
          return {
            description: 'Non-essential program registered to auto-launch every time you sign into Windows.',
            recommendation: 'Disable at Startup — speeds up boot & frees idle RAM (you can still open it manually anytime).',
            recBadge: 'Disable at Startup',
            recColor: '#34d399',
            jumpTarget: 'optStartupHitlCard',
          };
        }
        if (recAct === 'delay') {
          return {
            description: 'Background app launching immediately during Windows login.',
            recommendation: 'Delay by +60s so your desktop becomes responsive immediately after sign-in.',
            recBadge: 'Delay +60s',
            recColor: '#7dd3fc',
            jumpTarget: 'optStartupHitlCard',
          };
        }
        return {
          description: 'Registered Windows startup entry launched automatically on boot.',
          recommendation: 'Review if needed on every boot — Delay +60s or Disable if rarely used, or click Trust to keep.',
          recBadge: 'Review / Delay +60s',
          recColor: '#fbbf24',
          jumpTarget: 'optStartupHitlCard',
        };
      }
      if (ram >= 300) {
        return {
          description: 'Active desktop or background application currently holding significant RAM.',
          recommendation: 'Click Trim RAM or Lower Priority first (non-destructive), or Pause/Close if you are not actively using it.',
          recBadge: 'Trim RAM / Pause',
          recColor: '#fbbf24',
          jumpTarget: 'optCpuMemHitlCard',
        };
      }
      return {
        description: 'Active Windows user/background application process.',
        recommendation: 'Healthy footprint right now — no action needed unless unused or spiking CPU.',
        recBadge: 'Keep / Monitor',
        recColor: '#38bdf8',
        jumpTarget: 'optCpuMemHitlCard',
      };
    }

    const _OptMasterPlanState = { services: null, power: null, resources: null, startup: null };

    function _renderFleetMasterPlan() {
      const el = document.getElementById('optFleetMasterPlanContainer');
      if (!el) return;
      const steps = [];

      const svc = _OptMasterPlanState.services;
      if (svc && svc.summary) {
        const lowMb = Math.round(svc.summary.low_risk_ram_mb || 0);
        const totalMb = Math.round(svc.summary.reclaimable_ram_mb || 0);
        if (lowMb >= 100 || Number(svc.summary.low_risk_count || 0) > 0) {
          steps.push({
            prio: 'PRIORITY 1 • BIGGEST WIN',
            col: '#34d399',
            title: `Set ${svc.summary.low_risk_count || 0} Low-Risk OEM/Telemetry Services to Manual (Saves ~${lowMb} MB RAM immediately; ~${totalMb} MB with Medium-Risk)`,
            detail: 'Dell TechHub (+12 sub-agents), Dell SupportAssist, DiagTrack, HP Print Scan Doctor & NVIDIA Telemetry consume continuous RAM & CPU on boot. Setting to Manual is 1-click reversible via Rollback Snapshots.',
            btnLabel: '☑️ Review & Approve Low-Risk Services',
            btnOnclick: 'openLowRiskServicesShortcut()',
          });
        }
      }

      const pwr = _OptMasterPlanState.power;
      if (pwr && pwr.verdict && pwr.verdict !== 'POWER_HEALTHY') {
        const ev37 = Number(pwr.firmware_throttling?.event_37_count_24h || 0);
        const bat = pwr.power_source?.battery_pct;
        steps.push({
          prio: 'PRIORITY 2 • HARDWARE SPEED BOTTLENECK',
          col: '#fbbf24',
          title: `Resolve Power / Firmware CPU Throttling (${ev37} Event ID 37 alert(s), Battery Buffer: ${bat ?? '--'}%)`,
          detail: 'Windows firmware is actively capping CPU speed due to AC power delivery / 0% battery buffer. Check/test your OEM AC adapter wattage and verify Balanced vs High Performance power plan.',
          btnLabel: '🔌 Inspect Power & Clocks',
          btnOnclick: "jumpToOptimizerSection('optPowerHealthCard')",
        });
      }

      const res = _OptMasterPlanState.resources;
      if (res && res.summary) {
        const hitlCnt = Number(res.summary.hitl_medium_count || 0) + Number(res.summary.hitl_high_count || 0);
        const lowCnt = Array.isArray(res.low_risk_candidates) ? res.low_risk_candidates.length : 0;
        if (lowCnt > 0 || hitlCnt > 0) {
          steps.push({
            prio: 'PRIORITY 3 • LIVE MEMORY & CPU',
            col: '#38bdf8',
            title: `Auto-Trim ${lowCnt} Low-Risk Helper(s) & Review ${hitlCnt} Heavy Process(es)`,
            detail: 'Non-destructive working-set RAM trimming reclaims inactive pages safely while Medium/High-risk apps wait for your Trim, Pause, or Close approval.',
            btnLabel: '⚡ Auto-Trim Low-Risk Now',
            btnOnclick: 'runLowRiskAutoSweepNow()',
          });
        }
      }

      const st = _OptMasterPlanState.startup;
      if (st && Array.isArray(st.proposals) && st.proposals.length > 0) {
        steps.push({
          prio: 'PRIORITY 4 • FASTER WINDOWS BOOT',
          col: '#d8b4fe',
          title: `Optimize ${st.proposals.length} Windows Startup Proposal(s) (Disable or Delay +60s)`,
          detail: 'Delaying or disabling non-essential boot apps shortens login time and prevents post-boot disk/CPU contention.',
          btnLabel: '🚦 Review Startup Proposals',
          btnOnclick: "jumpToOptimizerSection('optStartupHitlCard')",
        });
      }

      if (steps.length === 0) {
        el.innerHTML = '';
        return;
      }

      el.innerHTML = `
        <div style="padding: 12px 14px; border-radius: 10px; background: linear-gradient(135deg, rgba(16, 185, 129, 0.1), rgba(56, 189, 248, 0.08)); border: 1px solid rgba(56, 189, 248, 0.32);">
          <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 8px;">
            <strong style="font-size: 13px; color: #f8fafc;">🧭 Fleet's Recommended Optimization Plan for Your PC</strong>
            <span class="badge" style="font-size: 10px; background: rgba(16, 185, 129, 0.16); color: #34d399;">Ranked by Highest Speed &amp; RAM Impact</span>
          </div>
          <div style="display: flex; flex-direction: column; gap: 8px;">
            ${steps.map(s => `
              <div style="display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; padding: 9px 11px; border-radius: 8px; background: rgba(15, 23, 42, 0.78); border: 1px solid ${s.col}44;">
                <div style="flex: 1; min-width: 240px;">
                  <span class="badge" style="font-size: 9px; font-weight: 800; background: ${s.col}22; color: ${s.col}; margin-bottom: 3px; display: inline-block;">${_optEsc(s.prio)}</span>
                  <div style="font-size: 12px; font-weight: 700; color: #f8fafc;">${_optEsc(s.title)}</div>
                  <div style="font-size: 11px; color: #cbd5e1; margin-top: 2px;">${_optEsc(s.detail)}</div>
                </div>
                <button type="button" class="btn" style="font-size: 11px; padding: 5px 11px; border-color: ${s.col}66; color: ${s.col}; white-space: nowrap;" onclick="${s.btnOnclick}">${_optEsc(s.btnLabel)}</button>
              </div>
            `).join('')}
          </div>
        </div>
      `;
    }

    function jumpToOptimizerSection(sectionId) {
      const el = document.getElementById(sectionId);
      if (!el) return;
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
      const prevShadow = el.style.boxShadow;
      el.style.transition = 'box-shadow 0.25s ease';
      el.style.boxShadow = '0 0 0 2px rgba(56, 189, 248, 0.85), 0 0 26px rgba(56, 189, 248, 0.28)';
      setTimeout(() => { el.style.boxShadow = prevShadow || ''; }, 1400);
    }

    async function openLowRiskServicesShortcut() {
      jumpToOptimizerSection('optServicesHitlCard');
      if (!_optServicesAuditCache) {
        await fetchServicesHitlAudit(true);
      }
      setServicesFilter('low');
      selectAllLowRiskServices();
    }

    async function fetchStartupHitlAudit(forceRefresh = false) {
      const btn = document.getElementById('btnStartupAuditNow');
      if (btn && forceRefresh) {
        btn.disabled = true;
        btn.textContent = '⏳ Auditing...';
      }
      try {
        const res = await fetch(`/api/optimizer/startup/audit${forceRefresh ? '?refresh=1' : ''}`);
        if (!res.ok) return;
        StartupHitlState.audit = await res.json();
        renderStartupHitlWorkbench();
      } catch (e) {
        console.warn('Startup HITL audit warning:', e);
      } finally {
        if (btn) {
          btn.disabled = false;
          btn.textContent = '🔍 Audit Startup & Boot Now';
        }
      }
    }

    function renderStartupHitlWorkbench() {
      const d = StartupHitlState.audit;
      if (!d) return;
      _OptMasterPlanState.startup = d;
      _renderFleetMasterPlan();
      const sum = d.summary || {};
      const boot = d.boot_telemetry || {};
      const pol = d.policy || {};

      // Badges
      const bootBadge = document.getElementById('optStartupBootBadge');
      if (bootBadge) {
        const bSec = Number(boot.boot_time_sec || 0);
        const delta = Number(boot.boot_delta_sec || 0);
        const deltaTxt = delta !== 0 ? ` (${delta > 0 ? '+' : ''}${delta}s vs avg)` : '';
        const stShortcut = document.getElementById('optShortcutStartupPill');
        if (stShortcut) {
          stShortcut.textContent = bSec > 0 ? `${bSec}s` : `${sum.enabled_count || 0} Apps`;
        }
        bootBadge.textContent = bSec > 0 ? `⏱ Boot: ${bSec}s${deltaTxt}` : `⏱ Boot: ${sum.enabled_count || 0} active apps`;
        bootBadge.style.color = bSec >= (pol.boot_time_alert_sec || 60) ? '#fb7185' : (bSec >= (pol.boot_time_warn_sec || 45) ? '#fbbf24' : '#38bdf8');
      }
      const driftBadge = document.getElementById('optStartupDriftBadge');
      if (driftBadge) {
        const dc = Number(sum.drift_count || 0);
        driftBadge.textContent = dc > 0 ? `⚠️ ${dc} New Drift` : '✓ 0 Drift';
        driftBadge.style.color = dc > 0 ? '#fbbf24' : '#34d399';
      }
      const ramBadge = document.getElementById('optStartupRamBadge');
      if (ramBadge) {
        ramBadge.textContent = `RAM: ${sum.startup_ram_mb || 0} MB (${sum.enabled_count || 0} enabled)`;
      }

      // Sync policy form controls
      const setVal = (id, v) => { const el = document.getElementById(id); if (el && v != null) el.value = String(v); };
      const setChk = (id, v) => { const el = document.getElementById(id); if (el) el.checked = Boolean(v); };
      setVal('optPolBootWarn', pol.boot_time_warn_sec ?? 45);
      setVal('optPolBootAlert', pol.boot_time_alert_sec ?? 60);
      setVal('optPolMaxApps', pol.max_enabled_startup_apps ?? 10);
      setVal('optPolAppRam', pol.app_ram_threshold_mb ?? 200);
      setVal('optPolFrequency', pol.audit_frequency || 'weekly');
      setChk('optPolDetectDrift', pol.detect_drift !== false);
      setChk('optPolNotifyMobile', Boolean(pol.notify_via_mobile));

      // Fired triggers + slow boot culprits
      const trEl = document.getElementById('optStartupTriggersContainer');
      if (trEl) {
        const triggers = Array.isArray(d.triggers_fired) ? d.triggers_fired : [];
        const culprits = Array.isArray(boot.slow_culprits) ? boot.slow_culprits : [];
        if (triggers.length === 0 && culprits.length === 0) {
          trEl.innerHTML = `<div style="padding:9px 12px;border-radius:8px;background:rgba(16,185,129,0.08);border:1px solid rgba(16,185,129,0.28);color:#34d399;font-size:11.5px;">✅ All Windows Startup thresholds are healthy (0 active triggers).</div>`;
        } else {
          const tHtml = triggers.map(t => {
            const col = t.severity === 'ALERT' ? '#fb7185' : (t.severity === 'WARNING' ? '#fbbf24' : '#38bdf8');
            return `<div style="padding:8px 11px;border-radius:8px;background:${col}14;border:1px solid ${col}44;margin-bottom:6px;font-size:11.5px;">
              <strong style="color:${col};">[${_optEsc(t.severity)}] ${_optEsc(t.title)}</strong>
              <div style="color:#cbd5e1;margin-top:2px;">${_optEsc(t.detail)}</div>
            </div>`;
          }).join('');
          const cHtml = culprits.length ? `<div style="padding:8px 11px;border-radius:8px;background:rgba(2,6,23,0.48);border:1px solid rgba(148,163,184,0.18);font-size:11px;color:#cbd5e1;">
            <strong style="color:#fde047;">🐢 Windows Boot Event Log Slow Culprits (Event ID 101+):</strong>
            ${culprits.map(c => `<span class="badge" style="margin-left:6px;background:rgba(251,191,36,0.14);color:#fde047;font-size:10px;">${_optEsc(c.name)} (+${c.delay_sec}s)</span>`).join('')}
          </div>` : '';
          trEl.innerHTML = tHtml + cHtml;
        }
      }

      // HITL Proposals Queue
      const propEl = document.getElementById('optStartupProposalsContainer');
      if (propEl) {
        const props = Array.isArray(d.proposals) ? d.proposals : [];
        if (props.length === 0) {
          propEl.innerHTML = `<div style="padding:10px 12px;border-radius:8px;background:rgba(15,23,42,0.5);border:1px solid rgba(148,163,184,0.16);color:var(--text-muted);font-size:11.5px;">✅ No pending startup optimization proposals right now. You can still manage any individual entry in the full inventory below.</div>`;
        } else {
          propEl.innerHTML = props.map(p => {
            const rCol = p.risk_level === 'safe' ? '#34d399' : (p.risk_level === 'medium' ? '#fbbf24' : '#38bdf8');
            const info = _describeOptimizerItem(p.name || p.executable, { kind: 'startup', ramMb: p.running_ram_mb, recommendedAction: p.recommended_action });
            const recLbl = p.recommended_action === 'disable' ? 'Disable at Startup' : (p.recommended_action === 'delay' ? 'Delay +60s' : info.recBadge);
            return `<div style="padding:10px 12px;border-radius:9px;background:rgba(15,23,42,0.78);border:1px solid ${p.is_new_drift ? 'rgba(251,191,36,0.45)' : 'rgba(148,163,184,0.22)'};margin-bottom:8px;">
              <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;flex-wrap:wrap;">
                <div style="flex:1;min-width:240px;">
                  <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                    <strong style="font-size:12.5px;color:#f8fafc;">${_optEsc(p.name)}</strong>
                    <span class="badge" style="font-size:9.5px;background:${rCol}20;color:${rCol};">${_optEsc(p.risk_level.toUpperCase())}</span>
                    <span class="badge" style="font-size:9.5px;background:rgba(16,185,129,0.16);color:#34d399;">⭐ Rec: ${_optEsc(recLbl)}</span>
                    <span class="badge" style="font-size:9.5px;background:rgba(148,163,184,0.14);color:#cbd5e1;">${_optEsc(p.source_label)}</span>
                    ${p.is_new_drift ? `<span class="badge" style="font-size:9.5px;background:rgba(251,191,36,0.2);color:#fde047;">🆕 NEW DRIFT</span>` : ''}
                    ${p.running_ram_mb > 0 ? `<span style="font-family:monospace;font-size:10.5px;color:#fda4af;">${p.running_ram_mb} MB RAM</span>` : ''}
                  </div>
                  <div style="font-size:11px;color:#94a3b8;margin-top:4px;"><strong style="color:#cbd5e1;">📖 What it does:</strong> ${_optEsc(info.description)}</div>
                  <div style="font-size:11px;color:#34d399;margin-top:2px;"><strong>💡 Recommendation:</strong> ${_optEsc(p.reason || info.recommendation)}</div>
                </div>
                <div style="display:flex;gap:5px;flex-wrap:wrap;">
                  ${p.requires_admin ? `<span class="badge" style="font-size:9.5px;color:#fbbf24;">🔒 Admin Required</span>` : `
                    <button type="button" class="btn" style="font-size:10.5px;padding:3px 9px;border-color:rgba(244,63,94,0.45);color:#fda4af;${p.recommended_action === 'disable' ? 'background:rgba(244,63,94,0.16);font-weight:700;' : ''}" onclick="runStartupHitlAction('${_optEsc(p.item_id)}','disable')">🚫 Disable</button>
                    <button type="button" class="btn" style="font-size:10.5px;padding:3px 9px;border-color:rgba(56,189,248,0.45);color:#7dd3fc;${p.recommended_action === 'delay' ? 'background:rgba(56,189,248,0.16);font-weight:700;' : ''}" onclick="runStartupHitlAction('${_optEsc(p.item_id)}','delay',60)">⏳ Delay +60s</button>
                  `}
                  <button type="button" class="btn" style="font-size:10.5px;padding:3px 9px;border-color:rgba(16,185,129,0.4);color:#34d399;" onclick="runStartupHitlAction('${_optEsc(p.item_id)}','trust')">✅ Keep &amp; Trust</button>
                  <button type="button" class="btn" style="font-size:10.5px;padding:3px 8px;" onclick="runStartupHitlAction('${_optEsc(p.item_id)}','snooze')">⏸ 7d</button>
                </div>
              </div>
            </div>`;
          }).join('');
        }
      }

      renderStartupInventoryTable();

      // Reversible Snapshots
      const snapEl = document.getElementById('optStartupSnapshotsContainer');
      if (snapEl) {
        const snaps = Array.isArray(d.snapshots) ? d.snapshots : [];
        if (snaps.length === 0) {
          snapEl.innerHTML = `<div style="font-size:11px;color:var(--text-muted);">No startup modifications applied yet. Every approved Disable/Delay automatically creates a 1-click rollback snapshot here.</div>`;
        } else {
          snapEl.innerHTML = snaps.slice(0, 8).map(s => `
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;padding:6px 10px;border-radius:7px;background:rgba(2,6,23,0.45);border:1px solid rgba(148,163,184,0.16);margin-bottom:5px;font-size:11px;">
              <span>
                <strong style="color:#f8fafc;">${_optEsc(s.name)}</strong>
                <span style="color:#7dd3fc;margin-left:5px;">${_optEsc(s.action)}${s.delay_seconds ? ' (+' + s.delay_seconds + 's)' : ''}</span>
                <span style="color:#64748b;font-family:monospace;margin-left:6px;">${_optEsc(String(s.at || '').slice(0, 16).replace('T', ' '))}</span>
              </span>
              ${s.rolled_back
                ? `<span class="badge" style="font-size:9.5px;background:rgba(16,185,129,0.14);color:#34d399;">↩️ Rolled Back</span>`
                : `<button type="button" class="btn" style="font-size:10px;padding:2px 8px;border-color:rgba(251,191,36,0.45);color:#fde047;" onclick="rollbackStartupSnapshot('${_optEsc(s.snapshot_id)}')">↩️ Rollback</button>`}
            </div>
          `).join('');
        }
      }
    }

    function filterStartupInventory(f) {
      StartupHitlState.filter = f || 'all';
      document.querySelectorAll('#optStartupFilterBar button[data-st-filter]').forEach(btn => {
        btn.classList.toggle('btn-primary', btn.getAttribute('data-st-filter') === StartupHitlState.filter);
      });
      renderStartupInventoryTable();
    }

    function renderStartupInventoryTable() {
      const el = document.getElementById('optStartupInventoryContainer');
      const d = StartupHitlState.audit;
      if (!el || !d) return;
      const allItems = Array.isArray(d.items) ? d.items : [];
      const f = StartupHitlState.filter;
      const rows = allItems.filter(it => {
        if (f === 'enabled') return Boolean(it.enabled);
        if (f === 'disabled') return !it.enabled;
        if (f === 'protected') return Boolean(it.protected);
        return true;
      });
      if (rows.length === 0) {
        el.innerHTML = `<div style="font-size:11.5px;color:var(--text-muted);padding:8px;">No startup entries in this filter.</div>`;
        return;
      }
      el.innerHTML = `<table style="width:100%;border-collapse:collapse;font-size:11px;">
        <thead>
          <tr style="border-bottom:1px solid rgba(148,163,184,0.22);text-align:left;color:var(--text-muted);font-size:10px;">
            <th style="padding:6px 8px;">Program</th>
            <th style="padding:6px 8px;">Description &amp; Recommendation</th>
            <th style="padding:6px 8px;">Source</th>
            <th style="padding:6px 8px;">Live RAM</th>
            <th style="padding:6px 8px;">State</th>
            <th style="padding:6px 8px;">HITL Controls</th>
          </tr>
        </thead>
        <tbody>
          ${rows.map(it => {
            const stCol = it.protected ? '#38bdf8' : (it.enabled ? '#34d399' : '#94a3b8');
            const stLbl = it.protected ? '🛡️ Protected' : (it.enabled ? '● Enabled' : '○ Disabled');
            const info = _describeOptimizerItem(it.name || it.executable, { kind: 'startup', ramMb: it.running_ram_mb, protected: it.protected, recommendedAction: it.recommended_action });
            let ctrl = '';
            if (it.protected) {
              ctrl = `<span style="color:#64748b;font-size:10px;">Shielded</span>`;
            } else if (it.requires_admin) {
              ctrl = `<button type="button" class="btn" style="font-size:9.5px;padding:2px 7px;" onclick="runOpenStartupSettings()">🔒 Admin UI</button>`;
            } else if (it.enabled) {
              ctrl = `
                <button type="button" class="btn" style="font-size:9.5px;padding:2px 7px;color:#fda4af;border-color:rgba(244,63,94,0.35);" onclick="runStartupHitlAction('${_optEsc(it.id)}','disable')">Disable</button>
                <button type="button" class="btn" style="font-size:9.5px;padding:2px 7px;color:#7dd3fc;border-color:rgba(56,189,248,0.35);" onclick="runStartupHitlAction('${_optEsc(it.id)}','delay',60)">+60s</button>
                ${it.trusted ? '<span style="font-size:9.5px;color:#34d399;margin-left:4px;">✓ Trusted</span>' : `<button type="button" class="btn" style="font-size:9.5px;padding:2px 7px;" onclick="runStartupHitlAction('${_optEsc(it.id)}','trust')">Trust</button>`}
              `;
            } else {
              ctrl = `<button type="button" class="btn" style="font-size:9.5px;padding:2px 7px;color:#34d399;border-color:rgba(16,185,129,0.4);" onclick="runStartupHitlAction('${_optEsc(it.id)}','enable')">Enable</button>`;
            }
            return `<tr style="border-bottom:1px solid rgba(148,163,184,0.1);">
              <td style="padding:6px 8px;vertical-align:top;">
                <strong style="color:#f8fafc;">${_optEsc(it.name)}</strong>
                <div style="font-size:9.5px;color:#64748b;max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${_optEsc(it.command)}">${_optEsc(it.executable || it.command)}</div>
              </td>
              <td style="padding:6px 8px;vertical-align:top;max-width:340px;">
                <div style="color:#cbd5e1;font-size:10.5px;">${_optEsc(info.description)}</div>
                <div style="color:${info.recColor};font-size:10px;margin-top:2px;"><strong>💡 Rec:</strong> ${_optEsc(it.reason || info.recommendation)}</div>
              </td>
              <td style="padding:6px 8px;color:#cbd5e1;white-space:nowrap;vertical-align:top;">${_optEsc(it.source_label)}</td>
              <td style="padding:6px 8px;font-family:monospace;color:${it.running_ram_mb >= 200 ? '#fda4af' : '#cbd5e1'};vertical-align:top;">${it.running_ram_mb > 0 ? it.running_ram_mb + ' MB' : '—'}</td>
              <td style="padding:6px 8px;white-space:nowrap;vertical-align:top;"><span class="badge" style="font-size:9.5px;background:${stCol}1a;color:${stCol};">${stLbl}</span></td>
              <td style="padding:6px 8px;white-space:nowrap;vertical-align:top;">${ctrl}</td>
            </tr>`;
          }).join('')}
        </tbody>
      </table>`;
    }

    async function saveStartupHitlPolicy() {
      const payload = {
        boot_time_warn_sec: Number(document.getElementById('optPolBootWarn')?.value || 45),
        boot_time_alert_sec: Number(document.getElementById('optPolBootAlert')?.value || 60),
        max_enabled_startup_apps: Number(document.getElementById('optPolMaxApps')?.value || 10),
        app_ram_threshold_mb: Number(document.getElementById('optPolAppRam')?.value || 200),
        audit_frequency: String(document.getElementById('optPolFrequency')?.value || 'weekly'),
        detect_drift: Boolean(document.getElementById('optPolDetectDrift')?.checked),
        notify_via_mobile: Boolean(document.getElementById('optPolNotifyMobile')?.checked),
      };
      try {
        const res = await fetch('/api/optimizer/startup/policy', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        showOptimizerToast(data.message || 'Saved startup triggers.', res.ok);
        await fetchStartupHitlAudit(false);
      } catch (e) {
        showOptimizerToast('Failed to save startup policy: ' + e.message, false);
      }
    }

    async function runStartupHitlAction(itemId, action, delaySeconds = 60) {
      try {
        const res = await fetch('/api/optimizer/startup/action', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ item_id: itemId, action, delay_seconds: delaySeconds }),
        });
        const data = await res.json();
        showOptimizerToast(data.message || `Executed ${action}.`, res.ok && data.status === 'ok');
        await fetchStartupHitlAudit(false);
        fetchLogs();
      } catch (e) {
        showOptimizerToast('Startup action error: ' + e.message, false);
      }
    }

    async function rollbackStartupSnapshot(snapshotId) {
      try {
        const res = await fetch('/api/optimizer/startup/rollback', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ snapshot_id: snapshotId }),
        });
        const data = await res.json();
        showOptimizerToast(data.message || 'Rolled back startup snapshot.', res.ok && data.status === 'ok');
        await fetchStartupHitlAudit(false);
        fetchLogs();
      } catch (e) {
        showOptimizerToast('Rollback error: ' + e.message, false);
      }
    }

    // --- 4-Tier Risk-Gated CPU & Memory Process Optimizer ---
    const ResourceHitlState = { audit: null };

    async function fetchResourceHitlAudit() {
      const btn = document.getElementById('btnOptResAuditNow');
      if (btn) { btn.disabled = true; btn.textContent = '⏳ Scanning...'; }
      try {
        const res = await fetch('/api/optimizer/resources/audit');
        if (!res.ok) return;
        ResourceHitlState.audit = await res.json();
        renderResourceHitlWorkbench();
      } catch (e) {
        console.warn('CPU/RAM HITL audit warning:', e);
      } finally {
        if (btn) { btn.disabled = false; btn.textContent = '🔍 Rescan Processes'; }
      }
    }

    function renderResourceHitlWorkbench() {
      const d = ResourceHitlState.audit;
      if (!d) return;
      _OptMasterPlanState.resources = d;
      _renderFleetMasterPlan();
      const vit = d.vitals || {};
      const pol = d.policy || {};
      const sum = d.summary || {};

      const cpuB = document.getElementById('optResCpuBadge');
      if (cpuB) {
        cpuB.textContent = `CPU: ${vit.cpu_pct ?? 0}%`;
        cpuB.style.color = (vit.cpu_pct || 0) >= (pol.cpu_warn_pct || 70) ? '#fb7185' : '#38bdf8';
      }
      const ramB = document.getElementById('optResRamBadge');
      if (ramB) {
        ramB.textContent = `RAM: ${vit.ram_pct ?? 0}% (${vit.ram_used_gb ?? 0}/${vit.ram_total_gb ?? 0} GB)`;
        ramB.style.color = (vit.ram_pct || 0) >= (pol.ram_warn_pct || 75) ? '#fbbf24' : '#34d399';
      }
      const hitlB = document.getElementById('optResHitlCountBadge');
      if (hitlB) {
        const cnt = Number(sum.hitl_medium_count || 0) + Number(sum.hitl_high_count || 0);
        hitlB.textContent = `${cnt} HITL (${sum.hitl_medium_count || 0} Med · ${sum.hitl_high_count || 0} High)`;
        const procShortcut = document.getElementById('optShortcutProcPill');
        if (procShortcut) {
          procShortcut.textContent = cnt > 0 ? `${cnt} HITL` : 'Healthy';
          procShortcut.style.color = cnt > 0 ? '#fde047' : '#34d399';
          procShortcut.style.background = cnt > 0 ? 'rgba(251,191,36,0.2)' : 'rgba(16,185,129,0.2)';
        }
      }
      const pauseB = document.getElementById('optResPausedBadge');
      if (pauseB) {
        const pc = Number(sum.paused_count || 0);
        pauseB.style.display = pc > 0 ? 'inline-block' : 'none';
        pauseB.textContent = `⏸ ${pc} Paused`;
      }

      const setV = (id, v) => { const el = document.getElementById(id); if (el && v != null) el.value = String(v); };
      setV('optResPolRamWarn', pol.ram_warn_pct ?? 75);
      setV('optResPolCpuWarn', pol.cpu_warn_pct ?? 70);
      setV('optResPolAppRam', pol.process_ram_threshold_mb ?? 300);
      const chkAuto = document.getElementById('optResPolAutoLow');
      if (chkAuto) chkAuto.checked = pol.auto_optimize_low_risk !== false;

      // Triggers
      const trEl = document.getElementById('optResTriggersContainer');
      if (trEl) {
        const trs = Array.isArray(d.triggers_fired) ? d.triggers_fired : [];
        trEl.innerHTML = trs.length === 0
          ? `<div style="padding:8px 11px;border-radius:8px;background:rgba(16,185,129,0.08);border:1px solid rgba(16,185,129,0.26);color:#34d399;font-size:11.5px;">✅ System CPU &amp; RAM are currently below warning thresholds. Auto Low-Risk runs completed: <strong>${sum.total_auto_low_risk_runs || 0}</strong> (~${sum.total_ram_trimmed_mb || 0} MB trimmed).</div>`
          : trs.map(t => {
              const col = t.severity === 'ALERT' ? '#fb7185' : '#fbbf24';
              return `<div style="padding:8px 11px;border-radius:8px;background:${col}14;border:1px solid ${col}44;margin-bottom:6px;font-size:11.5px;">
                <strong style="color:${col};">[${_optEsc(t.severity)}] ${_optEsc(t.title)}</strong>
                <div style="color:#cbd5e1;margin-top:2px;">${_optEsc(t.detail)}</div>
              </div>`;
            }).join('');
      }

      // Paused & Throttled Recovery Banner
      const pEl = document.getElementById('optResPausedContainer');
      if (pEl) {
        const paused = Array.isArray(d.paused_processes) ? d.paused_processes : [];
        const throttled = Array.isArray(d.throttled_processes) ? d.throttled_processes : [];
        if (paused.length === 0 && throttled.length === 0) {
          pEl.innerHTML = '';
        } else {
          pEl.innerHTML = `
            <div style="padding:9px 12px;border-radius:8px;background:rgba(244,63,94,0.08);border:1px solid rgba(244,63,94,0.32);font-size:11.5px;">
              <strong style="color:#fda4af;display:block;margin-bottom:6px;">⏸ Active Paused / Throttled Processes (1-Click Restore)</strong>
              <div style="display:flex;gap:8px;flex-wrap:wrap;">
                ${paused.map(p => `
                  <span class="badge" style="background:rgba(15,23,42,0.85);color:#f8fafc;border:1px solid rgba(244,63,94,0.4);padding:4px 8px;display:inline-flex;align-items:center;gap:6px;">
                    ⏸ ${_optEsc(p.name)} (PID ${p.pid})
                    <button type="button" class="btn" style="font-size:10px;padding:1px 7px;color:#34d399;border-color:rgba(16,185,129,0.45);" onclick="runResourceHitlAction(${p.pid},'${_optEsc(p.name)}','resume','medium',0)">▶️ Resume</button>
                  </span>
                `).join('')}
                ${throttled.map(p => `
                  <span class="badge" style="background:rgba(15,23,42,0.85);color:#fde047;border:1px solid rgba(251,191,36,0.35);padding:4px 8px;display:inline-flex;align-items:center;gap:6px;">
                    🐢 ${_optEsc(p.name)} (PID ${p.pid}, BelowNormal)
                    <button type="button" class="btn" style="font-size:10px;padding:1px 7px;color:#7dd3fc;border-color:rgba(56,189,248,0.4);" onclick="runResourceHitlAction(${p.pid},'${_optEsc(p.name)}','restore_priority','medium',0)">↩️ Normal</button>
                  </span>
                `).join('')}
              </div>
            </div>
          `;
        }
      }

      // Medium & High HITL Approval Queue
      const qEl = document.getElementById('optResHitlQueueContainer');
      if (qEl) {
        const items = Array.isArray(d.hitl_proposals) ? d.hitl_proposals : [];
        if (items.length === 0) {
          qEl.innerHTML = `<div style="padding:10px 12px;border-radius:8px;background:rgba(15,23,42,0.5);border:1px solid rgba(148,163,184,0.16);color:var(--text-muted);font-size:11.5px;">✅ No Medium or High risk processes currently exceed your RAM (${pol.process_ram_threshold_mb || 300} MB) or CPU (${pol.process_cpu_sec_threshold || 120}s) thresholds.</div>`;
        } else {
          qEl.innerHTML = items.map(p => {
            const isHigh = p.risk_tier === 'high';
            const rCol = isHigh ? '#fb7185' : '#fbbf24';
            const info = _describeOptimizerItem(p.name, { ramMb: p.ram_mb, riskTier: p.risk_tier, kind: 'process' });
            const recAct = String(p.recommended_action || 'trim_ram');
            return `<div style="padding:10px 12px;border-radius:9px;background:rgba(15,23,42,0.78);border:1px solid ${rCol}44;margin-bottom:8px;">
              <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;flex-wrap:wrap;">
                <div style="flex:1;min-width:240px;">
                  <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                    <span class="badge" style="font-size:9.5px;font-weight:800;background:${rCol}22;color:${rCol};">${_optEsc(p.risk_label)} RISK</span>
                    <strong style="font-size:12.5px;color:#f8fafc;">${_optEsc(p.name)}</strong>
                    <span style="font-family:monospace;font-size:10px;color:#64748b;">PID ${p.pid}</span>
                    <span class="badge" style="font-size:10px;background:rgba(244,63,94,0.14);color:#fda4af;">💾 ${p.ram_mb} MB</span>
                    <span class="badge" style="font-size:10px;background:rgba(56,189,248,0.14);color:#7dd3fc;">⚡ ${p.cpu_sec}s CPU</span>
                    <span class="badge" style="font-size:9.5px;background:${info.recColor}20;color:${info.recColor};">⭐ Rec: ${_optEsc(info.recBadge)}</span>
                    ${!p.responding ? `<span class="badge" style="font-size:9.5px;background:rgba(244,63,94,0.28);color:#fff;">⚠️ Not Responding</span>` : ''}
                  </div>
                  <div style="font-size:11px;color:#94a3b8;margin-top:4px;"><strong style="color:#cbd5e1;">📖 What it does:</strong> ${_optEsc(info.description)}</div>
                  <div style="font-size:11px;color:${info.recColor};margin-top:2px;"><strong>💡 Recommendation:</strong> ${_optEsc(info.recommendation)} <span style="color:#94a3b8;">(${_optEsc(p.reason)})</span></div>
                </div>
                <div style="display:flex;gap:5px;flex-wrap:wrap;">
                  <button type="button" class="btn" style="font-size:10px;padding:3px 8px;color:#34d399;border-color:rgba(16,185,129,0.4);${recAct === 'trim_ram' ? 'background:rgba(16,185,129,0.16);font-weight:700;' : ''}" onclick="runResourceHitlAction(${p.pid},'${_optEscJs(p.name)}','trim_ram','${_optEsc(p.risk_tier)}',${p.ram_mb})">✂️ Trim RAM</button>
                  <button type="button" class="btn" style="font-size:10px;padding:3px 8px;color:#fde047;border-color:rgba(251,191,36,0.4);" onclick="runResourceHitlAction(${p.pid},'${_optEscJs(p.name)}','lower_priority','${_optEsc(p.risk_tier)}',${p.ram_mb})">🐢 Lower Prio</button>
                  ${p.is_paused
                    ? `<button type="button" class="btn" style="font-size:10px;padding:3px 8px;color:#34d399;border-color:rgba(16,185,129,0.5);" onclick="runResourceHitlAction(${p.pid},'${_optEscJs(p.name)}','resume','${_optEsc(p.risk_tier)}',${p.ram_mb})">▶️ Resume</button>`
                    : `<button type="button" class="btn" style="font-size:10px;padding:3px 8px;color:#7dd3fc;border-color:rgba(56,189,248,0.45);${recAct === 'pause' ? 'background:rgba(56,189,248,0.16);font-weight:700;' : ''}" onclick="runResourceHitlAction(${p.pid},'${_optEscJs(p.name)}','pause','${_optEsc(p.risk_tier)}',${p.ram_mb})">⏸ Pause</button>`}
                  <button type="button" class="btn" style="font-size:10px;padding:3px 8px;color:#fda4af;border-color:rgba(244,63,94,0.45);" onclick="runResourceHitlAction(${p.pid},'${_optEscJs(p.name)}','kill','${_optEsc(p.risk_tier)}',${p.ram_mb})">🛑 Kill</button>
                  <button type="button" class="btn" style="font-size:10px;padding:3px 7px;" onclick="runResourceHitlAction(${p.pid},'${_optEscJs(p.name)}','trust','${_optEsc(p.risk_tier)}',${p.ram_mb})">✅ Trust</button>
                </div>
              </div>
            </div>`;
          }).join('');
        }
      }

      // Low-Risk Autonomous Candidates
      const lowEl = document.getElementById('optResLowCandidatesContainer');
      if (lowEl) {
        const lows = Array.isArray(d.low_risk_candidates) ? d.low_risk_candidates : [];
        lowEl.innerHTML = lows.length === 0
          ? `<div style="font-size:11px;color:var(--text-muted);">No low-risk helpers above threshold right now.</div>`
          : lows.map(p => {
              const info = _describeOptimizerItem(p.name, { ramMb: p.ram_mb, riskTier: 'low', kind: 'process' });
              return `
                <div style="padding:6px 0;border-bottom:1px solid rgba(148,163,184,0.1);font-size:11px;">
                  <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
                    <span><strong style="color:#f8fafc;">${_optEsc(p.name)}</strong> <span style="color:#64748b;font-family:monospace;">(${p.ram_mb} MB)</span></span>
                    <span class="badge" style="font-size:9.5px;background:rgba(16,185,129,0.16);color:#34d399;">Auto: ${_optEsc(p.recommended_action)}</span>
                  </div>
                  <div style="font-size:10px;color:#94a3b8;margin-top:2px;">${_optEsc(info.description)}</div>
                </div>
              `;
            }).join('');
      }

      // Very High Shielded Core
      const vhEl = document.getElementById('optResVeryHighContainer');
      if (vhEl) {
        const vhs = Array.isArray(d.very_high_shielded) ? d.very_high_shielded : [];
        vhEl.innerHTML = vhs.length === 0
          ? `<div style="font-size:11px;color:var(--text-muted);">All OS kernel, Defender, driver, and AFCC core PIDs are hard-shielded.</div>`
          : vhs.map(p => {
              const info = _describeOptimizerItem(p.name, { ramMb: p.ram_mb, riskTier: 'very_high', protected: true, kind: 'process' });
              return `
                <div style="padding:6px 0;border-bottom:1px solid rgba(148,163,184,0.1);font-size:11px;">
                  <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
                    <span><strong style="color:#f8fafc;">${_optEsc(p.name)}</strong> <span style="color:#64748b;font-family:monospace;">PID ${p.pid} (${p.ram_mb} MB)</span></span>
                    <span class="badge" style="font-size:9.5px;background:rgba(244,63,94,0.16);color:#fda4af;">🛡️ Keep (Shielded)</span>
                  </div>
                  <div style="font-size:10px;color:#94a3b8;margin-top:2px;">${_optEsc(info.description)}</div>
                </div>
              `;
            }).join('');
      }

      // Action Ledger
      const histEl = document.getElementById('optResHistoryContainer');
      if (histEl) {
        const hist = Array.isArray(d.action_history) ? d.action_history : [];
        histEl.innerHTML = hist.length === 0
          ? `<div style="font-size:11px;color:var(--text-muted);">No process actions recorded yet.</div>`
          : hist.slice(0, 10).map(h => `
              <div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;padding:5px 9px;border-radius:6px;background:rgba(2,6,23,0.42);border:1px solid rgba(148,163,184,0.12);margin-bottom:4px;font-size:10.5px;">
                <span>
                  <span class="badge" style="font-size:9px;background:${h.mode === 'autonomous_low_risk' ? 'rgba(16,185,129,0.16)' : 'rgba(56,189,248,0.16)'};color:${h.mode === 'autonomous_low_risk' ? '#34d399' : '#7dd3fc'};">${h.mode === 'autonomous_low_risk' ? '🤖 Auto Low' : '🤝 Approved'}</span>
                  <strong style="color:#f8fafc;margin-left:4px;">${_optEsc(h.name)}</strong>
                  <span style="color:#cbd5e1;margin-left:4px;">${_optEsc(h.action)} — ${_optEsc(h.detail)}</span>
                </span>
                <span style="color:#64748b;font-family:monospace;">${_optEsc(String(h.at || '').slice(0, 16).replace('T', ' '))}</span>
              </div>
            `).join('');
      }
    }

    async function runLowRiskAutoSweepNow() {
      const btn = document.getElementById('btnOptAutoLowRisk');
      if (btn) { btn.disabled = true; btn.textContent = '⏳ Optimizing Low-Risk...'; }
      try {
        const res = await fetch('/api/optimizer/resources/auto_low_risk', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: '{}',
        });
        const data = await res.json();
        showOptimizerToast(data.message || 'Low-Risk autonomous sweep complete.', res.ok);
        await fetchResourceHitlAudit();
        fetchLogs();
      } catch (e) {
        showOptimizerToast('Low-risk sweep error: ' + e.message, false);
      } finally {
        if (btn) { btn.disabled = false; btn.textContent = '⚡ Auto-Optimize Low-Risk Now'; }
      }
    }

    async function saveResourceHitlPolicy() {
      const payload = {
        ram_warn_pct: Number(document.getElementById('optResPolRamWarn')?.value || 75),
        cpu_warn_pct: Number(document.getElementById('optResPolCpuWarn')?.value || 70),
        process_ram_threshold_mb: Number(document.getElementById('optResPolAppRam')?.value || 300),
        auto_optimize_low_risk: Boolean(document.getElementById('optResPolAutoLow')?.checked),
      };
      try {
        const res = await fetch('/api/optimizer/resources/policy', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        showOptimizerToast(data.message || 'Saved CPU/RAM policy.', res.ok);
        await fetchResourceHitlAudit();
      } catch (e) {
        showOptimizerToast('Policy save error: ' + e.message, false);
      }
    }

    async function runResourceHitlAction(pid, name, action, riskTier, ramMb) {
      if (action === 'kill' && riskTier === 'high') {
        const ok = window.confirm(`⚠️ HIGH RISK: Terminate '${name}' (PID ${pid})?\n\nThis app may contain unsaved work, tabs, or active sessions. Click Cancel if you prefer Trim RAM or Pause instead.`);
        if (!ok) return;
      }
      try {
        const res = await fetch('/api/optimizer/resources/action', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ pid, name, action, risk_tier: riskTier, ram_mb: ramMb }),
        });
        const data = await res.json();
        showOptimizerToast(data.message || `Executed ${action}.`, res.ok && data.status === 'ok');
        await fetchResourceHitlAudit();
        fetchLogs();
      } catch (e) {
        showOptimizerToast('Process action error: ' + e.message, false);
      }
    }

    // --- Power Input, Charger Adequacy & Firmware CPU Throttling Diagnostics ---
    async function fetchPowerDiagnostics(forceRefresh = false) {
      const btn = document.getElementById('btnOptPowerRefresh');
      if (btn && forceRefresh) { btn.disabled = true; btn.textContent = '⏳ Checking...'; }
      try {
        const res = await fetch(`/api/optimizer/power/diagnostics${forceRefresh ? '?refresh=1' : ''}`);
        if (!res.ok) return;
        const d = await res.json();
        renderPowerDiagnosticsCard(d);
      } catch (e) {
        console.warn('Power diagnostics warning:', e);
      } finally {
        if (btn) { btn.disabled = false; btn.textContent = '🔍 Check Power & Clocks'; }
      }
    }

    function renderPowerDiagnosticsCard(d) {
      if (!d) return;
      _OptMasterPlanState.power = d;
      _renderFleetMasterPlan();
      const ps = d.power_source || {};
      const cpu = d.cpu_clock || {};
      const fw = d.firmware_throttling || {};
      const isCrit = d.verdict === 'POWER_THROTTLING_LIKELY_CAUSE';
      const isWarn = d.verdict === 'POWER_CONSTRAINED_WARNING';
      const vCol = isCrit ? '#fb7185' : (isWarn ? '#fbbf24' : '#34d399');

      const badge = document.getElementById('optPowerVerdictBadge');
      if (badge) {
        badge.textContent = isCrit ? '⚠️ Power Throttling Detected' : (isWarn ? '🟡 Power Constrained' : '✅ Power Healthy');
        badge.style.color = vCol;
        badge.style.background = `${vCol}22`;
        badge.style.borderColor = `${vCol}55`;
      }
      const pwrShortcut = document.getElementById('optShortcutPowerPill');
      if (pwrShortcut) {
        pwrShortcut.textContent = isCrit ? '⚠️ Throttle' : (isWarn ? '🟡 Warn' : '✅ OK');
        pwrShortcut.style.color = vCol;
        pwrShortcut.style.background = `${vCol}26`;
      }

      const banner = document.getElementById('optPowerVerdictBanner');
      if (banner) {
        banner.style.borderColor = `${vCol}55`;
        banner.style.background = `${vCol}12`;
        banner.innerHTML = `<strong style="color:${vCol};">${_optEsc(d.verdict_label || '')}</strong>`;
      }

      const grid = document.getElementById('optPowerMetricsGrid');
      if (grid) {
        const chargeTxt = ps.discharging
          ? `Draining -${ps.discharge_rate_w || 0} W`
          : (ps.charging ? `Charging +${ps.charge_rate_w || 0} W (${ps.charge_rate_mw || 0} mW)` : 'Idle / Full');
        const tiles = [
          { lbl: 'AC Power & Charger', val: ps.ac_online ? '🔌 Plugged In (AC)' : '🔋 Unplugged (Battery)', sub: chargeTxt, col: (ps.ac_online && ps.discharging) ? '#fb7185' : (ps.ac_online ? '#34d399' : '#fbbf24') },
          { lbl: 'Battery Buffer', val: ps.has_battery ? `${ps.battery_pct ?? '--'}%` : 'No Battery', sub: `Voltage ${ps.voltage_v || 0} V • ${ps.remaining_mwh || 0} mWh`, col: (ps.has_battery && ps.battery_pct <= 5) ? '#fb7185' : '#38bdf8' },
          { lbl: 'CPU Clock Ratio', val: `${cpu.clock_ratio_pct ?? 100}%`, sub: `${cpu.current_mhz || 0} / ${cpu.max_mhz || 0} MHz (Load ${cpu.load_pct || 0}%)`, col: (cpu.clock_ratio_pct || 100) < 75 ? '#fb7185' : '#34d399' },
          { lbl: 'Firmware Throttle (Ev 37)', val: `${fw.event_37_count_24h || 0} (24h)`, sub: 'Kernel-Processor-Power limits', col: (fw.event_37_count_24h || 0) > 0 ? '#fb7185' : '#34d399' },
          { lbl: 'Active Power Plan', val: ps.active_power_plan || 'Balanced', sub: `Battery Saver: ${ps.battery_saver_on ? 'ON' : 'OFF'}`, col: ps.battery_saver_on ? '#fbbf24' : '#7dd3fc' },
        ];
        grid.innerHTML = tiles.map(t => `
          <div style="padding:10px 12px;border-radius:8px;background:rgba(2,6,23,0.48);border:1px solid rgba(148,163,184,0.16);">
            <div style="font-size:10px;color:var(--text-muted);">${_optEsc(t.lbl)}</div>
            <div style="font-size:16px;font-weight:800;color:${t.col};margin-top:3px;">${_optEsc(t.val)}</div>
            <div style="font-size:10px;color:#94a3b8;margin-top:2px;">${_optEsc(t.sub)}</div>
          </div>
        `).join('');
      }

      const fEl = document.getElementById('optPowerFindingsContainer');
      if (fEl) {
        const findings = Array.isArray(d.findings) ? d.findings : [];
        const recs = Array.isArray(d.recommendations) ? d.recommendations : [];
        const fHtml = findings.map(f => {
          const c = (f.severity === 'CRITICAL' || f.severity === 'ALERT') ? '#fb7185' : '#fbbf24';
          return `<div style="padding:8px 11px;border-radius:8px;background:${c}14;border:1px solid ${c}44;margin-bottom:6px;font-size:11.5px;">
            <strong style="color:${c};">[${_optEsc(f.severity)}] ${_optEsc(f.title)}</strong>
            <div style="color:#cbd5e1;margin-top:2px;">${_optEsc(f.detail)}</div>
          </div>`;
        }).join('');
        const rHtml = recs.length ? `<div style="padding:8px 11px;border-radius:8px;background:rgba(16,185,129,0.08);border:1px solid rgba(16,185,129,0.28);font-size:11.5px;color:#e2e8f0;">
          <strong style="color:#34d399;">🛠️ Recommended Next Steps:</strong>
          <ul style="margin:4px 0 0 18px;padding:0;">${recs.map(r => `<li style="margin-bottom:3px;">${_optEsc(r)}</li>`).join('')}</ul>
        </div>` : '';
        fEl.innerHTML = fHtml + rHtml;
      }
    }

    async function switchWindowsPowerPlan(planKey) {
      try {
        const res = await fetch('/api/optimizer/power/plan', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ plan: planKey }),
        });
        const data = await res.json();
        showOptimizerToast(data.message || `Switched power plan.`, res.ok && data.status === 'ok');
        await fetchPowerDiagnostics(true);
        fetchLogs();
      } catch (e) {
        showOptimizerToast('Power plan switch error: ' + e.message, false);
      }
    }

    // --- Windows Services Monitor & HITL Optimizer ---
    let _optServicesAuditCache = null;
    let _optServicesFilter = 'candidates';
    const _optSelectedServices = new Set();

    async function fetchServicesHitlAudit(forceRefresh = false) {
      const btn = document.getElementById('btnOptSvcRefresh');
      if (btn && forceRefresh) { btn.disabled = true; btn.textContent = '⏳ Scanning...'; }
      try {
        const res = await fetch(`/api/optimizer/services/audit${forceRefresh ? '?refresh=1' : ''}`);
        if (!res.ok) return;
        const d = await res.json();
        _optServicesAuditCache = d;
        // Prune selected names that are no longer candidates or no longer exist
        const liveMap = new Map((d.services || []).map(s => [s.service_name, s]));
        for (const nm of Array.from(_optSelectedServices)) {
          const item = liveMap.get(nm);
          if (!item || item.protected) _optSelectedServices.delete(nm);
        }
        renderServicesHitlDashboard(d);
      } catch (e) {
        console.warn('Services HITL audit warning:', e);
      } finally {
        if (btn) { btn.disabled = false; btn.textContent = '🔄 Scan Services'; }
      }
    }

    function setServicesFilter(filterKey) {
      _optServicesFilter = filterKey || 'candidates';
      const bar = document.getElementById('optSvcFilterPills');
      if (bar) {
        bar.querySelectorAll('button[data-svc-filter]').forEach(b => {
          b.classList.toggle('btn-primary', b.getAttribute('data-svc-filter') === _optServicesFilter);
        });
      }
      renderServicesHitlList();
    }

    function _updateSelectedServicesBadge() {
      const badge = document.getElementById('optSvcSelectedCountBadge');
      if (!badge) return;
      const svcs = (_optServicesAuditCache && Array.isArray(_optServicesAuditCache.services)) ? _optServicesAuditCache.services : [];
      const byName = new Map(svcs.map(s => [s.service_name, s]));
      let ramSum = 0;
      for (const nm of _optSelectedServices) {
        const it = byName.get(nm);
        if (it && it.state === 'Running') ramSum += Number(it.ram_mb || 0);
      }
      badge.textContent = `${_optSelectedServices.size} selected (~${Math.round(ramSum)} MB)`;
    }

    function toggleServiceSelection(serviceName, checked) {
      if (checked) _optSelectedServices.add(serviceName);
      else _optSelectedServices.delete(serviceName);
      _updateSelectedServicesBadge();
    }

    function selectAllLowRiskServices() {
      if (!_optServicesAuditCache) return;
      const cands = Array.isArray(_optServicesAuditCache.candidates) ? _optServicesAuditCache.candidates : [];
      cands.filter(c => c.risk_tier === 'low' && !c.protected).forEach(c => _optSelectedServices.add(c.service_name));
      _updateSelectedServicesBadge();
      renderServicesHitlList();
      showOptimizerToast(`Selected ${_optSelectedServices.size} Low-Risk bloatware/telemetry service(s). Click 'Approve → Set Manual' to apply with 1 UAC prompt.`, true);
    }

    function clearSelectedServices() {
      _optSelectedServices.clear();
      _updateSelectedServicesBadge();
      renderServicesHitlList();
    }

    function renderServicesHitlDashboard(d) {
      if (!d) return;
      _OptMasterPlanState.services = d;
      _renderFleetMasterPlan();
      const sum = d.summary || {};

      const badge = document.getElementById('optSvcSummaryBadge');
      if (badge) {
        badge.textContent = `${sum.running_candidate_count || 0} Running Candidates • ~${Math.round(sum.reclaimable_ram_mb || 0)} MB Reclaimable (${d.scan_ms || 0}ms)`;
        const hot = Number(sum.reclaimable_ram_mb || 0) >= 400;
        badge.style.color = hot ? '#fb7185' : '#38bdf8';
        badge.style.background = hot ? 'rgba(244,63,94,0.16)' : 'rgba(56,189,248,0.16)';
        badge.style.borderColor = hot ? 'rgba(244,63,94,0.42)' : 'rgba(56,189,248,0.35)';
      }
      const svcShortcut = document.getElementById('optShortcutSvcPill');
      if (svcShortcut) {
        const mb = Math.round(sum.reclaimable_ram_mb || 0);
        svcShortcut.textContent = mb >= 1000 ? `~${(mb / 1024).toFixed(1)} GB` : `~${mb} MB`;
        const hot = mb >= 400;
        svcShortcut.style.color = hot ? '#fda4af' : '#34d399';
        svcShortcut.style.background = hot ? 'rgba(244,63,94,0.22)' : 'rgba(16,185,129,0.2)';
      }

      const uacBadge = document.getElementById('optSvcUacBadge');
      if (uacBadge) {
        uacBadge.textContent = d.is_admin ? '⚡ Elevated Admin Mode' : '🔒 Standard User (1-Click UAC Approval)';
      }
      const uacBanner = document.getElementById('optSvcUacBanner');
      if (uacBanner && d.uac_note) {
        uacBanner.textContent = d.uac_note + ' Services are NEVER disabled automatically — every change creates an encrypted 1-Click Rollback snapshot.';
      }

      const kpiGrid = document.getElementById('optSvcKpiGrid');
      if (kpiGrid) {
        const tiles = [
          { lbl: 'Running Services', val: `${sum.running_services || 0} / ${sum.total_services || 0}`, sub: `Scanned in ${d.scan_ms || 0} ms`, col: '#7dd3fc' },
          { lbl: 'Low-Risk Safe Bloat', val: `${Math.round(sum.low_risk_ram_mb || 0)} MB`, sub: `${sum.low_risk_count || 0} OEM/telemetry service(s)`, col: '#34d399' },
          { lbl: 'Medium-Risk Optional', val: `${Math.round(sum.medium_risk_ram_mb || 0)} MB`, sub: `${sum.medium_risk_count || 0} feature service(s)`, col: '#fbbf24' },
          { lbl: 'Est. Reclaimable RAM', val: `${Math.round(sum.reclaimable_ram_mb || 0)} MB`, sub: 'Includes child sub-agent trees', col: Number(sum.reclaimable_ram_mb || 0) >= 350 ? '#fb7185' : '#38bdf8' },
          { lbl: 'Core OS Shielded', val: `${sum.protected_count || 0}`, sub: 'Hard-blocked from disable', col: '#fda4af' },
        ];
        kpiGrid.innerHTML = tiles.map(t => `
          <div style="padding:10px 12px;border-radius:8px;background:rgba(2,6,23,0.48);border:1px solid rgba(148,163,184,0.16);">
            <div style="font-size:10px;color:var(--text-muted);">${_optEsc(t.lbl)}</div>
            <div style="font-size:16px;font-weight:800;color:${t.col};margin-top:3px;">${_optEsc(t.val)}</div>
            <div style="font-size:10px;color:#94a3b8;margin-top:2px;">${_optEsc(t.sub)}</div>
          </div>
        `).join('');
      }

      const trEl = document.getElementById('optSvcTriggersContainer');
      if (trEl) {
        const trs = Array.isArray(d.triggers_fired) ? d.triggers_fired : [];
        trEl.innerHTML = trs.length === 0
          ? `<div style="padding:8px 11px;border-radius:8px;background:rgba(16,185,129,0.08);border:1px solid rgba(16,185,129,0.26);color:#34d399;font-size:11.5px;">✅ Background service bloat is currently below your warning threshold (${d.policy?.bloat_ram_warn_mb || 200} MB).</div>`
          : trs.map(t => {
              const col = t.severity === 'ALERT' ? '#fb7185' : '#fbbf24';
              return `<div style="padding:9px 12px;border-radius:8px;background:${col}14;border:1px solid ${col}44;margin-bottom:6px;font-size:11.5px;">
                <strong style="color:${col};">[${_optEsc(t.severity)}] ${_optEsc(t.title)}</strong>
                <div style="color:#cbd5e1;margin-top:2px;">${_optEsc(t.detail)}</div>
              </div>`;
            }).join('');
      }

      _updateSelectedServicesBadge();
      renderServicesHitlList();
      renderServicesRollbackSnapshots(d.snapshots || []);
    }

    function renderServicesHitlList() {
      const container = document.getElementById('optSvcListContainer');
      if (!container || !_optServicesAuditCache) return;
      const allSvcs = Array.isArray(_optServicesAuditCache.services) ? _optServicesAuditCache.services : [];
      const query = String(document.getElementById('optSvcSearchInput')?.value || '').trim().toLowerCase();

      let items = allSvcs;
      if (_optServicesFilter === 'candidates') {
        items = allSvcs.filter(s => s.is_candidate);
      } else if (_optServicesFilter === 'running') {
        items = allSvcs.filter(s => s.state === 'Running');
      } else {
        items = allSvcs.filter(s => s.risk_tier === _optServicesFilter);
      }
      if (query) {
        items = items.filter(s =>
          String(s.display_name || '').toLowerCase().includes(query)
          || String(s.service_name || '').toLowerCase().includes(query)
          || String(s.category || '').toLowerCase().includes(query)
          || String(s.reason || '').toLowerCase().includes(query)
        );
      }

      if (items.length === 0) {
        container.innerHTML = `<div style="padding:12px;border-radius:8px;background:rgba(15,23,42,0.55);border:1px solid rgba(148,163,184,0.16);color:var(--text-muted);font-size:11.5px;">No services match the current filter.</div>`;
        return;
      }

      const tierColors = { low: '#34d399', medium: '#fbbf24', high: '#fb923c', very_high: '#fb7185' };
      container.innerHTML = items.slice(0, 80).map(s => {
        const col = tierColors[s.risk_tier] || '#94a3b8';
        const checked = _optSelectedServices.has(s.service_name) ? 'checked' : '';
        const safeNameAttr = _optEsc(s.service_name);
        const safeDispAttr = _optEsc(s.display_name);
        const safeNameJs = _optEscJs(s.service_name);
        const safeDispJs = _optEscJs(s.display_name);
        const childBadge = Number(s.child_process_count || 0) > 0
          ? `<span class="badge" style="font-size:9.5px;background:rgba(244,63,94,0.16);color:#fda4af;">+${s.child_process_count} child sub-processes</span>`
          : '';
        const sharedBadge = s.is_shared_svchost
          ? `<span class="badge" style="font-size:9.5px;background:rgba(148,163,184,0.18);color:#cbd5e1;">shared svchost ÷${s.shared_host_count}</span>`
          : '';
        const depBadge = (Array.isArray(s.running_dependents) && s.running_dependents.length > 0)
          ? `<span class="badge" style="font-size:9.5px;background:rgba(251,191,36,0.16);color:#fde047;">⚠️ Dependents: ${_optEsc(s.running_dependents.slice(0, 3).join(', '))}</span>`
          : '';
        const stateCol = s.state === 'Running' ? '#34d399' : '#94a3b8';

        const recAct = String(s.recommended_action || 'keep');
        const recLabels = { set_manual: '⭐ Rec: Set Manual', disable: '⭐ Rec: Disable', review: '🔍 Rec: Review', keep: '✅ Rec: Keep Running' };
        const recColors = { set_manual: '#34d399', disable: '#34d399', review: '#fbbf24', keep: '#7dd3fc' };
        const recBadgeTxt = s.protected ? '🛡️ Rec: Keep (Protected)' : (recLabels[recAct] || '✅ Rec: Keep');
        const recBadgeCol = s.protected ? '#fda4af' : (recColors[recAct] || '#7dd3fc');
        const whatDesc = s.description || s.reason || 'Windows background service.';
        const recDetail = s.recommendation || s.reason || '';

        const actionBtns = s.protected
          ? `<span class="badge" style="font-size:10px;background:rgba(244,63,94,0.18);color:#fda4af;">🛡️ Hard-Shielded Core</span>`
          : `
            <button type="button" class="btn" style="font-size:10px;padding:3px 8px;color:#34d399;border-color:rgba(16,185,129,0.5);${recAct === 'set_manual' ? 'background:rgba(16,185,129,0.18);font-weight:700;' : ''}" onclick="runSingleServiceHitlAction('${safeNameJs}','${safeDispJs}','set_manual','${_optEsc(s.risk_tier)}')">🛠️ Manual</button>
            <button type="button" class="btn" style="font-size:10px;padding:3px 8px;color:#fda4af;border-color:rgba(244,63,94,0.45);${recAct === 'disable' ? 'background:rgba(244,63,94,0.16);font-weight:700;' : ''}" onclick="runSingleServiceHitlAction('${safeNameJs}','${safeDispJs}','disable','${_optEsc(s.risk_tier)}')">🚫 Disable</button>
            ${s.state === 'Running' ? `<button type="button" class="btn" style="font-size:10px;padding:3px 7px;color:#7dd3fc;border-color:rgba(56,189,248,0.4);" onclick="runSingleServiceHitlAction('${safeNameJs}','${safeDispJs}','stop_only','${_optEsc(s.risk_tier)}')">⏹ Stop</button>` : ''}
            <button type="button" class="btn" style="font-size:10px;padding:3px 7px;" onclick="runSingleServiceHitlAction('${safeNameJs}','${safeDispJs}','trust','${_optEsc(s.risk_tier)}')">✅ Keep</button>
            <button type="button" class="btn" style="font-size:10px;padding:3px 7px;" onclick="runSingleServiceHitlAction('${safeNameJs}','${safeDispJs}','snooze','${_optEsc(s.risk_tier)}')">💤 7d</button>
          `;

        return `<div style="padding:10px 12px;border-radius:9px;background:rgba(15,23,42,0.78);border:1px solid ${col}38;margin-bottom:8px;">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;flex-wrap:wrap;">
            <div style="display:flex;align-items:flex-start;gap:9px;flex:1;min-width:250px;">
              ${s.protected ? '' : `<input type="checkbox" ${checked} onchange="toggleServiceSelection('${safeNameJs}', this.checked)" style="margin-top:3px;cursor:pointer;">`}
              <div>
                <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                  <span class="badge" style="font-size:9.5px;font-weight:800;background:${col}22;color:${col};">${_optEsc(s.risk_label)}</span>
                  <strong style="font-size:12.5px;color:#f8fafc;">${safeDispAttr}</strong>
                  <span style="font-family:monospace;font-size:10px;color:#64748b;">${safeNameAttr}</span>
                  <span class="badge" style="font-size:9.5px;background:rgba(15,23,42,0.9);color:${stateCol};border:1px solid ${stateCol}44;">● ${_optEsc(s.state)} • ${_optEsc(s.start_mode)}</span>
                  <span class="badge" style="font-size:9.5px;background:${recBadgeCol}20;color:${recBadgeCol};border:1px solid ${recBadgeCol}44;">${_optEsc(recBadgeTxt)}</span>
                  ${Number(s.ram_mb || 0) > 0 ? `<span class="badge" style="font-size:10px;background:rgba(244,63,94,0.16);color:#fda4af;">💾 ${s.ram_mb} MB</span>` : ''}
                  ${Number(s.cpu_sec || 0) > 0 ? `<span class="badge" style="font-size:10px;background:rgba(56,189,248,0.14);color:#7dd3fc;">⚡ ${s.cpu_sec}s CPU</span>` : ''}
                  ${childBadge}
                  ${sharedBadge}
                  ${depBadge}
                </div>
                <div style="font-size:11px;color:#94a3b8;margin-top:5px;line-height:1.4;"><strong style="color:#cbd5e1;">📖 What it does:</strong> ${_optEsc(whatDesc)}</div>
                <div style="font-size:11px;color:${recBadgeCol};margin-top:2px;line-height:1.4;"><strong>💡 Recommendation:</strong> ${_optEsc(recDetail)}</div>
              </div>
            </div>
            <div style="display:flex;gap:5px;flex-wrap:wrap;align-items:center;">
              ${actionBtns}
            </div>
          </div>
        </div>`;
      }).join('');
    }

    function renderServicesRollbackSnapshots(snaps) {
      const el = document.getElementById('optSvcSnapshotsContainer');
      if (!el) return;
      if (!Array.isArray(snaps) || snaps.length === 0) {
        el.innerHTML = `<div style="font-size:11px;color:var(--text-muted);">No service modifications yet. Every approved change automatically saves a 1-Click Rollback snapshot here.</div>`;
        return;
      }
      el.innerHTML = snaps.slice(0, 10).map(sn => {
        const names = (sn.items || []).map(i => i.display_name || i.service_name).slice(0, 4).join(', ');
        const extra = (sn.items || []).length > 4 ? ` +${sn.items.length - 4} more` : '';
        return `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;padding:6px 10px;border-radius:7px;background:rgba(2,6,23,0.48);border:1px solid rgba(148,163,184,0.16);margin-bottom:5px;font-size:11px;">
          <span>
            <span class="badge" style="font-size:9.5px;background:rgba(56,189,248,0.16);color:#7dd3fc;">${_optEsc(sn.action)}</span>
            <strong style="color:#f8fafc;margin-left:5px;">${_optEsc(names)}${_optEsc(extra)}</strong>
            <span style="color:#94a3b8;margin-left:5px;">(~${Math.round(sn.estimated_ram_saved_mb || 0)} MB)</span>
            <span style="color:#64748b;font-family:monospace;margin-left:6px;">${_optEsc(String(sn.created_at || '').slice(0, 16).replace('T', ' '))}</span>
          </span>
          ${sn.rolled_back
            ? `<span class="badge" style="font-size:9.5px;background:rgba(16,185,129,0.14);color:#34d399;">✅ Restored</span>`
            : `<button type="button" class="btn" style="font-size:10px;padding:2px 9px;color:#fde047;border-color:rgba(251,191,36,0.45);" onclick="rollbackServiceSnapshot('${_optEsc(sn.snapshot_id)}')">↩️ 1-Click Restore</button>`}
        </div>`;
      }).join('');
    }

    async function runSingleServiceHitlAction(serviceName, displayName, action, riskTier) {
      if ((action === 'disable' || action === 'set_manual' || action === 'stop_only') && riskTier === 'high') {
        const ok = window.confirm(`⚠️ HIGH RISK SERVICE: '${displayName}' (${serviceName})\n\nAre you sure you want to apply '${action}'? This may turn off a hardware driver, audio, Bluetooth, or Windows feature (reversible via 1-Click Rollback).`);
        if (!ok) return;
      } else if (action === 'disable') {
        const ok = window.confirm(`Disable Windows service '${displayName}' (${serviceName})?\n\nTip: 'Set Manual' is safer because apps can still start it on demand. Continue with Disable?`);
        if (!ok) return;
      }
      await _submitServiceHitlPayload({ service_names: [serviceName], action, dry_run: false });
    }

    async function runBatchServiceHitlAction(action, dryRun) {
      const names = Array.from(_optSelectedServices);
      if (names.length === 0) {
        showOptimizerToast('Select at least one service first (or click "☑️ Select Low-Risk").', false);
        return;
      }
      if (!dryRun) {
        const verb = action === 'disable' ? 'STOP & DISABLE' : 'STOP & SET TO MANUAL';
        const ok = window.confirm(`Approve ${verb} for ${names.length} Windows service(s)?\n\n${names.slice(0, 10).join('\n')}${names.length > 10 ? `\n... +${names.length - 10} more` : ''}\n\nWindows will ask for ONE Administrator (UAC) confirmation, and AFCC will save a 1-Click Rollback snapshot.`);
        if (!ok) return;
      }
      await _submitServiceHitlPayload({ service_names: names, action, dry_run: Boolean(dryRun) });
    }

    async function _submitServiceHitlPayload(payload) {
      const dryBox = document.getElementById('optSvcDryRunBox');
      try {
        const res = await fetch('/api/optimizer/services/action', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (payload.dry_run && dryBox) {
          dryBox.style.display = 'block';
          const cmds = Array.isArray(data.commands) ? data.commands : [];
          dryBox.innerHTML = `
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
              <strong style="color:#7dd3fc;">👁️ Dry-Run Preview (${cmds.length} command(s) — zero changes applied)</strong>
              <button type="button" class="btn" style="font-size:10px;padding:1px 7px;" onclick="document.getElementById('optSvcDryRunBox').style.display='none'">Close</button>
            </div>
            <pre style="margin:0;white-space:pre-wrap;color:#e2e8f0;font-family:monospace;font-size:10.5px;">${_optEsc(cmds.join('\n'))}</pre>
          `;
        } else if (dryBox) {
          dryBox.style.display = 'none';
        }
        showOptimizerToast(data.message || 'Service action completed.', res.ok && data.status === 'ok');
        if (!payload.dry_run && res.ok && data.status === 'ok') {
          _optSelectedServices.clear();
          await fetchServicesHitlAudit(true);
          fetchLogs();
        }
      } catch (e) {
        showOptimizerToast('Service action error: ' + e.message, false);
      }
    }

    async function rollbackServiceSnapshot(snapshotId) {
      const ok = window.confirm('Restore all services in this snapshot back to their exact original Startup Type and Running state?\n\n(Triggers ONE Windows UAC prompt if AFCC is not elevated.)');
      if (!ok) return;
      try {
        const res = await fetch('/api/optimizer/services/rollback', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ snapshot_id: snapshotId }),
        });
        const data = await res.json();
        showOptimizerToast(data.message || 'Snapshot restored.', res.ok && data.status === 'ok');
        await fetchServicesHitlAudit(true);
        fetchLogs();
      } catch (e) {
        showOptimizerToast('Rollback error: ' + e.message, false);
      }
    }

    // --- Health & Wellness Engine ---

window.fetchOptimizerDiagnostics = fetchOptimizerDiagnostics;
window.fetchStartupHitlAudit = fetchStartupHitlAudit;
window.filterStartupInventory = filterStartupInventory;
window.saveStartupHitlPolicy = saveStartupHitlPolicy;
window.runStartupHitlAction = runStartupHitlAction;
window.rollbackStartupSnapshot = rollbackStartupSnapshot;
window.fetchResourceHitlAudit = fetchResourceHitlAudit;
window.runLowRiskAutoSweepNow = runLowRiskAutoSweepNow;
window.saveResourceHitlPolicy = saveResourceHitlPolicy;
window.runResourceHitlAction = runResourceHitlAction;
window.fetchPowerDiagnostics = fetchPowerDiagnostics;
window.switchWindowsPowerPlan = switchWindowsPowerPlan;
window.fetchServicesHitlAudit = fetchServicesHitlAudit;
window.setServicesFilter = setServicesFilter;
window.toggleServiceSelection = toggleServiceSelection;
window.selectAllLowRiskServices = selectAllLowRiskServices;
window.clearSelectedServices = clearSelectedServices;
window.renderServicesHitlList = renderServicesHitlList;
window.runSingleServiceHitlAction = runSingleServiceHitlAction;
window.runBatchServiceHitlAction = runBatchServiceHitlAction;
window.rollbackServiceSnapshot = rollbackServiceSnapshot;
window.jumpToOptimizerSection = jumpToOptimizerSection;
window.openLowRiskServicesShortcut = openLowRiskServicesShortcut;
window.renderOptimizerUpgrades = renderOptimizerUpgrades;
window.scanOptimizerUpgradesNow = scanOptimizerUpgradesNow;
window.runAutoUpgradeNow = runAutoUpgradeNow;
window.toggleUpgradePolicySetting = toggleUpgradePolicySetting;
window.renderOptimizerRecommendations = renderOptimizerRecommendations;
window.renderOptimizerProcesses = renderOptimizerProcesses;
window.showOptimizerToast = showOptimizerToast;
window.triggerOptimizerAction = triggerOptimizerAction;
window.runCleanTemp = runCleanTemp;
window.runFlushDns = runFlushDns;
window.runPurgeDevCaches = runPurgeDevCaches;
window.runOptimizeRam = runOptimizeRam;
window.runOpenStartupSettings = runOpenStartupSettings;
window.runCompleteOptimization = runCompleteOptimization;
