import { hasScope, RequestError } from './api.mjs';
import {
  actions, badge, button, dateLabel, el, facts, field, formDialog,
  listing, option, panel, reference, showError, table,
} from './ui.mjs';

export const tabs = {
  ledger: 'Sổ cái giao dịch',
  balances: 'Số dư cá nhân',
};

const UNIT_LABEL = 'đơn vị hạn mức';
const CONSUMPTION_NOTICE = 'Chưa tích hợp đo tiêu thụ thực tế';
const MAX_AMOUNT = 1_000_000_000;
const viNumber = new Intl.NumberFormat('vi-VN');
const fmtInt = value => viNumber.format(value);
const fmtUnits = value => `${viNumber.format(value)} ${UNIT_LABEL}`;

const kindLabels = {
  GRANT: 'Cấp bổ sung',
  REVOKE: 'Thu hồi',
};

const providerTypeLabels = {
  EXTERNAL: 'Ngoài trường',
  INTERNAL: 'Nội bộ',
};

const errorMessages = {
  CRT_BUDGET_NOT_RECORDED: 'Chưa ghi nhận tổng hạn mức tháng hiện tại của trường nên không thể cấp bổ sung.',
  CRT_EXCEEDS_REMAINING: 'Số lượng cấp vượt phần còn được phân bổ của trường.',
  CRT_EXCEEDS_BALANCE: 'Số lượng thu hồi vượt quá số dư tối đa có thể thu hồi.',
  CRT_TARGET_NOT_ELIGIBLE: 'Tài khoản mục tiêu không đang hoạt động hoặc thiếu thông tin định danh.',
  CRT_REQUEST_KEY_REUSED: 'Mã yêu cầu đã được sử dụng cho một giao dịch khác. Hãy đóng và mở lại hộp thoại để tạo giao dịch mới.',
  QTA_MODEL_NOT_ELIGIBLE: 'Mô hình AI này hiện không khả dụng để điều chỉnh hạn mức.',
  QTA_INVALID_PERIOD: 'Tháng lọc phải có định dạng hợp lệ (YYYY-MM).',
  NOT_FOUND: 'Không tìm thấy tài khoản phù hợp hoặc ngoài phạm vi đơn vị được cấp quyền.',
  VALIDATION_FAILED: 'Dữ liệu nhập chưa hợp lệ. Vui lòng kiểm tra lại các trường bắt buộc.',
};

// Preserve selected beneficiary across context.updated() refreshes within one signed-in session.
let sessionViewerId;
let selectedBalanceUserId;
let crtFieldCounter = 0;

function syncSessionState(context) {
  const viewerId = context.me?.id;
  if (sessionViewerId !== viewerId) {
    sessionViewerId = viewerId;
    selectedBalanceUserId = undefined;
  }
}

function currentMonthInfo() {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Ho_Chi_Minh', year: 'numeric', month: '2-digit', day: '2-digit',
  }).formatToParts(new Date());
  const year = parts.find(part => part.type === 'year').value;
  const month = parts.find(part => part.type === 'month').value;
  const day = parts.find(part => part.type === 'day').value;
  return {
    iso: `${year}-${month}`,
    display: `${month}/${year}`,
    today: `${year}-${month}-${day}`,
  };
}

function generateRequestKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

function localizeError(error) {
  if (!(error instanceof RequestError)) return error;
  if (error.code === 'CRT_EXCEEDS_REMAINING') {
    const remaining = error.details?.remaining;
    if (typeof remaining === 'number') {
      const msg = `Số lượng cấp vượt phần còn được phân bổ của trường (còn lại: ${fmtUnits(remaining)}).`;
      return new RequestError(error.status, error.requestId, msg, error.code, error.details);
    }
  }
  if (error.code === 'CRT_EXCEEDS_BALANCE') {
    const revocable = error.details?.revocable;
    if (typeof revocable === 'number') {
      const msg = `Số lượng thu hồi vượt quá số dư tối đa có thể thu hồi (tối đa: ${fmtUnits(revocable)}).`;
      return new RequestError(error.status, error.requestId, msg, error.code, error.details);
    }
  }
  const mapped = errorMessages[error.code];
  return mapped ? new RequestError(error.status, error.requestId, mapped, error.code, error.details) : error;
}

async function crtRead(context, path, query) {
  try {
    return await context.read(path, query);
  } catch (error) {
    throw localizeError(error);
  }
}

async function crtWrite(context, path, options) {
  try {
    return await context.write(path, options);
  } catch (error) {
    throw localizeError(error);
  }
}

function actorLabel(context, actorId) {
  if (!actorId) return '—';
  if (context.me?.id && actorId === context.me.id) {
    return el('span', {}, el('code', {}, actorId), ' ', badge('Bạn', 'blue'));
  }
  return el('code', {}, actorId);
}

function userPickerTitle(user) {
  return `${user.display_name} (${user.institutional_code}) · ${user.primary_unit_code} — ${user.primary_unit_name}`;
}

function intField({ name, label, value = '', min = 1, max = MAX_AMOUNT, required = false, hint }) {
  const id = `crt-int-${++crtFieldCounter}`;
  const input = el('input', {
    id, name, type: 'number', min: String(min), max: String(max),
    step: '1', required, inputmode: 'numeric',
    'aria-describedby': hint ? `${id}-hint` : undefined,
  });
  input.value = value === null || value === undefined ? '' : String(value);
  return el('div', { class: 'field' }, el('label', { for: id }, label), input,
    hint && el('small', { id: `${id}-hint`, class: 'hint' }, hint));
}

function dateField({ name, label, value = '', required = false, hint }) {
  const id = `crt-date-${++crtFieldCounter}`;
  const input = el('input', {
    id, name, type: 'date', required,
    'aria-describedby': hint ? `${id}-hint` : undefined,
  });
  input.value = value ?? '';
  return el('div', { class: 'field' }, el('label', { for: id }, label), input,
    hint && el('small', { id: `${id}-hint`, class: 'hint' }, hint));
}

function parsePositiveInt(raw, label) {
  const text = String(raw ?? '').trim();
  if (!/^\d+$/.test(text)) throw new RequestError(422, null, `${label} phải là số nguyên dương.`);
  const parsed = Number(text);
  if (!Number.isSafeInteger(parsed) || parsed < 1 || parsed > MAX_AMOUNT) {
    throw new RequestError(422, null, `${label} phải nằm trong khoảng từ 1 đến ${fmtInt(MAX_AMOUNT)}.`);
  }
  return parsed;
}

function optionalTrimmed(raw) {
  const text = String(raw ?? '').trim();
  return text === '' ? undefined : text;
}

function buildTransactionBody(values, requestKey) {
  const userId = String(values.user_id ?? '').trim();
  const modelId = String(values.model_id ?? '').trim();
  if (!userId) throw new RequestError(422, null, 'Vui lòng chọn đúng một người cụ thể.');
  if (!modelId) throw new RequestError(422, null, 'Vui lòng chọn mô hình AI.');
  const amount = parsePositiveInt(values.amount, 'Số lượng');
  const decisionNumber = String(values.decision_number ?? '').trim();
  if (!decisionNumber) throw new RequestError(422, null, 'Vui lòng nhập số tờ trình / quyết định.');

  const body = {
    user_id: userId,
    model_id: modelId,
    amount,
    decision_number: decisionNumber,
    request_key: requestKey,
  };
  const decisionDate = optionalTrimmed(values.decision_date);
  const approver = optionalTrimmed(values.approver);
  const fundSource = optionalTrimmed(values.fund_source);
  const note = optionalTrimmed(values.note);
  if (decisionDate !== undefined) body.decision_date = decisionDate;
  if (approver !== undefined) body.approver = approver;
  if (fundSource !== undefined) body.fund_source = fundSource;
  if (note !== undefined) body.note = note;
  return body;
}

// ---------------------------------------------------------------------------
// School Current-Month Budget Strip (GLOBAL or UNIT crt.read)
// ---------------------------------------------------------------------------

function budgetStripPanel(context) {
  const { display } = currentMonthInfo();
  const container = el('section', { class: 'panel', 'aria-label': 'Tổng quan hạn mức tháng hiện tại' });
  const heading = el('h2', {}, `Hạn mức toàn trường tháng ${display}`);
  const alertBox = el('div', { class: 'alert', role: 'alert', hidden: true });
  const body = el('div', { class: 'crt-budget-body' }, el('p', { class: 'empty' }, 'Đang tải hạn mức tháng hiện tại…'));
  container.append(heading, alertBox, body);

  let loadSeq = 0;
  async function loadBudget() {
    const seq = ++loadSeq;
    alertBox.hidden = true;
    try {
      const budget = await crtRead(context, '/crt/budget');
      if (seq !== loadSeq || !context.current()) return;

      const recorded = budget.status === 'RECORDED';
      const remainingNode = recorded
        ? (budget.over_allocated > 0
          ? badge(`Vượt trần ${fmtUnits(budget.over_allocated)}`, 'red')
          : fmtUnits(budget.remaining))
        : '—';

      const metrics = el(
        'div',
        { class: 'qta-metrics' },
        el('div', { class: 'qta-metric' }, el('div', { class: 'qta-metric-label' }, 'Trạng thái tổng hạn mức'),
          el('div', { class: 'qta-metric-value' }, badge(budget.status_label, recorded ? 'green' : 'amber'))),
        el('div', { class: 'qta-metric' }, el('div', { class: 'qta-metric-label' }, 'Tổng hạn mức tháng'),
          el('div', { class: 'qta-metric-value' }, recorded ? fmtUnits(budget.total_limit) : 'Chưa ghi nhận')),
        el('div', { class: 'qta-metric' }, el('div', { class: 'qta-metric-label' }, 'Đã phân bổ hiện tại'),
          el('div', { class: 'qta-metric-value' }, fmtUnits(budget.allocated))),
        el('div', { class: 'qta-metric' }, el('div', { class: 'qta-metric-label' }, 'Còn được phân bổ'),
          el('div', { class: 'qta-metric-value' }, remainingNode)),
      );

      const note = el(
        'p',
        { class: 'muted' },
        `Kỳ hiệu lực: tháng ${display} (tự động làm mới ngày 01 tháng sau). Đo tiêu thụ thực tế: ${CONSUMPTION_NOTICE}.`,
      );
      body.replaceChildren(metrics, note);
    } catch (error) {
      if (error.name === 'AbortError' || seq !== loadSeq || !context.current()) return;
      showError(alertBox, error);
      body.replaceChildren();
    }
  }

  loadBudget();
  return container;
}

// ---------------------------------------------------------------------------
// Dialog 1: Cấp bổ sung (POST /crt/grants)
// ---------------------------------------------------------------------------

function openGrantDialog(context, presetUser = null) {
  const { display } = currentMonthInfo();
  // One idempotency key per opened dialog so retries never duplicate a grant (PD-C8).
  const requestKey = generateRequestKey();

  const periodBanner = el(
    'p',
    { class: 'crt-period-banner', role: 'note' },
    `Hiệu lực: tháng ${display} — hết hiệu lực khi làm mới ngày 01`,
  );

  let userFieldNode;
  let getUserId;
  let onUserChange = () => {};
  if (presetUser) {
    const hiddenUser = el('input', { type: 'hidden', name: 'user_id', value: presetUser.id });
    userFieldNode = el(
      'div',
      { class: 'field' },
      el('label', {}, 'Người thụ hưởng'),
      el('div', { class: 'qta-readonly-box' }, userPickerTitle(presetUser)),
      hiddenUser,
    );
    getUserId = () => presetUser.id;
  } else {
    userFieldNode = reference(context, {
      name: 'user_id',
      label: 'Người thụ hưởng',
      resource: '/crt/users',
      title: userPickerTitle,
      required: true,
    });
    const userSelect = userFieldNode.querySelector('select');
    getUserId = () => userSelect.value;
    onUserChange = handler => userSelect.addEventListener('change', handler);
  }

  const modelWrapper = field({
    name: 'model_id',
    label: 'Mô hình AI',
    options: [['', '— Chọn người thụ hưởng trước —']],
    required: true,
  });
  const modelSelect = modelWrapper.querySelector('select');
  modelSelect.disabled = true;
  const modelHint = el('small', { class: 'hint', role: 'status' }, '');
  modelWrapper.append(modelHint);

  const amountWrapper = intField({
    name: 'amount',
    label: `Số lượng cấp bổ sung (${UNIT_LABEL})`,
    value: '',
    min: 1,
    required: true,
    hint: `Số nguyên dương tính theo ${UNIT_LABEL}. Không vượt phần còn được phân bổ của trường.`,
  });

  const decisionNumberField = field({
    name: 'decision_number',
    label: 'Số tờ trình / quyết định',
    value: '',
    required: true,
    max: 128,
    hint: 'Bắt buộc (mẫu: QD-2026-101).',
  });
  const decisionDateField = dateField({
    name: 'decision_date',
    label: 'Ngày quyết định (tùy chọn)',
    value: '',
    required: false,
  });
  const approverField = field({
    name: 'approver',
    label: 'Người duyệt (tùy chọn)',
    value: '',
    max: 255,
  });
  const fundSourceField = field({
    name: 'fund_source',
    label: 'Nguồn quỹ (tùy chọn)',
    value: '',
    max: 255,
  });
  const noteField = field({
    name: 'note',
    label: 'Ghi chú (tùy chọn)',
    value: '',
    max: 500,
  });

  let balanceSeq = 0;
  async function loadModelsForUser(userId) {
    const seq = ++balanceSeq;
    modelSelect.disabled = true;
    modelHint.textContent = '';
    if (!userId) {
      modelSelect.replaceChildren(option('', '— Chọn người thụ hưởng trước —'));
      return;
    }
    modelSelect.replaceChildren(option('', 'Đang tải danh sách mô hình AI…'));
    try {
      const data = await crtRead(context, `/crt/users/${encodeURIComponent(userId)}/balances`);
      if (seq !== balanceSeq || !modelSelect.isConnected || !context.current()) return;
      if (!data.models.length) {
        modelSelect.replaceChildren(option('', 'Chưa có mô hình AI đang hoạt động'));
        modelHint.textContent = 'Cần ít nhất một mô hình AI đang hoạt động để cấp bổ sung.';
        return;
      }
      modelSelect.replaceChildren(
        option('', '— Chọn mô hình AI —'),
        ...data.models.map(m => option(
          m.model_id,
          `${m.display_name} (${m.technical_id}) · Hiện có ${fmtUnits(m.effective_entitlement)}`,
        )),
      );
      modelSelect.disabled = false;
      modelHint.textContent = `Hiển thị ${data.models.length} mô hình AI đang khả dụng trong tháng ${display}.`;
    } catch (error) {
      if (error.name === 'AbortError' || seq !== balanceSeq || !modelSelect.isConnected) return;
      modelSelect.replaceChildren(option('', 'Không tải được danh sách mô hình'));
      modelHint.textContent = error.message;
    }
  }

  onUserChange(() => loadModelsForUser(getUserId()));

  formDialog(context, {
    title: 'Cấp bổ sung hạn mức cá nhân',
    description: 'Cấp thêm hạn mức AI cho một cá nhân cụ thể trong tháng hiện tại. Mọi giao dịch đều ghi vào sổ cái chỉ thêm.',
    submit: 'Xác nhận cấp bổ sung',
    fields: [
      periodBanner,
      userFieldNode,
      modelWrapper,
      amountWrapper,
      decisionNumberField,
      decisionDateField,
      approverField,
      fundSourceField,
      noteField,
    ],
    save: async values => {
      const body = buildTransactionBody(values, requestKey);
      const saved = await crtWrite(context, '/crt/grants', { method: 'POST', body });
      return `Đã cấp bổ sung ${fmtUnits(saved.amount)} cho ${saved.beneficiary_display_name} (${saved.beneficiary_code}) theo căn cứ ${saved.decision_number}.`;
    },
  });

  if (presetUser) loadModelsForUser(presetUser.id);
}

// ---------------------------------------------------------------------------
// Dialog 2: Thu hồi (POST /crt/revocations)
// ---------------------------------------------------------------------------

function openRevokeDialog(context, presetUser = null) {
  const { display } = currentMonthInfo();
  const requestKey = generateRequestKey();

  const periodBanner = el(
    'p',
    { class: 'crt-period-banner', role: 'note' },
    `Hiệu lực: tháng ${display} — thu hồi áp dụng trong tháng hiện tại`,
  );

  let userFieldNode;
  let getUserId;
  let onUserChange = () => {};
  if (presetUser) {
    const hiddenUser = el('input', { type: 'hidden', name: 'user_id', value: presetUser.id });
    userFieldNode = el(
      'div',
      { class: 'field' },
      el('label', {}, 'Người bị thu hồi'),
      el('div', { class: 'qta-readonly-box' }, userPickerTitle(presetUser)),
      hiddenUser,
    );
    getUserId = () => presetUser.id;
  } else {
    // FR-CRT-020: picker strictly limited to identified individuals with revocable_max > 0.
    userFieldNode = reference(context, {
      name: 'user_id',
      label: 'Người bị thu hồi',
      resource: '/crt/users',
      query: { revocable_only: 'true' },
      title: userPickerTitle,
      required: true,
    });
    const userSelect = userFieldNode.querySelector('select');
    getUserId = () => userSelect.value;
    onUserChange = handler => userSelect.addEventListener('change', handler);
  }

  const modelWrapper = field({
    name: 'model_id',
    label: 'Mô hình AI',
    options: [['', '— Chọn người bị thu hồi trước —']],
    required: true,
  });
  const modelSelect = modelWrapper.querySelector('select');
  modelSelect.disabled = true;

  const summaryBox = el(
    'div',
    { class: 'crt-summary-box', 'aria-live': 'polite' },
    el('p', { class: 'muted' }, 'Chọn người cụ thể để xem tóm tắt hạn mức và số dư tối đa có thể thu hồi.'),
  );

  const amountWrapper = intField({
    name: 'amount',
    label: `Số lượng thu hồi (${UNIT_LABEL})`,
    value: '',
    min: 1,
    required: true,
    hint: 'Mặc định điền toàn bộ số dư tối đa có thể thu hồi; có thể giảm xuống để thu hồi một phần.',
  });
  const amountInput = amountWrapper.querySelector('input');

  const decisionNumberField = field({
    name: 'decision_number',
    label: 'Số tờ trình / quyết định',
    value: '',
    required: true,
    max: 128,
    hint: 'Bắt buộc (mẫu: QD-TH-2026-01).',
  });
  const decisionDateField = dateField({
    name: 'decision_date',
    label: 'Ngày quyết định (tùy chọn)',
    value: '',
    required: false,
  });
  const approverField = field({
    name: 'approver',
    label: 'Người duyệt (tùy chọn)',
    value: '',
    max: 255,
  });
  const noteField = field({
    name: 'note',
    label: 'Ghi chú (tùy chọn)',
    value: '',
    max: 500,
  });

  let revocableModels = [];
  let balanceSeq = 0;

  function renderSelectedModelSummary() {
    const chosen = revocableModels.find(m => m.model_id === modelSelect.value);
    if (!chosen) {
      summaryBox.replaceChildren(el('p', { class: 'muted' }, 'Chưa có mô hình nào còn số dư có thể thu hồi.'));
      amountInput.value = '';
      return;
    }
    // FR-CRT-021 AC1: pre-fill amount to full revocable_max; editable downward for partial revoke.
    amountInput.value = String(chosen.revocable_max);
    summaryBox.replaceChildren(
      el('h3', { class: 'crt-summary-title' }, `Tóm tắt hạn mức tháng ${display} — ${chosen.display_name}`),
      facts([
        ['Hạn mức cơ sở', fmtUnits(chosen.base_entitlement)],
        ['Đã cấp bổ sung', fmtUnits(chosen.grants_total)],
        ['Đã thu hồi', fmtUnits(chosen.revocations_total)],
        ['Hạn mức hiệu lực', fmtUnits(chosen.effective_entitlement)],
        ['Đã dùng', CONSUMPTION_NOTICE],
        ['Số dư tối đa có thể thu hồi (chưa trừ phần đã dùng)', el('strong', {}, fmtUnits(chosen.revocable_max))],
      ]),
    );
  }

  async function loadRevocableModels(userId) {
    const seq = ++balanceSeq;
    revocableModels = [];
    modelSelect.disabled = true;
    amountInput.value = '';
    if (!userId) {
      modelSelect.replaceChildren(option('', '— Chọn người bị thu hồi trước —'));
      summaryBox.replaceChildren(el('p', { class: 'muted' }, 'Chọn người cụ thể để xem tóm tắt hạn mức và số dư tối đa có thể thu hồi.'));
      return;
    }
    modelSelect.replaceChildren(option('', 'Đang tải số dư…'));
    summaryBox.replaceChildren(el('p', { class: 'muted', role: 'status' }, 'Đang tải số dư khả dụng…'));
    try {
      const data = await crtRead(context, `/crt/users/${encodeURIComponent(userId)}/balances`);
      if (seq !== balanceSeq || !modelSelect.isConnected || !context.current()) return;
      revocableModels = data.models.filter(m => m.revocable_max > 0);
      if (!revocableModels.length) {
        modelSelect.replaceChildren(option('', 'Không còn số dư khả dụng để thu hồi'));
        summaryBox.replaceChildren(el('p', { class: 'muted' }, 'Tài khoản này hiện không còn số dư khả dụng (> 0) trên bất kỳ mô hình nào.'));
        return;
      }
      modelSelect.replaceChildren(
        ...revocableModels.map(m => option(
          m.model_id,
          `${m.display_name} (${m.technical_id}) · Tối đa ${fmtUnits(m.revocable_max)}`,
        )),
      );
      modelSelect.value = revocableModels[0].model_id;
      modelSelect.disabled = false;
      renderSelectedModelSummary();
    } catch (error) {
      if (error.name === 'AbortError' || seq !== balanceSeq || !modelSelect.isConnected) return;
      modelSelect.replaceChildren(option('', 'Không tải được số dư'));
      summaryBox.replaceChildren(el('p', { class: 'alert', role: 'alert' }, error.message));
    }
  }

  onUserChange(() => loadRevocableModels(getUserId()));
  modelSelect.addEventListener('change', renderSelectedModelSummary);

  formDialog(context, {
    title: 'Thu hồi hạn mức cá nhân',
    description: 'Thu hồi toàn bộ hoặc một phần số dư khả dụng của một cá nhân trong tháng hiện tại. Giao dịch chỉ ghi thêm vào sổ cái.',
    submit: 'Xác nhận thu hồi',
    danger: true,
    fields: [
      periodBanner,
      userFieldNode,
      modelWrapper,
      summaryBox,
      amountWrapper,
      decisionNumberField,
      decisionDateField,
      approverField,
      noteField,
    ],
    save: async values => {
      const body = buildTransactionBody(values, requestKey);
      const saved = await crtWrite(context, '/crt/revocations', { method: 'POST', body });
      return `Đã thu hồi ${fmtUnits(saved.amount)} của ${saved.beneficiary_display_name} (${saved.beneficiary_code}) theo căn cứ ${saved.decision_number}.`;
    },
  });

  if (presetUser) loadRevocableModels(presetUser.id);
}

// ---------------------------------------------------------------------------
// Tab 1: Sổ cái giao dịch (#crt / #crt/ledger)
// ---------------------------------------------------------------------------

function formatBasisCell(tx) {
  const parts = [el('strong', {}, tx.decision_number)];
  const meta = [];
  if (tx.decision_date) meta.push(tx.decision_date);
  if (tx.approver) meta.push(`Duyệt: ${tx.approver}`);
  if (tx.fund_source) meta.push(`Nguồn: ${tx.fund_source}`);
  if (tx.note) meta.push(tx.note);
  if (meta.length) parts.push(el('div', { class: 'crt-subtext' }, meta.join(' · ')));
  return el('div', {}, parts);
}

function ledgerTab(context, canGrant, canReclaim) {
  const toolbar = [];
  if (canGrant) toolbar.push(button('Cấp bổ sung', () => openGrantDialog(context), 'primary'));
  if (canReclaim) toolbar.push(button('Thu hồi', () => openRevokeDialog(context), 'danger-outline'));

  const monthFilterId = `crt-ledger-month-${++crtFieldCounter}`;
  const monthInput = el('input', {
    id: monthFilterId,
    name: 'month',
    type: 'month',
  });
  const monthFilter = el('div', { class: 'field' }, el('label', { for: monthFilterId }, 'Tháng (để trống = tất cả)'), monthInput);

  const kindFilter = field({
    name: 'kind',
    label: 'Loại giao dịch',
    options: [['', 'Tất cả'], ['GRANT', 'Cấp bổ sung'], ['REVOKE', 'Thu hồi']],
  });

  const userFilter = reference(context, {
    name: 'user_id',
    label: 'Người thụ hưởng',
    resource: '/crt/users',
    title: userPickerTitle,
    required: false,
  });

  return listing(context, {
    path: '/crt/ledger',
    heading: 'Sổ cái giao dịch cấp / thu hồi hạn mức (chỉ ghi thêm)',
    toolbar,
    filters: [monthFilter, kindFilter, userFilter],
    headers: ['Thời điểm', 'Tháng', 'Loại', 'Người thụ hưởng', 'Đơn vị', 'Mô hình AI', 'Số lượng', 'Căn cứ', 'Người thực hiện'],
    row: tx => [
      dateLabel(tx.created_at),
      el('code', {}, tx.month),
      badge(kindLabels[tx.kind] ?? tx.kind, tx.kind === 'GRANT' ? 'green' : 'amber'),
      el('div', {}, el('strong', {}, tx.beneficiary_display_name), el('div', { class: 'crt-subtext' }, tx.beneficiary_code)),
      el('div', {}, el('code', {}, tx.beneficiary_unit_code), el('div', { class: 'crt-subtext' }, tx.beneficiary_unit_name)),
      el('div', {}, tx.model_display_name, el('div', { class: 'crt-subtext' }, tx.model_technical_id)),
      el('strong', {}, `${tx.kind === 'GRANT' ? '+' : '−'}${fmtUnits(tx.amount)}`),
      formatBasisCell(tx),
      actorLabel(context, tx.actor_id),
    ],
  });
}

// ---------------------------------------------------------------------------
// Tab 2: Số dư cá nhân (#crt/balances)
// ---------------------------------------------------------------------------

function balancesTab(context, canGrant, canReclaim) {
  const { display } = currentMonthInfo();
  const detailArea = el('div', { class: 'crt-balance-detail' });

  let detailSeq = 0;
  async function loadUserBalances(userId) {
    const seq = ++detailSeq;
    selectedBalanceUserId = userId;
    detailArea.replaceChildren(panel('Chi tiết số dư cá nhân', el('p', { class: 'muted', role: 'status' }, 'Đang tải số dư cá nhân…')));
    try {
      const data = await crtRead(context, `/crt/users/${encodeURIComponent(userId)}/balances`);
      if (seq !== detailSeq || !context.current()) return;

      const hasRevocable = data.models.some(m => m.revocable_max > 0);
      const userActions = [];
      if (canGrant) userActions.push(button('Cấp bổ sung cho người này', () => openGrantDialog(context, data.user), 'primary'));
      if (canReclaim && hasRevocable) userActions.push(button('Thu hồi từ người này', () => openRevokeDialog(context, data.user), 'danger-outline'));

      const modelsTable = table(
        ['Mô hình AI', 'Hạn mức cơ sở', 'Đã cấp bổ sung', 'Đã thu hồi', 'Hạn mức hiệu lực', 'Đã dùng', 'Số dư tối đa có thể thu hồi'],
        data.models.map(m => [
          el('div', {}, el('strong', {}, m.display_name),
            el('div', { class: 'crt-subtext' }, `${m.technical_id} · ${m.provider_name} (${providerTypeLabels[m.provider_type] ?? m.provider_type})`)),
          fmtUnits(m.base_entitlement),
          fmtUnits(m.grants_total),
          fmtUnits(m.revocations_total),
          el('strong', {}, fmtUnits(m.effective_entitlement)),
          CONSUMPTION_NOTICE,
          el('strong', {}, fmtUnits(m.revocable_max)),
        ]),
      );

      detailArea.replaceChildren(
        panel(
          `Số dư tháng ${display} — ${data.user.display_name} (${data.user.institutional_code})`,
          facts([
            ['Họ tên', data.user.display_name],
            ['Mã định danh', el('code', {}, data.user.institutional_code)],
            ['Đơn vị chính', `${data.user.primary_unit_code} · ${data.user.primary_unit_name}`],
            ['Kỳ hiệu lực', `Tháng ${display} (tự động làm mới ngày 01)`],
            ['Ghi chú thu hồi', 'Số dư tối đa có thể thu hồi chưa trừ phần đã dùng (chưa tích hợp đo tiêu thụ thực tế).'],
          ]),
          userActions.length > 0 && actions(userActions),
          modelsTable,
        ),
      );
    } catch (error) {
      if (error.name === 'AbortError' || seq !== detailSeq || !context.current()) return;
      const alert = el('div', { class: 'alert', role: 'alert' });
      showError(alert, error);
      detailArea.replaceChildren(panel('Chi tiết số dư cá nhân', alert));
    }
  }

  const usersListing = listing(context, {
    path: '/crt/users',
    heading: 'Danh sách cá nhân đủ điều kiện trong phạm vi',
    filters: [
      field({ name: 'q', label: 'Tìm họ tên, mã hoặc đơn vị', type: 'search', max: 128 }),
      field({
        name: 'revocable_only',
        label: 'Lọc số dư khả dụng',
        options: [['', 'Tất cả cá nhân đang hoạt động'], ['true', 'Chỉ người còn số dư > 0 để thu hồi']],
      }),
    ],
    headers: ['Họ tên', 'Mã định danh', 'Đơn vị', 'Thao tác'],
    row: user => [
      el('div', {}, el('strong', {}, user.display_name), el('div', { class: 'crt-subtext' }, user.username)),
      el('code', {}, user.institutional_code),
      `${user.primary_unit_code} · ${user.primary_unit_name}`,
      button('Xem số dư', () => loadUserBalances(user.id)),
    ],
  });

  if (selectedBalanceUserId) loadUserBalances(selectedBalanceUserId);
  return el('div', { class: 'crt-section-stack' }, usersListing, detailArea);
}

// ---------------------------------------------------------------------------
// Main #crt page entry point
// ---------------------------------------------------------------------------

export async function crtPage(context, tab = 'ledger') {
  syncSessionState(context);
  const canGrant = hasScope(context.caps, 'crt.grant');
  const canReclaim = hasScope(context.caps, 'crt.reclaim');
  const activeTab = Object.hasOwn(tabs, tab) ? tab : 'ledger';

  const nav = el(
    'nav',
    { class: 'tabs', 'aria-label': 'Mục cấp / thu hồi hạn mức' },
    Object.entries(tabs).map(([key, title]) => el(
      'a',
      { href: key === 'ledger' ? '#crt' : `#crt/${key}`, 'aria-current': key === activeTab ? 'page' : undefined },
      title,
    )),
  );

  const strip = budgetStripPanel(context);
  const body = activeTab === 'balances'
    ? balancesTab(context, canGrant, canReclaim)
    : ledgerTab(context, canGrant, canReclaim);

  return [strip, nav, body];
}
