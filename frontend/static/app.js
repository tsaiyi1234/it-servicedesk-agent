// IT ServiceDesk Frontend JavaScript

// 狀態標籤轉換 (供 Jinja2 過濾器使用，這裡提供前端對應)
const STATUS_LABELS = {
    'open': '待處理',
    'in_progress': '處理中',
    'pending_user': '等待用戶',
    'pending_vendor': '等待廠商',
    'resolved': '已解決',
    'closed': '已關閉',
    'cancelled': '已取消'
};

const STATUS_CLASSES = {
    'open': 'badge-status-open',
    'in_progress': 'badge-status-in_progress',
    'pending_user': 'badge-status-pending_user',
    'pending_vendor': 'badge-status-pending_vendor',
    'resolved': 'badge-status-resolved',
    'closed': 'badge-status-closed',
    'cancelled': 'badge-status-cancelled'
};

const PRIORITY_LABELS = {
    'low': '低',
    'medium': '中',
    'high': '高',
    'critical': '緊急'
};

const PRIORITY_CLASSES = {
    'low': 'badge-priority-low',
    'medium': 'badge-priority-medium',
    'high': 'badge-priority-high',
    'critical': 'badge-priority-critical'
};

// 全域工具函數
window.ServiceDesk = {
    statusLabel: (status) => STATUS_LABELS[status] || status,
    statusClass: (status) => STATUS_CLASSES[status] || 'bg-secondary',
    priorityLabel: (p) => PRIORITY_LABELS[p] || p,
    priorityClass: (p) => PRIORITY_CLASSES[p] || 'bg-secondary',
    formatDate: (iso) => iso ? iso.slice(0, 19).replace('T', ' ') : '',
    formatDateTime: (iso) => iso ? new Date(iso).toLocaleString('zh-TW') : ''
};

// 表單驗證增強
document.addEventListener('DOMContentLoaded', function() {
    // Bootstrap 表單驗證
    const forms = document.querySelectorAll('form[novalidate]');
    forms.forEach(form => {
        form.addEventListener('submit', function(e) {
            if (!form.checkValidity()) {
                e.preventDefault();
                e.stopPropagation();
            }
            form.classList.add('was-validated');
        });
    });

    // 自動聚焦第一個錯誤欄位
    const firstInvalid = document.querySelector('.is-invalid');
    if (firstInvalid) firstInvalid.focus();

    // 工具提示初始化
    const tooltips = document.querySelectorAll('[data-bs-toggle="tooltip"]');
    tooltips.forEach(t => new bootstrap.Tooltip(t));

    // 確認對話框
    document.querySelectorAll('[data-confirm]').forEach(el => {
        el.addEventListener('click', function(e) {
            if (!confirm(this.dataset.confirm || '確定要執行此操作？')) {
                e.preventDefault();
            }
        });
    });
});

// API 請求封裝
window.api = {
    async get(url, params) {
        const search = params ? '?' + new URLSearchParams(params).toString() : '';
        const resp = await fetch(url + search);
        if (!resp.ok) throw new Error(await resp.text());
        return resp.json();
    },
    async post(url, data) {
        const resp = await fetch(url, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(data)
        });
        if (!resp.ok) throw new Error(await resp.text());
        return resp.json();
    },
    async patch(url, data) {
        const resp = await fetch(url, {
            method: 'PATCH',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(data)
        });
        if (!resp.ok) throw new Error(await resp.text());
        return resp.json();
    }
};

// 通知提示
window.showToast = function(message, type = 'info') {
    const container = document.getElementById('toastContainer') || createToastContainer();
    const toast = document.createElement('div');
    toast.className = `toast align-items-center text-white bg-${type} border-0`;
    toast.setAttribute('role', 'alert');
    toast.innerHTML = `
        <div class="d-flex">
            <div class="toast-body">${message}</div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
        </div>
    `;
    container.appendChild(toast);
    new bootstrap.Toast(toast, {delay: 3000}).show();
    toast.addEventListener('hidden.bs.toast', () => toast.remove());
};

function createToastContainer() {
    const div = document.createElement('div');
    div.id = 'toastContainer';
    div.className = 'toast-container position-fixed bottom-0 end-0 p-3';
    div.style.zIndex = '9999';
    document.body.appendChild(div);
    return div;
}

// 載入狀態
window.setLoading = function(btn, loading) {
    if (loading) {
        btn.dataset.originalText = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>處理中...';
    } else {
        btn.disabled = false;
        btn.innerHTML = btn.dataset.originalText || btn.innerHTML;
    }
};