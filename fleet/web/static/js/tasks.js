// --- Daily, Monthly & Yearly Unified Cross-Agent Tasks Engine (100% Local-Only Storage) ---
    window._cachedTasksList = [];
    window._activeTaskFilter = 'ALL';
    window._activeTaskAgentFilter = 'ALL';
    window._editingTaskId = '';
    window._editingTaskDrafts = {};
    window._notesTaskId = '';
    window._notesTaskDrafts = {};
    window._maskSensitiveTaskData = localStorage.getItem('afcc_mask_sensitive_tasks') !== 'false';

    function isTaskEditingActive() {
      if (window._editingTaskId || window._notesTaskId) return true;
      const list = document.getElementById('taskList');
      const active = document.activeElement;
      if (list && active && typeof list.contains === 'function' && list.contains(active)) {
        const tag = (active.tagName || '').toUpperCase();
        if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') {
          return true;
        }
      }
      return false;
    }

    function captureEditTaskDraft(taskDomKey) {
      const key = String(taskDomKey || window._editingTaskId || '');
      if (!key) return;
      const titleEl = document.getElementById(`editTaskTitle_${key}`);
      const dueEl = document.getElementById(`editTaskDue_${key}`);
      const prioEl = document.getElementById(`editTaskPrio_${key}`);
      const srcEl = document.getElementById(`editTaskSource_${key}`);
      const descEl = document.getElementById(`editTaskDesc_${key}`);
      const notesEl = document.getElementById(`editTaskNotes_${key}`);
      if (!titleEl && !dueEl && !prioEl && !srcEl && !descEl && !notesEl) return;
      window._editingTaskDrafts = window._editingTaskDrafts || {};
      const prev = window._editingTaskDrafts[key] || {};
      window._editingTaskDrafts[key] = {
        title: titleEl ? titleEl.value : (prev.title !== undefined ? prev.title : ''),
        due_date: dueEl ? dueEl.value : (prev.due_date !== undefined ? prev.due_date : ''),
        priority: prioEl ? prioEl.value : (prev.priority || 'P2'),
        source: srcEl ? srcEl.value : (prev.source || 'Monthly'),
        description: descEl ? descEl.value : (prev.description !== undefined ? prev.description : ''),
        notes: notesEl ? notesEl.value : (prev.notes !== undefined ? prev.notes : '')
      };
    }

    function captureTaskNotesDraft(taskDomKey) {
      const key = String(taskDomKey || window._notesTaskId || '');
      if (!key) return;
      const notesEl = document.getElementById(`quickTaskNotes_${key}`);
      if (!notesEl) return;
      window._notesTaskDrafts = window._notesTaskDrafts || {};
      window._notesTaskDrafts[key] = notesEl.value;
    }

    function maskSensitiveTaskText(text) {
      if (!text || !window._maskSensitiveTaskData) return text;
      let masked = String(text);
      // Mask alphanumeric account/loan/IFSC identifiers (e.g. ABCD0123456, LOAN00012345, 1234-5678-901)
      masked = masked.replace(/\b([A-Z]{4,6}[0-9]{5,12})\b/g, (m) => m.slice(0, 2) + '••••••' + m.slice(-3));
      masked = masked.replace(/\b(\d{4}-\d{4}-\d{3,4})\b/g, (m) => '••••-••••-' + m.slice(-3));
      // Mask long numeric account / consumer numbers (8 to 16 digits)
      masked = masked.replace(/\b(\d{8,16})\b/g, (m) => '••••••••' + m.slice(-4));
      // Mask 4-digit account suffixes after "ending in" or "A/c"
      masked = masked.replace(/(ending in\s+|A\/c\s+)(\d{4})\b/gi, '$1••' + '$2'.slice(-2));
      return masked;
    }

    function formatTaskDescriptionHtml(rawDesc) {
      const masked = maskSensitiveTaskText(rawDesc || 'No description provided');
      const escaped = escapeHtml(masked);
      // Safely convert https:// URLs into clickable links and newlines into <br>
      const withLinks = escaped.replace(
        /(https?:\/\/[^\s<]+)/g,
        '<a href="$1" target="_blank" rel="noopener noreferrer" style="color: var(--accent-cyan); text-decoration: underline; word-break: break-all;">$1</a>'
      );
      return withLinks.replace(/\n/g, '<br>');
    }

    function updateTaskMaskButtonUI() {
      const btn = document.getElementById('btnToggleTaskMask');
      if (!btn) return;
      if (window._maskSensitiveTaskData) {
        btn.innerHTML = '🙈 Mask IDs: On';
        btn.style.background = 'rgba(16, 185, 129, 0.16)';
        btn.style.borderColor = 'rgba(16, 185, 129, 0.45)';
        btn.style.color = '#34d399';
      } else {
        btn.innerHTML = '👁️ Mask IDs: Off';
        btn.style.background = 'transparent';
        btn.style.borderColor = 'rgba(56, 189, 248, 0.35)';
        btn.style.color = 'var(--accent-cyan)';
      }
    }

    function toggleTaskSensitiveMask() {
      window._maskSensitiveTaskData = !window._maskSensitiveTaskData;
      localStorage.setItem('afcc_mask_sensitive_tasks', window._maskSensitiveTaskData ? 'true' : 'false');
      updateTaskMaskButtonUI();
      renderTasksList();
    }

    function filterTasksBySource(filterMode) {
      window._activeTaskFilter = filterMode || 'ALL';
      const bar = document.getElementById('taskFilterBar');
      if (bar) {
        bar.querySelectorAll('.filter-btn').forEach(btn => {
          btn.classList.toggle('active', btn.getAttribute('data-task-filter') === window._activeTaskFilter);
        });
      }
      renderTasksList();
    }

    function filterTasksByAgent(agentId) {
      window._activeTaskAgentFilter = agentId || 'ALL';
      renderTasksList();
    }

    function _getTaskCadence(t) {
      if (t.cadence) return String(t.cadence);
      const s = String(t.source || '').toLowerCase();
      if (s === 'monthly') return 'Monthly';
      if (s === 'yearly') return 'Yearly';
      return 'Daily';
    }

    const _MONTH_SHORT = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    const _MONTH_FULL = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

    function _formatIsoDateParts(isoStr) {
      if (!isoStr) return null;
      const d = new Date(isoStr);
      if (isNaN(d.getTime())) return null;
      const day = String(d.getDate()).padStart(2, '0');
      const mShort = _MONTH_SHORT[d.getMonth()];
      const mFull = _MONTH_FULL[d.getMonth()];
      const year = d.getFullYear();
      return {
        day,
        monthShort: mShort,
        monthFull: mFull,
        year,
        formattedDate: `${day} ${mShort} ${year}`,
        formattedMonthYear: `${mFull} ${year}`,
        shortMonthYear: `${mShort} ${year}`
      };
    }

    function _getCurrentCycleParts() {
      const now = new Date();
      const year = now.getFullYear();
      const monthIdx = now.getMonth();
      const lastDay = new Date(year, monthIdx + 1, 0).getDate();
      const mShort = _MONTH_SHORT[monthIdx];
      const mFull = _MONTH_FULL[monthIdx];
      return {
        year,
        nextYearShort: String((year + 1) % 100).padStart(2, '0'),
        nextYearFull: year + 1,
        monthShort: mShort,
        monthFull: mFull,
        shortMonthYear: `${mShort} ${year}`,
        fullMonthYear: `${mFull} ${year}`,
        endOfMonthDate: `${lastDay} ${mShort} ${year}`
      };
    }

    function _formatCycleKeyLabel(cycleKey) {
      const ck = String(cycleKey || '').trim();
      const m = ck.match(/^(\d{4})-(\d{2})$/);
      if (m) {
        const y = parseInt(m[1], 10);
        const mi = parseInt(m[2], 10) - 1;
        if (mi >= 0 && mi < 12) return `${_MONTH_SHORT[mi]} ${y}`;
      }
      return ck;
    }

    function _buildRecurringHistoryMeta(t) {
      const lastCycle = t && t.last_completed_cycle ? String(t.last_completed_cycle).trim() : '';
      const lastAtParts = t && t.last_completed_at ? _formatIsoDateParts(t.last_completed_at) : null;
      const recent = Array.isArray(t && t.recent_completed_cycles) ? t.recent_completed_cycles : [];
      if (!lastCycle) {
        return { historyLabel: '', historyTooltip: '' };
      }
      const cycleLbl = _formatCycleKeyLabel(lastCycle);
      const dateSuffix = lastAtParts ? ` (${lastAtParts.formattedDate})` : '';
      const historyLabel = `🕘 Last Done: ${cycleLbl}${dateSuffix}`;
      const historyLines = recent.map(item => {
        const p = _formatIsoDateParts(item.completed_at);
        return `${_formatCycleKeyLabel(item.cycle_key)}${p ? ` on ${p.formattedDate}` : ''}`;
      });
      const historyTooltip = historyLines.length > 0
        ? `Recurring completion history (${t.completed_cycles_count || historyLines.length}): ${historyLines.join(' • ')}`
        : historyLabel;
      return { historyLabel, historyTooltip };
    }

    function resolveTaskTemporalMeta(t) {
      const cyc = _getCurrentCycleParts();
      const srcLower = String(t.source || t.assigned_agent || 'Manual').toLowerCase();
      const titleLower = String(t.title || '').toLowerCase();
      const descLower = String(t.description || '').toLowerCase();
      const rawDue = String(t.due_date || '').trim();
      const createdParts = _formatIsoDateParts(t.created_at) || {
        day: String(new Date().getDate()).padStart(2, '0'),
        monthShort: cyc.monthShort,
        monthFull: cyc.monthFull,
        year: cyc.year,
        formattedDate: `${String(new Date().getDate()).padStart(2, '0')} ${cyc.monthShort} ${cyc.year}`,
        formattedMonthYear: cyc.fullMonthYear,
        shortMonthYear: cyc.shortMonthYear
      };
      const updatedParts = _formatIsoDateParts(t.updated_at || t.created_at) || createdParts;
      const isDone = t.status === 'completed';
      const isSkipped = t.status === 'skipped';
      const histMeta = _buildRecurringHistoryMeta(t);

      if (srcLower === 'monthly') {
        let dueText = rawDue;
        if (!dueText) {
          if (titleLower.includes('axis') || descLower.includes('4th of every month')) {
            dueText = `04 ${cyc.monthShort} ${cyc.year} (4th of every month)`;
          } else if (titleLower.includes('icici') || descLower.includes('27th of every month')) {
            dueText = `27 ${cyc.monthShort} ${cyc.year} (27th of every month)`;
          } else if (titleLower.includes('websites') || descLower.includes('ojas.world')) {
            dueText = `By ${cyc.endOfMonthDate} • GoDaddy (Ojas.world): Jan ${cyc.nextYearFull}`;
          } else {
            dueText = `By ${cyc.endOfMonthDate} (1st–${cyc.endOfMonthDate})`;
          }
        }
        const donePeriodLabel = t.cycle_key ? _formatCycleKeyLabel(t.cycle_key) : updatedParts.shortMonthYear;
        return {
          periodLabel: `🗓️ Month: ${cyc.fullMonthYear}`,
          dueLabel: `📌 Due Date: ${dueText}`,
          statusLabel: isDone
            ? `✓ Completed for ${donePeriodLabel} (${updatedParts.formattedDate})`
            : (isSkipped
              ? `⏭️ Skipped for ${donePeriodLabel}`
              : `⏳ Pending for ${cyc.shortMonthYear}`),
          historyLabel: histMeta.historyLabel,
          historyTooltip: histMeta.historyTooltip
        };
      }

      if (srcLower === 'yearly') {
        let dueText = rawDue;
        if (!dueText || dueText.toLowerCase() === 'jan 25th') {
          if (titleLower.includes('income tax') || descLower.includes('jan 25')) {
            dueText = `25 Jan ${cyc.nextYearFull} (Month: January • Year: ${cyc.nextYearFull})`;
          } else {
            dueText = `Annual ${cyc.year} Cycle (Jan–Dec ${cyc.year})`;
          }
        }
        const doneYearLabel = t.cycle_key || String(updatedParts.year || cyc.year);
        return {
          periodLabel: `🗓️ Year: ${cyc.year} (FY ${cyc.year}–${cyc.nextYearShort})`,
          dueLabel: `📌 Due Date: ${dueText}`,
          statusLabel: isDone
            ? `✓ Completed for ${doneYearLabel} (${updatedParts.formattedDate})`
            : (isSkipped
              ? `⏭️ Skipped for ${doneYearLabel}`
              : `⏳ Pending for Year ${cyc.year}–${cyc.nextYearShort}`),
          historyLabel: histMeta.historyLabel,
          historyTooltip: histMeta.historyTooltip
        };
      }

      // Daily / One-Off / Manual / Antigravity / Dashboard tasks
      const dueText = rawDue
        ? `${rawDue} (Added ${createdParts.formattedDate})`
        : `${createdParts.formattedDate} (Month: ${createdParts.monthShort} • Year: ${createdParts.year})`;
      return {
        periodLabel: `🗓️ Date: ${createdParts.formattedDate} (${createdParts.shortMonthYear})`,
        dueLabel: `📌 Target Date: ${dueText}`,
        statusLabel: isDone
          ? `✓ Completed (${updatedParts.formattedDate})`
          : (isSkipped ? `⏭️ Skipped (${updatedParts.formattedDate})` : `⏳ Pending (${createdParts.formattedDate})`),
        historyLabel: '',
        historyTooltip: ''
      };
    }

    function updateTaskFilterBarCounts(tasks) {
      const bar = document.getElementById('taskFilterBar');
      if (!bar) return;
      const cyc = _getCurrentCycleParts();
      const agentFilter = window._activeTaskAgentFilter || 'ALL';
      const scopedTasks = agentFilter === 'ALL'
        ? tasks
        : tasks.filter(t => String(t.agent_id || 'overview') === agentFilter);

      const isOpenTask = (t) => t.status !== 'completed' && t.status !== 'skipped';
      const allCount = scopedTasks.length;
      const dailyTasks = scopedTasks.filter(t => _getTaskCadence(t).toLowerCase() === 'daily');
      const dailyPending = dailyTasks.filter(isOpenTask).length;
      const monthlyTasks = scopedTasks.filter(t => _getTaskCadence(t).toLowerCase() === 'monthly');
      const monthlyPending = monthlyTasks.filter(isOpenTask).length;
      const yearlyTasks = scopedTasks.filter(t => _getTaskCadence(t).toLowerCase() === 'yearly');
      const yearlyPending = yearlyTasks.filter(isOpenTask).length;
      const pendingCount = scopedTasks.filter(isOpenTask).length;
      const completedCount = scopedTasks.filter(t => t.status === 'completed' || t.status === 'skipped').length;

      const labels = {
        'ALL': `All (${allCount} • ${pendingCount} Pending)`,
        'Daily': `☀️ Daily (${dailyPending} Pending / ${dailyTasks.length})`,
        'Monthly': `📅 Monthly: ${cyc.shortMonthYear} (${monthlyPending} Pending / ${monthlyTasks.length})`,
        'Yearly': `🗓️ Yearly: ${cyc.year}–${cyc.nextYearShort} (${yearlyPending} Pending / ${yearlyTasks.length})`,
        'PENDING': `⏳ Pending (${pendingCount})`,
        'COMPLETED': `✓ Completed (${completedCount})`
      };
      bar.querySelectorAll('.filter-btn').forEach(btn => {
        const key = btn.getAttribute('data-task-filter');
        if (key && labels[key]) {
          btn.textContent = labels[key];
        }
      });

      const sel = document.getElementById('taskAgentFilterSelect');
      if (sel && document.activeElement !== sel) {
        const agentCounts = {};
        const agentMeta = {};
        tasks.forEach(t => {
          const aid = String(t.agent_id || 'overview');
          agentCounts[aid] = (agentCounts[aid] || 0) + 1;
          if (!agentMeta[aid]) {
            agentMeta[aid] = {
              name: t.agent_name || 'Overview & Tasks',
              icon: t.agent_icon || '⚡'
            };
          }
        });
        const curVal = sel.value || 'ALL';
        let optsHtml = `<option value="ALL">🤖 All Agents (${tasks.length} Tasks)</option>`;
        Object.keys(agentCounts).forEach(aid => {
          const m = agentMeta[aid];
          optsHtml += `<option value="${escapeHtml(aid)}">${escapeHtml(m.icon)} ${escapeHtml(m.name)} (${agentCounts[aid]})</option>`;
        });
        sel.innerHTML = optsHtml;
        sel.value = agentCounts[curVal] || curVal === 'ALL' ? curVal : 'ALL';
      }
    }

    function renderTasksList() {
      const list = document.getElementById('taskList');
      if (!list) return;

      // Preserve active inline edit draft and cursor selection before re-rendering
      let activeInputId = null;
      let activeSelStart = null;
      let activeSelEnd = null;
      if (window._editingTaskId) {
        captureEditTaskDraft(window._editingTaskId);
      }
      if (window._notesTaskId) {
        captureTaskNotesDraft(window._notesTaskId);
      }
      if (window._editingTaskId || window._notesTaskId) {
        const activeEl = document.activeElement;
        if (activeEl && typeof list.contains === 'function' && list.contains(activeEl) && activeEl.id) {
          activeInputId = activeEl.id;
          try {
            activeSelStart = activeEl.selectionStart;
            activeSelEnd = activeEl.selectionEnd;
          } catch (_) {}
        }
      }

      updateTaskMaskButtonUI();
      const allTasks = Array.isArray(window._cachedTasksList) ? window._cachedTasksList : [];
      updateTaskFilterBarCounts(allTasks);

      const filter = window._activeTaskFilter || 'ALL';
      const agentFilter = window._activeTaskAgentFilter || 'ALL';
      const tasks = allTasks.filter(t => {
        if (agentFilter !== 'ALL' && String(t.agent_id || 'overview') !== agentFilter) return false;
        if (filter === 'ALL') return true;
        if (filter === 'PENDING') return t.status !== 'completed' && t.status !== 'skipped';
        if (filter === 'COMPLETED') return t.status === 'completed' || t.status === 'skipped';
        return _getTaskCadence(t).toLowerCase() === String(filter).toLowerCase();
      });

      const counterEl = document.getElementById('taskCounter');
      if (counterEl) {
        const pendingShown = tasks.filter(t => t.status !== 'completed' && t.status !== 'skipped').length;
        counterEl.innerText = (filter === 'ALL' && agentFilter === 'ALL')
          ? `${allTasks.length} Total (${pendingShown} Pending)`
          : `${tasks.length} / ${allTasks.length} Shown (${pendingShown} Pending)`;
      }

      if (tasks.length === 0) {
        list.innerHTML = `<div style="text-align: center; padding: 24px; color: var(--text-muted); font-size: 13px;">No tasks in this view. Type above to add one!</div>`;
        return;
      }

      const cycNow = _getCurrentCycleParts();
      list.innerHTML = tasks.map(t => {
        const isDone = t.status === 'completed';
        const isSkipped = t.status === 'skipped';
        const badgeClass = t.priority === 'P1' ? 'badge-p1' : (t.priority === 'P2' ? 'badge-p2' : 'badge-p3');
        const cadenceText = _getTaskCadence(t);
        const srcLower = cadenceText.toLowerCase();
        const sourceIcon = srcLower === 'monthly' ? '📅' : (srcLower === 'yearly' ? '🗓️' : '☀️');
        const sourceBadgeStyle = srcLower === 'monthly'
          ? 'background: rgba(56, 189, 248, 0.14); color: #38bdf8; border: 1px solid rgba(56, 189, 248, 0.35);'
          : (srcLower === 'yearly'
            ? 'background: rgba(168, 85, 247, 0.14); color: #c084fc; border: 1px solid rgba(168, 85, 247, 0.35);'
            : 'background: rgba(245, 158, 11, 0.14); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.35);');
        const agentName = t.agent_name || 'Overview & Tasks';
        const agentIcon = t.agent_icon || '⚡';
        const agentId = t.agent_id || 'overview';
        const actionType = t.action_type || 'core_task';
        const rawId = t.raw_id !== undefined ? t.raw_id : t.id;
        const maskedTitle = maskSensitiveTaskText(t.title || '');
        const temporal = resolveTaskTemporalMeta({ ...t, source: cadenceText });
        const statusPillStyle = isDone
          ? 'background: rgba(16, 185, 129, 0.15); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.35);'
          : (isSkipped
            ? 'background: rgba(148, 163, 184, 0.18); color: #cbd5e1; border: 1px solid rgba(148, 163, 184, 0.4);'
            : 'background: rgba(245, 158, 11, 0.16); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.4);');

        const canToggleCheckbox = ['core_task', 'medication', 'routine', 'custom_agent_entry'].includes(actionType);
        const canEditTask = ['core_task', 'medication', 'routine', 'custom_agent_entry'].includes(actionType);
        const taskDomKey = String(t.id !== undefined ? t.id : rawId);
        const isEditingThis = String(window._editingTaskId || '') === taskDomKey;
        const taskNotesText = String(t.notes || '').trim();
        const hasNotes = Boolean(taskNotesText);
        // Combined single button for Edit Task, Notes & Skip-for-Cycle (amber highlight when a note is saved)
        const editAndNotesBtnHtml = `<button class="btn-delete" title="${canEditTask ? (hasNotes ? 'Edit Task &amp; Saved Note / Skip Cycle' : 'Edit Task, Add Notes, or Skip for This Cycle') : (hasNotes ? 'View / Edit Note' : 'Add Note for Later')}" style="color: ${hasNotes ? '#fbbf24' : '#38bdf8'}; font-size: 13px; padding: 2px 6px; ${hasNotes ? 'background: rgba(245, 158, 11, 0.14); border-radius: 5px;' : ''}" onclick="openEditTaskInline('${escapeHtml(taskDomKey)}')">${hasNotes ? '📝' : '✏️'}</button>`;

        let inlineActionsHtml = '';
        if (actionType === 'hydration') {
          inlineActionsHtml = `${editAndNotesBtnHtml}<button class="btn" style="font-size: 11px; padding: 3px 9px; background: rgba(56, 189, 248, 0.16); border-color: rgba(56, 189, 248, 0.4); color: #38bdf8;" onclick="executeUnifiedTaskAction('hydration', 'hyd_today', 'health', 'log_water')">💧 +1 Glass (+250ml)</button>`;
        } else if (actionType === 'email_proposal') {
          inlineActionsHtml = `
            ${editAndNotesBtnHtml}
            <button class="btn" style="font-size: 11px; padding: 3px 9px; background: rgba(16, 185, 129, 0.18); border-color: rgba(16, 185, 129, 0.45); color: #34d399;" onclick="executeUnifiedTaskAction('email_proposal', '${escapeHtml(String(rawId))}', 'gmail', 'approve')">✅ Approve</button>
            <button class="btn" style="font-size: 11px; padding: 3px 9px; background: rgba(239, 68, 68, 0.15); border-color: rgba(239, 68, 68, 0.4); color: #f87171;" onclick="executeUnifiedTaskAction('email_proposal', '${escapeHtml(String(rawId))}', 'gmail', 'reject')">✕ Reject</button>
          `;
        } else if (actionType === 'urgent_email') {
          inlineActionsHtml = `${editAndNotesBtnHtml}<button class="btn" style="font-size: 11px; padding: 3px 9px; background: rgba(56, 189, 248, 0.15); border-color: rgba(56, 189, 248, 0.4); color: #38bdf8;" onclick="if(typeof openEmailModal==='function') openEmailModal('${escapeHtml(String(rawId))}')">📧 Read Email</button>`;
        } else if (actionType === 'optimizer') {
          inlineActionsHtml = `${editAndNotesBtnHtml}<button class="btn" style="font-size: 11px; padding: 3px 9px; background: rgba(168, 85, 247, 0.18); border-color: rgba(168, 85, 247, 0.45); color: #c084fc;" onclick="executeUnifiedTaskAction('optimizer', 'opt_workstation_health', 'optimizer', 'optimize')">⚡ 1-Click Optimize PC</button>`;
        } else if (actionType === 'optimizer_upgrade') {
          inlineActionsHtml = `${editAndNotesBtnHtml}<button class="btn" style="font-size: 11px; padding: 3px 9px; background: rgba(56, 189, 248, 0.18); border-color: rgba(56, 189, 248, 0.45); color: #38bdf8;" onclick="executeUnifiedTaskAction('optimizer_upgrade', 'opt_os_software_upgrades', 'optimizer', 'upgrade')">⬆️ Auto-Upgrade</button>`;
        } else if (actionType === 'core_task') {
          inlineActionsHtml = `${editAndNotesBtnHtml}<button class="btn-delete" title="Delete Task" onclick="deleteTask(${Number(rawId)})">✕</button>`;
        } else {
          inlineActionsHtml = editAndNotesBtnHtml;
        }

        const checkboxHtml = canToggleCheckbox
          ? `<input type="checkbox" class="task-checkbox" style="margin-top: 3px; cursor: pointer;" ${isDone ? 'checked' : ''} onchange="executeUnifiedTaskAction('${escapeHtml(actionType)}', '${escapeHtml(String(rawId))}', '${escapeHtml(agentId)}', 'toggle')">`
          : `<span style="font-size: 15px; margin-top: 1px;">${escapeHtml(agentIcon)}</span>`;

        const draft = (isEditingThis && window._editingTaskDrafts && window._editingTaskDrafts[taskDomKey]) || null;
        const editTitleVal = draft && draft.title !== undefined ? draft.title : (t.title || '');
        const editDueVal = draft && draft.due_date !== undefined ? draft.due_date : (t.due_date || '');
        const curPrio = (draft && draft.priority ? draft.priority : (t.priority || 'P2')).toUpperCase();
        const curSrc = draft && draft.source ? draft.source : (t.source || cadenceText || 'Monthly');
        const editDescVal = draft && draft.description !== undefined ? draft.description : (t.description || '');
        const editNotesVal = draft && draft.notes !== undefined ? draft.notes : taskNotesText;
        const cycleShortLbl = srcLower === 'monthly' ? cycNow.shortMonthYear : (srcLower === 'yearly' ? String(cycNow.year) : 'Today');
        const showSkipControls = actionType === 'core_task' && (srcLower === 'monthly' || srcLower === 'yearly' || srcLower === 'daily');
        const editFormHtml = isEditingThis ? `
          <div style="margin-top: 8px; padding: 10px 12px; background: rgba(15, 23, 42, 0.88); border: 1px solid rgba(56, 189, 248, 0.42); border-radius: 8px; display: flex; flex-direction: column; gap: 8px;">
            ${canEditTask ? `
              <div style="display: flex; gap: 8px; flex-wrap: wrap;">
                <input type="text" id="editTaskTitle_${escapeHtml(taskDomKey)}" value="${escapeHtml(editTitleVal)}" oninput="captureEditTaskDraft('${escapeHtml(taskDomKey)}')" placeholder="Task title" style="flex: 2; min-width: 200px; font-size: 12.5px; padding: 6px 10px; border-radius: 6px; border: 1px solid var(--card-border); background: rgba(255,255,255,0.05); color: var(--text);">
                <input type="text" id="editTaskDue_${escapeHtml(taskDomKey)}" value="${escapeHtml(editDueVal)}" oninput="captureEditTaskDraft('${escapeHtml(taskDomKey)}')" placeholder="Due date (e.g. 04 Dec 2026)" style="flex: 1; min-width: 160px; font-size: 12px; padding: 6px 10px; border-radius: 6px; border: 1px solid var(--card-border); background: rgba(255,255,255,0.05); color: var(--text);">
                <select id="editTaskPrio_${escapeHtml(taskDomKey)}" onchange="captureEditTaskDraft('${escapeHtml(taskDomKey)}')" style="font-size: 12px; padding: 6px 8px; border-radius: 6px; border: 1px solid var(--card-border); background: rgba(15,23,42,0.95); color: var(--text);">
                  <option value="P1" ${curPrio === 'P1' ? 'selected' : ''}>🔴 P1 High</option>
                  <option value="P2" ${curPrio === 'P2' ? 'selected' : ''}>🟡 P2 Medium</option>
                  <option value="P3" ${curPrio === 'P3' ? 'selected' : ''}>🔵 P3 Low</option>
                </select>
                <select id="editTaskSource_${escapeHtml(taskDomKey)}" onchange="captureEditTaskDraft('${escapeHtml(taskDomKey)}')" style="font-size: 12px; padding: 6px 8px; border-radius: 6px; border: 1px solid var(--card-border); background: rgba(15,23,42,0.95); color: var(--text);">
                  <option value="Daily" ${curSrc.toLowerCase() === 'daily' ? 'selected' : ''}>☀️ Daily</option>
                  <option value="Monthly" ${curSrc.toLowerCase() === 'monthly' ? 'selected' : ''}>📅 Monthly</option>
                  <option value="Yearly" ${curSrc.toLowerCase() === 'yearly' ? 'selected' : ''}>🗓️ Yearly</option>
                  <option value="Dashboard" ${!['daily','monthly','yearly'].includes(curSrc.toLowerCase()) ? 'selected' : ''}>💻 Dashboard</option>
                </select>
              </div>
              <textarea id="editTaskDesc_${escapeHtml(taskDomKey)}" rows="2" oninput="captureEditTaskDraft('${escapeHtml(taskDomKey)}')" placeholder="Task description / details" style="width: 100%; font-size: 12px; padding: 6px 10px; border-radius: 6px; border: 1px solid var(--card-border); background: rgba(255,255,255,0.05); color: var(--text); resize: vertical;">${escapeHtml(editDescVal)}</textarea>
            ` : `<div style="font-size: 11.5px; font-weight: 700; color: #fbbf24;">📝 Personal Notes (Saved Locally for Later)</div>`}
            <textarea id="editTaskNotes_${escapeHtml(taskDomKey)}" rows="2" oninput="captureEditTaskDraft('${escapeHtml(taskDomKey)}')" placeholder="📝 Notes for later (e.g. skipping for ${escapeHtml(cycleShortLbl)} — already paid, confirmation ref, reminder)..." style="width: 100%; font-size: 12px; padding: 6px 10px; border-radius: 6px; border: 1px solid rgba(245, 158, 11, 0.35); background: rgba(245, 158, 11, 0.06); color: var(--text); resize: vertical;">${escapeHtml(editNotesVal)}</textarea>
            <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap;">
              <div style="display: flex; gap: 6px; flex-wrap: wrap;">
                ${showSkipControls && !isSkipped ? `<button type="button" class="btn" style="font-size: 11px; padding: 4px 10px; background: rgba(148, 163, 184, 0.16); border-color: rgba(148, 163, 184, 0.45); color: #e2e8f0;" onmousedown="event.preventDefault(); saveTaskNotes('${escapeHtml(taskDomKey)}', '${escapeHtml(actionType)}', '${escapeHtml(String(rawId))}', '${escapeHtml(agentId)}', 'skip_cycle')" onclick="saveTaskNotes('${escapeHtml(taskDomKey)}', '${escapeHtml(actionType)}', '${escapeHtml(String(rawId))}', '${escapeHtml(agentId)}', 'skip_cycle')">⏭️ Skip for ${escapeHtml(cycleShortLbl)}</button>` : ''}
                ${showSkipControls && isSkipped ? `<button type="button" class="btn" style="font-size: 11px; padding: 4px 10px; background: rgba(16, 185, 129, 0.16); border-color: rgba(16, 185, 129, 0.45); color: #6ee7b7;" onmousedown="event.preventDefault(); saveTaskNotes('${escapeHtml(taskDomKey)}', '${escapeHtml(actionType)}', '${escapeHtml(String(rawId))}', '${escapeHtml(agentId)}', 'unskip_cycle')" onclick="saveTaskNotes('${escapeHtml(taskDomKey)}', '${escapeHtml(actionType)}', '${escapeHtml(String(rawId))}', '${escapeHtml(agentId)}', 'unskip_cycle')">↩️ Reopen for ${escapeHtml(cycleShortLbl)}</button>` : ''}
                ${hasNotes ? `<button type="button" class="btn" style="font-size: 11px; padding: 4px 10px; border-color: rgba(239, 68, 68, 0.35); color: #fca5a5;" onmousedown="event.preventDefault(); saveTaskNotes('${escapeHtml(taskDomKey)}', '${escapeHtml(actionType)}', '${escapeHtml(String(rawId))}', '${escapeHtml(agentId)}', 'clear_notes')" onclick="saveTaskNotes('${escapeHtml(taskDomKey)}', '${escapeHtml(actionType)}', '${escapeHtml(String(rawId))}', '${escapeHtml(agentId)}', 'clear_notes')">🗑️ Clear Note</button>` : ''}
              </div>
              <div style="display: flex; gap: 8px;">
                <button type="button" class="btn" style="font-size: 11.5px; padding: 4px 12px;" onmousedown="event.preventDefault(); cancelEditTaskInline()" onclick="cancelEditTaskInline()">Cancel</button>
                ${canEditTask
                  ? `<button type="button" class="btn btn-primary" style="font-size: 11.5px; padding: 4px 14px;" onmousedown="event.preventDefault(); saveEditedTask('${escapeHtml(taskDomKey)}', '${escapeHtml(actionType)}', '${escapeHtml(String(rawId))}', '${escapeHtml(agentId)}')" onclick="saveEditedTask('${escapeHtml(taskDomKey)}', '${escapeHtml(actionType)}', '${escapeHtml(String(rawId))}', '${escapeHtml(agentId)}')">💾 Save Changes</button>`
                  : `<button type="button" class="btn btn-primary" style="font-size: 11.5px; padding: 4px 14px;" onmousedown="event.preventDefault(); saveTaskNotes('${escapeHtml(taskDomKey)}', '${escapeHtml(actionType)}', '${escapeHtml(String(rawId))}', '${escapeHtml(agentId)}', 'save_notes')" onclick="saveTaskNotes('${escapeHtml(taskDomKey)}', '${escapeHtml(actionType)}', '${escapeHtml(String(rawId))}', '${escapeHtml(agentId)}', 'save_notes')">💾 Save Note</button>`}
              </div>
            </div>
          </div>
        ` : '';

        const notesBannerHtml = (hasNotes && !isEditingThis) ? `
          <div style="margin-top: 3px; padding: 5px 9px; border-radius: 6px; background: rgba(245, 158, 11, 0.1); border-left: 3px solid #f59e0b; font-size: 11.5px; color: #fde68a; line-height: 1.4; display: flex; justify-content: space-between; align-items: flex-start; gap: 8px;">
            <span><strong>📝 Note:</strong> ${formatTaskDescriptionHtml(taskNotesText)}</span>
            <button type="button" style="background: transparent; border: none; color: #fbbf24; font-size: 10.5px; cursor: pointer; padding: 0 2px; flex-shrink: 0; text-decoration: underline;" onclick="openEditTaskInline('${escapeHtml(taskDomKey)}')">Edit</button>
          </div>
        ` : '';

        return `
          <div class="task-item ${isDone || isSkipped ? 'completed' : ''}" ${isSkipped ? 'style="opacity: 0.78;"' : ''}>
            <div class="task-left" style="align-items: flex-start; width: 100%;">
              ${checkboxHtml}
              <span class="badge ${badgeClass}" style="margin-top: 1px;">${escapeHtml(t.priority || 'P2')}</span>
              <span class="badge-source" style="font-size: 10px; padding: 2px 7px; border-radius: 4px; ${sourceBadgeStyle} font-weight: 600; white-space: nowrap; margin-top: 1px;">${sourceIcon} ${escapeHtml(cadenceText)}</span>
              <div style="display: flex; flex-direction: column; gap: 5px; flex: 1; min-width: 0;">
                <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; flex-wrap: wrap;">
                  <span class="task-title" style="font-size: 13.5px; font-weight: 600;">${escapeHtml(maskedTitle)}</span>
                  <div style="display: flex; align-items: center; gap: 6px; flex-wrap: wrap;">
                    <span style="font-size: 10.5px; padding: 2px 8px; border-radius: 999px; font-weight: 600; white-space: nowrap; background: rgba(99, 102, 241, 0.14); color: #a5b4fc; border: 1px solid rgba(99, 102, 241, 0.32); cursor: pointer;" title="Source Agent: ${escapeHtml(agentName)} (Click to view agent)" onclick="if(window.FleetNavigator) FleetNavigator.switchAgent('${escapeHtml(agentId)}')">${escapeHtml(agentIcon)} ${escapeHtml(agentName)}</span>
                    <span style="font-size: 10.5px; padding: 2px 8px; border-radius: 999px; font-weight: 600; white-space: nowrap; ${statusPillStyle}">${escapeHtml(temporal.statusLabel)}</span>
                  </div>
                </div>
                <div style="display: flex; flex-wrap: wrap; gap: 6px; align-items: center;">
                  <span style="font-size: 11px; padding: 1px 7px; border-radius: 4px; background: rgba(148, 163, 184, 0.12); color: #cbd5e1; border: 1px solid rgba(148, 163, 184, 0.25); font-weight: 500;">${escapeHtml(temporal.periodLabel)}</span>
                  <span style="font-size: 11px; padding: 1px 7px; border-radius: 4px; background: rgba(56, 189, 248, 0.08); color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.22); font-weight: 500;">${escapeHtml(temporal.dueLabel)}</span>
                  ${temporal.historyLabel ? `<span style="font-size: 11px; padding: 1px 7px; border-radius: 4px; background: rgba(16, 185, 129, 0.1); color: #6ee7b7; border: 1px solid rgba(16, 185, 129, 0.28); font-weight: 500;" title="${escapeHtml(temporal.historyTooltip)}">${escapeHtml(temporal.historyLabel)}</span>` : ''}
                </div>
                <span class="task-desc" style="font-size: 12px; color: var(--text-muted); line-height: 1.45;">${formatTaskDescriptionHtml(t.description)}</span>
                ${notesBannerHtml}
                ${editFormHtml}
              </div>
            </div>
            <div style="display: flex; align-items: center; gap: 6px; margin-left: 8px; flex-shrink: 0;">
              ${inlineActionsHtml}
            </div>
          </div>
        `;
      }).join('');

      if (activeInputId) {
        const restoredEl = document.getElementById(activeInputId);
        if (restoredEl && typeof restoredEl.focus === 'function') {
          restoredEl.focus({ preventScroll: true });
          if (typeof activeSelStart === 'number' && typeof restoredEl.setSelectionRange === 'function') {
            try {
              restoredEl.setSelectionRange(activeSelStart, typeof activeSelEnd === 'number' ? activeSelEnd : activeSelStart);
            } catch (_) {}
          }
        }
      }
    }

    function openTaskNotesInline(taskDomKey) {
      // Unified into openEditTaskInline (one combined Edit + Notes + Skip panel)
      openEditTaskInline(taskDomKey);
      const nextKey = String(taskDomKey || '');
      const notesEl = document.getElementById(`editTaskNotes_${nextKey}`);
      if (notesEl && typeof notesEl.focus === 'function') {
        notesEl.focus({ preventScroll: true });
      }
    }

    function cancelTaskNotesInline() {
      cancelEditTaskInline();
    }

    async function saveTaskNotes(taskDomKey, actionType, rawId, agentId, mode) {
      if (window._savingTaskNotesInFlight) return;
      const keyStr = String(taskDomKey || '');
      const notesEl = document.getElementById(`editTaskNotes_${keyStr}`) || document.getElementById(`quickTaskNotes_${keyStr}`);
      const editDraft = (window._editingTaskDrafts && window._editingTaskDrafts[keyStr]) ? window._editingTaskDrafts[keyStr] : null;
      const draftVal = editDraft && editDraft.notes !== undefined
        ? editDraft.notes
        : ((window._notesTaskDrafts && window._notesTaskDrafts[keyStr] !== undefined) ? window._notesTaskDrafts[keyStr] : '');
      const isClear = mode === 'clear_notes';
      const notesText = isClear ? '' : String(notesEl ? notesEl.value : draftVal).trim();
      const subAction = isClear ? 'save_notes' : (mode || 'save_notes');

      window._savingTaskNotesInFlight = true;
      try {
        window._editingTaskId = '';
        window._notesTaskId = '';
        if (window._editingTaskDrafts) delete window._editingTaskDrafts[keyStr];
        if (window._notesTaskDrafts) delete window._notesTaskDrafts[keyStr];
        const res = await fetch('/api/tasks/unified_action', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            action_type: actionType || 'core_task',
            raw_id: rawId,
            agent_id: agentId || 'overview',
            sub_action: subAction,
            notes: notesText
          })
        });
        if (!res.ok) {
          const errTxt = await res.text().catch(() => '');
          console.error('Server returned non-OK saving task notes:', res.status, errTxt);
        }
        await fetchTasks(true);
        if (typeof fetchBriefing === 'function') fetchBriefing();
        if (typeof fetchLogs === 'function') fetchLogs();
      } catch (e) {
        console.error('Failed to save task notes:', e);
      } finally {
        window._savingTaskNotesInFlight = false;
      }
    }

    function openEditTaskInline(taskDomKey) {
      const nextKey = String(taskDomKey || '');
      if (window._editingTaskId && window._editingTaskId === nextKey) {
        const existingInput = document.getElementById(`editTaskTitle_${nextKey}`);
        if (existingInput && typeof existingInput.focus === 'function') {
          existingInput.focus({ preventScroll: true });
          return;
        }
      }
      if (window._editingTaskId && window._editingTaskId !== nextKey) {
        captureEditTaskDraft(window._editingTaskId);
      }
      window._editingTaskId = nextKey;
      window._editingTaskDrafts = window._editingTaskDrafts || {};
      if (!window._editingTaskDrafts[nextKey]) {
        const allTasks = Array.isArray(window._cachedTasksList) ? window._cachedTasksList : [];
        const found = allTasks.find(t => String(t.id !== undefined ? t.id : t.raw_id) === nextKey);
        if (found) {
          window._editingTaskDrafts[nextKey] = {
            title: found.title || '',
            due_date: found.due_date || '',
            priority: (found.priority || 'P2').toUpperCase(),
            source: found.source || _getTaskCadence(found) || 'Monthly',
            description: found.description || '',
            notes: found.notes || ''
          };
        }
      }
      renderTasksList();
      const titleInput = document.getElementById(`editTaskTitle_${nextKey}`);
      if (titleInput && typeof titleInput.focus === 'function') {
        titleInput.focus({ preventScroll: true });
      }
    }

    function cancelEditTaskInline() {
      const prevKey = String(window._editingTaskId || '');
      if (prevKey && window._editingTaskDrafts) {
        delete window._editingTaskDrafts[prevKey];
      }
      window._editingTaskId = '';
      renderTasksList();
    }

    async function saveEditedTask(taskDomKey, actionType, rawId, agentId) {
      if (window._savingEditedTaskInFlight) return;
      const keyStr = String(taskDomKey || '');
      const draft = (window._editingTaskDrafts && window._editingTaskDrafts[keyStr]) ? window._editingTaskDrafts[keyStr] : {};
      const titleEl = document.getElementById(`editTaskTitle_${keyStr}`);
      const descEl = document.getElementById(`editTaskDesc_${keyStr}`);
      const notesEl = document.getElementById(`editTaskNotes_${keyStr}`);
      const dueEl = document.getElementById(`editTaskDue_${keyStr}`);
      const prioEl = document.getElementById(`editTaskPrio_${keyStr}`);
      const srcEl = document.getElementById(`editTaskSource_${keyStr}`);
      const title = (titleEl ? titleEl.value : (draft.title || '')).trim();
      const description = (descEl ? descEl.value : (draft.description || '')).trim();
      const notes = (notesEl ? notesEl.value : (draft.notes || '')).trim();
      const due_date = (dueEl ? dueEl.value : (draft.due_date || '')).trim();
      const priority = (prioEl ? prioEl.value : (draft.priority || 'P2')).trim();
      const source = (srcEl ? srcEl.value : (draft.source || 'Monthly')).trim();
      if (!title || !description) {
        alert('Both a task title and description are required.');
        return;
      }
      window._savingEditedTaskInFlight = true;
      try {
        if (Array.isArray(window._cachedTasksList)) {
          const idx = window._cachedTasksList.findIndex(t => String(t.id !== undefined ? t.id : t.raw_id) === keyStr);
          if (idx !== -1) {
            window._cachedTasksList[idx] = Object.assign({}, window._cachedTasksList[idx], {
              title,
              description,
              notes,
              due_date,
              priority,
              source
            });
          }
        }
        if (window._editingTaskDrafts) {
          delete window._editingTaskDrafts[keyStr];
        }
        window._editingTaskId = '';
        renderTasksList();

        const res = await fetch('/api/tasks/unified_action', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            action_type: actionType || 'core_task',
            raw_id: rawId,
            agent_id: agentId || 'overview',
            sub_action: 'edit',
            title,
            description,
            notes,
            due_date,
            priority,
            source
          })
        });
        if (!res.ok) {
          console.error('Server returned non-OK status saving edited task:', res.status);
        }
        await fetchTasks(true);
        if (typeof fetchHealthDashboard === 'function') fetchHealthDashboard();
        if (typeof fetchRoutines === 'function') fetchRoutines();
        if (typeof fetchBriefing === 'function') fetchBriefing();
        if (typeof fetchLogs === 'function') fetchLogs();
      } catch (e) {
        console.error('Failed to save edited task:', e);
      } finally {
        window._savingEditedTaskInFlight = false;
      }
    }

    async function executeUnifiedTaskAction(actionType, rawId, agentId, subAction) {
      const actionName = subAction || 'toggle';
      // Optimistic toggle feedback so clicking a task checkbox updates immediately
      let prevCachedStatus = null;
      let matchedIdx = -1;
      if (actionName === 'toggle' && Array.isArray(window._cachedTasksList)) {
        matchedIdx = window._cachedTasksList.findIndex(
          t => String(t.action_type || 'core_task') === String(actionType) &&
               String(t.raw_id !== undefined ? t.raw_id : t.id) === String(rawId)
        );
        if (matchedIdx !== -1) {
          prevCachedStatus = window._cachedTasksList[matchedIdx].status;
          const nextOptimistic = prevCachedStatus === 'completed' ? 'pending' : 'completed';
          window._cachedTasksList[matchedIdx] = Object.assign({}, window._cachedTasksList[matchedIdx], {
            status: nextOptimistic,
            updated_at: new Date().toISOString()
          });
          renderTasksList();
        }
      }

      try {
        const res = await fetch('/api/tasks/unified_action', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            action_type: actionType,
            raw_id: rawId,
            agent_id: agentId,
            sub_action: actionName,
            glasses_delta: 1
          })
        });
        if (!res.ok) {
          let errMsg = `HTTP ${res.status}`;
          try {
            const errData = await res.json();
            if (errData && errData.error) errMsg = errData.error;
          } catch (_) {}
          if (matchedIdx !== -1 && prevCachedStatus !== null && Array.isArray(window._cachedTasksList)) {
            window._cachedTasksList[matchedIdx] = Object.assign({}, window._cachedTasksList[matchedIdx], { status: prevCachedStatus });
            renderTasksList();
          }
          console.error('Task action failed:', errMsg);
          if (window.AFCCUI && typeof window.AFCCUI.showToast === 'function') {
            window.AFCCUI.showToast(`⚠️ Could not update task: ${errMsg}`, 'error');
          }
          return;
        }
        await fetchTasks(true);
        if (typeof fetchBriefing === 'function') fetchBriefing();
        if (typeof fetchRoutines === 'function') fetchRoutines();
        if (typeof fetchLogs === 'function') fetchLogs();
      } catch (e) {
        if (matchedIdx !== -1 && prevCachedStatus !== null && Array.isArray(window._cachedTasksList)) {
          window._cachedTasksList[matchedIdx] = Object.assign({}, window._cachedTasksList[matchedIdx], { status: prevCachedStatus });
          renderTasksList();
        }
        console.error('Task action error:', e);
        if (window.AFCCUI && typeof window.AFCCUI.showToast === 'function') {
          window.AFCCUI.showToast(`⚠️ Could not reach AFCC server to update task.`, 'error');
        }
      }
    }

    async function fetchTasks(forceRender = false) {
      try {
        const res = await fetch('/api/tasks?unified=true');
        const rawTasks = await res.json();
        window._cachedTasksList = (Array.isArray(rawTasks) ? rawTasks : []).filter(t => {
          const s = (t.source || '').toLowerCase();
          const title = (t.title || '').toLowerCase();
          return !s.includes('test') && !s.includes('e2e') && !title.includes('test task') && !title.includes('e2e deep');
        });
        if (!forceRender && isTaskEditingActive()) {
          captureEditTaskDraft(window._editingTaskId);
          return;
        }
        if (typeof window._afccHasPayloadChanged === 'function') {
          const changed = window._afccHasPayloadChanged('tasks', window._cachedTasksList);
          if (!forceRender && !changed) {
            return;
          }
        }
        renderTasksList();
      } catch (e) {
        console.error(e);
      }
    }

    async function addTask() {
      const input = document.getElementById('taskTitle');
      const descInput = document.getElementById('taskDesc');
      const dueInput = document.getElementById('taskDueDate');
      const sourceSelect = document.getElementById('taskSource');
      const title = input.value.trim();
      const description = descInput ? descInput.value.trim() : '';
      const due_date = dueInput ? dueInput.value.trim() : '';
      const priority = document.getElementById('taskPriority').value;
      const source = sourceSelect ? sourceSelect.value : 'Dashboard';
      if (!title || !description) {
        alert('Both a task title and description are required.');
        return;
      }

      const resp = await fetch('/api/tasks', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ title, description, priority, source, due_date })
      });
      if (resp.ok) {
        input.value = '';
        if (descInput) descInput.value = '';
        if (dueInput) dueInput.value = '';
        fetchTasks(true);
        fetchBriefing();
        fetchLogs();
      } else {
        const err = await resp.json();
        alert(err.error || 'Failed to add task');
      }
    }

    async function toggleTask(id) {
      await fetch('/api/tasks/toggle', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ id })
      });
      fetchTasks(true);
      fetchBriefing();
      fetchLogs();
    }

    async function deleteTask(id) {
      await fetch('/api/tasks/delete', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ id })
      });
      fetchTasks(true);
      fetchBriefing();
      fetchLogs();
    }


window.fetchTasks = fetchTasks;
window.addTask = addTask;
window.toggleTask = toggleTask;
window.deleteTask = deleteTask;
window.openEditTaskInline = openEditTaskInline;
window.cancelEditTaskInline = cancelEditTaskInline;
window.saveEditedTask = saveEditedTask;
window.openTaskNotesInline = openTaskNotesInline;
window.cancelTaskNotesInline = cancelTaskNotesInline;
window.saveTaskNotes = saveTaskNotes;
window.captureTaskNotesDraft = captureTaskNotesDraft;
window.isTaskEditingActive = isTaskEditingActive;
window.captureEditTaskDraft = captureEditTaskDraft;
window.filterTasksBySource = filterTasksBySource;
window.filterTasksByAgent = filterTasksByAgent;
window.executeUnifiedTaskAction = executeUnifiedTaskAction;
window.toggleTaskSensitiveMask = toggleTaskSensitiveMask;
