/* ============================================
   POS Django — Main Application JavaScript
   ============================================ */

// --------------- CSRF Token Helper ---------------
function getCookie(name) {
  let cookieValue = null;
  if (document.cookie && document.cookie !== '') {
    const cookies = document.cookie.split(';');
    for (let i = 0; i < cookies.length; i++) {
      const cookie = cookies[i].trim();
      if (cookie.substring(0, name.length + 1) === (name + '=')) {
        cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
        break;
      }
    }
  }
  return cookieValue;
}

const CSRF_TOKEN = getCookie('csrftoken');

// --------------- Debounce Helper ---------------
function debounce(func, wait, immediate) {
  let timeout;
  return function () {
    const context = this;
    const args = arguments;
    const later = function () {
      timeout = null;
      if (!immediate) func.apply(context, args);
    };
    const callNow = immediate && !timeout;
    clearTimeout(timeout);
    timeout = setTimeout(later, wait);
    if (callNow) func.apply(context, args);
  };
}

// --------------- Toast Notification System ---------------
function showToast(message, type = 'success') {
  const toastContainer = document.getElementById('toast-container');
  if (!toastContainer) return;

  const icons = {
    success: 'bi-check-circle-fill',
    error: 'bi-x-circle-fill',
    warning: 'bi-exclamation-triangle-fill',
    info: 'bi-info-circle-fill'
  };

  const colors = {
    success: '#28a745',
    error: '#dc3545',
    warning: '#ffc107',
    info: '#17a2b8'
  };

  const toastId = 'toast-' + Date.now();

  const toastHTML = `
    <div id="${toastId}" class="toast toast-${type}" role="alert" aria-live="assertive" aria-atomic="true"
         style="min-width: 320px; max-width: 420px; border: none; border-left: 4px solid ${colors[type]}; 
                border-radius: 8px; box-shadow: 0 8px 24px rgba(0,0,0,0.12); margin-bottom: 8px;">
      <div class="toast-body d-flex align-items-center gap-2" style="padding: 14px 16px;">
        <i class="bi ${icons[type]}" style="font-size: 1.15rem; color: ${colors[type]}; flex-shrink: 0;"></i>
        <span style="flex: 1; font-size: 0.875rem; font-weight: 500;">${escapeHtml(message)}</span>
        <button type="button" class="btn-close btn-close-sm" data-bs-dismiss="toast" aria-label="Close"
                style="font-size: 0.7rem; padding: 4px;"></button>
      </div>
    </div>
  `;

  toastContainer.insertAdjacentHTML('beforeend', toastHTML);

  const toastEl = document.getElementById(toastId);

  if (typeof bootstrap !== 'undefined' && bootstrap.Toast) {
    const toast = new bootstrap.Toast(toastEl, { delay: 4000 });
    toast.show();
    toastEl.addEventListener('hidden.bs.toast', function () {
      toastEl.remove();
    });
  } else {
    toastEl.style.opacity = '1';
    toastEl.style.transition = 'opacity 0.3s ease';
    setTimeout(function () {
      toastEl.style.opacity = '0';
      setTimeout(function () {
        toastEl.remove();
      }, 300);
    }, 4000);
  }
}

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

// --------------- Confirmation Modal ---------------
function showConfirmModal(title, message, onConfirm, options = {}) {
  const modalId = 'confirmModal-' + Date.now();
  const confirmBtnText = options.confirmText || 'Confirm';
  const cancelBtnText = options.cancelText || 'Cancel';
  const confirmBtnClass = options.confirmClass || 'btn-danger';

  const modalHTML = `
    <div class="modal fade" id="${modalId}" tabindex="-1" aria-labelledby="${modalId}Label" aria-hidden="true">
      <div class="modal-dialog modal-dialog-centered">
        <div class="modal-content">
          <div class="modal-header">
            <h5 class="modal-title" id="${modalId}Label">${escapeHtml(title)}</h5>
            <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
          </div>
          <div class="modal-body">
            <p style="margin: 0; color: var(--text-secondary);">${escapeHtml(message)}</p>
          </div>
          <div class="modal-footer">
            <button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">${cancelBtnText}</button>
            <button type="button" class="btn ${confirmBtnClass}" id="${modalId}-confirm">${confirmBtnText}</button>
          </div>
        </div>
      </div>
    </div>
  `;

  document.body.insertAdjacentHTML('beforeend', modalHTML);

  const modalEl = document.getElementById(modalId);
  let modal;

  if (typeof bootstrap !== 'undefined' && bootstrap.Modal) {
    modal = new bootstrap.Modal(modalEl);
    modal.show();
  } else {
    modalEl.classList.add('show');
    modalEl.style.display = 'block';
    document.body.classList.add('modal-open');
  }

  const confirmBtn = document.getElementById(modalId + '-confirm');
  confirmBtn.addEventListener('click', function () {
    if (typeof onConfirm === 'function') {
      onConfirm();
    }
    if (modal && modal.hide) {
      modal.hide();
    } else {
      modalEl.classList.remove('show');
      modalEl.style.display = 'none';
      document.body.classList.remove('modal-open');
    }
    setTimeout(function () {
      modalEl.remove();
    }, 300);
  });

  modalEl.addEventListener('hidden.bs.modal', function () {
    modalEl.remove();
  });

  modalEl.addEventListener('click', function (e) {
    if (e.target === modalEl) {
      if (modal && modal.hide) {
        modal.hide();
      } else {
        modalEl.classList.remove('show');
        modalEl.style.display = 'none';
        document.body.classList.remove('modal-open');
      }
      setTimeout(function () {
        modalEl.remove();
      }, 300);
    }
  });
}

// --------------- Dark Mode Toggle ---------------
function toggleDarkMode() {
  const body = document.body;
  const isDark = body.getAttribute('data-theme') === 'dark';

  if (isDark) {
    body.removeAttribute('data-theme');
    localStorage.setItem('theme', 'light');
  } else {
    body.setAttribute('data-theme', 'dark');
    localStorage.setItem('theme', 'dark');
  }

  const icon = document.querySelector('.theme-toggle-icon');
  if (icon) {
    icon.className = isDark ? 'bi bi-moon-fill theme-toggle-icon' : 'bi bi-sun-fill theme-toggle-icon';
  }

  showToast(isDark ? 'Light mode enabled' : 'Dark mode enabled', 'info');
}

function applySavedTheme() {
  const savedTheme = localStorage.getItem('theme');
  if (savedTheme === 'dark') {
    document.body.setAttribute('data-theme', 'dark');
  }

  const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
  if (!savedTheme && prefersDark) {
    document.body.setAttribute('data-theme', 'dark');
  }
}

// --------------- Sidebar Toggle ---------------
function toggleSidebar() {
  const body = document.body;
  body.classList.toggle('sidebar-collapsed');
  const isCollapsed = body.classList.contains('sidebar-collapsed');
  localStorage.setItem('sidebarCollapsed', isCollapsed ? 'true' : 'false');
}

function toggleMobileSidebar() {
  const sidebar = document.querySelector('.sidebar');
  const overlay = document.querySelector('.sidebar-overlay');

  if (sidebar) {
    sidebar.classList.toggle('show');
  }
  if (overlay) {
    overlay.classList.toggle('show');
  }
}

function applySavedSidebar() {
  const savedState = localStorage.getItem('sidebarCollapsed');
  if (savedState === 'true') {
    document.body.classList.add('sidebar-collapsed');
  }
}

// --------------- Loading Overlay ---------------
function showLoading(text = 'Loading...') {
  let overlay = document.getElementById('loading-overlay');

  if (!overlay) {
    overlay = document.createElement('div');
    overlay.id = 'loading-overlay';
    overlay.className = 'spinner-overlay';
    overlay.innerHTML = `
      <div class="spinner"></div>
      <span class="spinner-text">${escapeHtml(text)}</span>
    `;
    document.body.appendChild(overlay);
  } else {
    overlay.querySelector('.spinner-text').textContent = text;
    overlay.style.display = 'flex';
  }
}

function hideLoading() {
  const overlay = document.getElementById('loading-overlay');
  if (overlay) {
    overlay.style.display = 'none';
  }
}

// --------------- Format Currency ---------------
function formatCurrency(amount, currencyCode = 'LKR') {
  const num = parseFloat(amount);
  if (isNaN(num)) return currencyCode + ' 0.00';

  const formatted = num.toLocaleString('en-LK', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2
  });

  return currencyCode + ' ' + formatted;
}

function parseCurrencyValue(str) {
  if (!str) return 0;
  const cleaned = String(str).replace(/[^0-9.\-]/g, '');
  return parseFloat(cleaned) || 0;
}

// --------------- Keyboard Shortcuts ---------------
function initKeyboardShortcuts() {
  document.addEventListener('keydown', function (e) {
    const activeTag = document.activeElement ? document.activeElement.tagName.toLowerCase() : '';
    const isInputFocused = activeTag === 'input' || activeTag === 'textarea' || activeTag === 'select';

    if (e.key === 'F1') {
      e.preventDefault();
      window.location.href = '/pos/';
    }

    if (e.key === 'F2') {
      e.preventDefault();
      const searchInput = document.querySelector('.navbar-search input, #search-input, [data-search]');
      if (searchInput) {
        searchInput.focus();
        searchInput.select();
      }
    }

    if (e.key === 'F9') {
      e.preventDefault();
      const payBtn = document.querySelector('.pos-pay-btn, #pay-btn');
      if (payBtn) {
        payBtn.click();
      }
    }

    if (e.key === 'Escape') {
      const openModals = document.querySelectorAll('.modal.show');
      openModals.forEach(function (modal) {
        const bsModal = bootstrap.Modal.getInstance(modal);
        if (bsModal) {
          bsModal.hide();
        }
      });

      const sidebar = document.querySelector('.sidebar');
      if (sidebar && sidebar.classList.contains('show')) {
        toggleMobileSidebar();
      }
    }

    if (e.ctrlKey && e.key === '/') {
      e.preventDefault();
      const searchInput = document.querySelector('.navbar-search input, #search-input, [data-search]');
      if (searchInput) {
        searchInput.focus();
        searchInput.select();
      }
    }

    if (e.ctrlKey && e.shiftKey && e.key === 'L') {
      e.preventDefault();
      toggleDarkMode();
    }

    if (e.altKey && e.key === '1') {
      e.preventDefault();
      window.location.href = '/';
    }

    if (e.altKey && e.key === '2') {
      e.preventDefault();
      window.location.href = '/pos/';
    }

    if (e.altKey && e.key === '3') {
      e.preventDefault();
      window.location.href = '/products/';
    }

    if (e.altKey && e.key === '4') {
      e.preventDefault();
      window.location.href = '/orders/';
    }
  });
}

// --------------- POS Cart Management (Client-Side) ---------------
let posCart = [];

function posAddProduct(product) {
  const existing = posCart.find(function (item) {
    return item.id === product.id;
  });

  if (existing) {
    existing.qty += 1;
  } else {
    posCart.push({
      id: product.id,
      name: product.name,
      price: parseFloat(product.price),
      qty: 1,
      image: product.image || '',
      stock: product.stock || 0
    });
  }

  renderPosCart();
  showToast(product.name + ' added to cart', 'success');
}

function posRemoveProduct(productId) {
  posCart = posCart.filter(function (item) {
    return item.id !== productId;
  });
  renderPosCart();
}

function posUpdateQty(productId, newQty) {
  const item = posCart.find(function (i) {
    return i.id === productId;
  });
  if (!item) return;

  if (newQty <= 0) {
    posRemoveProduct(productId);
    return;
  }

  if (item.stock && newQty > item.stock) {
    showToast('Only ' + item.stock + ' items in stock', 'warning');
    return;
  }

  item.qty = newQty;
  renderPosCart();
}

function posGetSubtotal() {
  return posCart.reduce(function (sum, item) {
    return sum + (item.price * item.qty);
  }, 0);
}

function posGetTotal(qty) {
  return posGetSubtotal();
}

function posClearCart() {
  posCart = [];
  renderPosCart();
}

function posGetItemCount() {
  return posCart.reduce(function (sum, item) {
    return sum + item.qty;
  }, 0);
}

function renderPosCart() {
  const cartItemsEl = document.getElementById('pos-cart-items');
  const cartCountEl = document.getElementById('pos-cart-count');
  const cartSubtotalEl = document.getElementById('pos-cart-subtotal');
  const cartTotalEl = document.getElementById('pos-cart-total');
  const cartEmptyEl = document.getElementById('pos-cart-empty');
  const payBtn = document.getElementById('pay-btn');

  if (cartCountEl) {
    cartCountEl.textContent = posGetItemCount();
  }

  if (posCart.length === 0) {
    if (cartItemsEl) cartItemsEl.innerHTML = '';
    if (cartEmptyEl) cartEmptyEl.style.display = 'flex';
    if (cartItemsEl) cartItemsEl.style.display = 'none';
    if (payBtn) payBtn.disabled = true;
  } else {
    if (cartEmptyEl) cartEmptyEl.style.display = 'none';
    if (cartItemsEl) cartItemsEl.style.display = 'block';
    if (payBtn) payBtn.disabled = false;

    if (cartItemsEl) {
      let html = '';
      posCart.forEach(function (item) {
        const itemTotal = item.price * item.qty;
        html += `
          <div class="pos-cart-item" data-id="${item.id}">
            <div class="pos-cart-item-info">
              <div class="pos-cart-item-name">${escapeHtml(item.name)}</div>
              <div class="pos-cart-item-price">${formatCurrency(item.price)}</div>
            </div>
            <div class="pos-cart-item-qty">
              <button type="button" onclick="posUpdateQty(${item.id}, ${item.qty - 1})" aria-label="Decrease">−</button>
              <span>${item.qty}</span>
              <button type="button" onclick="posUpdateQty(${item.id}, ${item.qty + 1})" aria-label="Increase">+</button>
            </div>
            <div class="pos-cart-item-total">${formatCurrency(itemTotal)}</div>
            <button type="button" class="pos-cart-item-remove" onclick="posRemoveProduct(${item.id})" aria-label="Remove">
              <i class="bi bi-x"></i>
            </button>
          </div>
        `;
      });
      cartItemsEl.innerHTML = html;
    }
  }

  const subtotal = posGetSubtotal();
  if (cartSubtotalEl) cartSubtotalEl.textContent = formatCurrency(subtotal);
  if (cartTotalEl) cartTotalEl.textContent = formatCurrency(subtotal);

  const paymentAmountInput = document.getElementById('payment-amount');
  if (paymentAmountInput) {
    paymentAmountInput.value = '';
    paymentAmountInput.placeholder = formatCurrency(subtotal);
  }

  updatePaymentChange();
}

// --------------- POS Payment Handling ---------------
function selectPaymentMethod(method) {
  document.querySelectorAll('.pos-payment-method').forEach(function (el) {
    el.classList.remove('active');
  });

  const selected = document.querySelector(`.pos-payment-method[data-method="${method}"]`);
  if (selected) {
    selected.classList.add('active');
  }

  const paymentAmountInput = document.getElementById('payment-amount');
  if (paymentAmountInput && method === 'cash') {
    paymentAmountInput.focus();
  }
}

function updatePaymentChange() {
  const paymentAmountInput = document.getElementById('payment-amount');
  const changeEl = document.getElementById('payment-change-value');
  const total = posGetSubtotal();

  if (!paymentAmountInput || !changeEl) return;

  const paid = parseCurrencyValue(paymentAmountInput.value);
  const change = paid - total;

  if (paid >= total) {
    changeEl.textContent = formatCurrency(change);
    changeEl.style.color = 'var(--success)';
  } else {
    changeEl.textContent = formatCurrency(0);
    changeEl.style.color = 'var(--text-muted)';
  }
}

function processPayment() {
  if (posCart.length === 0) {
    showToast('Cart is empty', 'warning');
    return;
  }

  const activeMethod = document.querySelector('.pos-payment-method.active');
  const method = activeMethod ? activeMethod.dataset.method : 'cash';
  const total = posGetSubtotal();

  if (method === 'cash') {
    const paymentAmountInput = document.getElementById('payment-amount');
    const paid = paymentAmountInput ? parseCurrencyValue(paymentAmountInput.value) : 0;

    if (paid < total) {
      showToast('Insufficient payment amount', 'error');
      if (paymentAmountInput) paymentAmountInput.focus();
      return;
    }
  }

  showConfirmModal(
    'Confirm Payment',
    'Process ' + method.toUpperCase() + ' payment of ' + formatCurrency(total) + '?',
    function () {
      submitOrder(method);
    },
    { confirmText: 'Process Payment', confirmClass: 'btn-success' }
  );
}

function submitOrder(paymentMethod) {
  showLoading('Processing payment...');

  const orderItems = posCart.map(function (item) {
    return {
      product_id: item.id,
      quantity: item.qty,
      unit_price: item.price,
      total: item.price * item.qty
    };
  });

  const total = posGetSubtotal();
  const paymentAmountInput = document.getElementById('payment-amount');
  const paid = parseCurrencyValue(paymentAmountInput ? paymentAmountInput.value : total);
  const change = Math.max(0, paid - total);

  const payload = {
    payment_method: paymentMethod,
    total: total,
    amount_paid: paid,
    change: change,
    items: orderItems
  };

  fetch('/api/orders/create/', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': CSRF_TOKEN
    },
    body: JSON.stringify(payload)
  })
    .then(function (response) {
      if (!response.ok) {
        throw new Error('Network response was not ok');
      }
      return response.json();
    })
    .then(function (data) {
      hideLoading();
      posClearCart();
      showToast('Order #' + (data.order_number || data.id || '') + ' completed successfully!', 'success');

      if (data.receipt_url) {
        window.open(data.receipt_url, '_blank', 'width=400,height=600');
      }
    })
    .catch(function (error) {
      hideLoading();
      showToast('Payment failed: ' + error.message, 'error');
    });
}

// --------------- POS Product Search ---------------
function initPosSearch() {
  const searchInput = document.getElementById('pos-search');
  if (!searchInput) return;

  const handler = debounce(function () {
    const query = searchInput.value.toLowerCase().trim();
    const productCards = document.querySelectorAll('.pos-product-card');

    productCards.forEach(function (card) {
      const name = (card.dataset.name || '').toLowerCase();
      const barcode = (card.dataset.barcode || '').toLowerCase();

      if (!query || name.includes(query) || barcode.includes(query)) {
        card.style.display = '';
      } else {
        card.style.display = 'none';
      }
    });
  }, 250);

  searchInput.addEventListener('input', handler);
}

// --------------- POS Category Filter ---------------
function filterByCategory(categoryId) {
  const buttons = document.querySelectorAll('.pos-category-btn');
  buttons.forEach(function (btn) {
    btn.classList.remove('active');
    if (btn.dataset.category === String(categoryId) || (categoryId === 'all' && btn.dataset.category === 'all')) {
      btn.classList.add('active');
    }
  });

  const productCards = document.querySelectorAll('.pos-product-card');
  productCards.forEach(function (card) {
    if (categoryId === 'all' || card.dataset.category === String(categoryId)) {
      card.style.display = '';
    } else {
      card.style.display = 'none';
    }
  });
}

// --------------- General AJAX Helper ---------------
function apiRequest(url, options = {}) {
  const defaults = {
    method: 'GET',
    headers: {
      'X-CSRFToken': CSRF_TOKEN,
      'Content-Type': 'application/json'
    }
  };

  const config = Object.assign({}, defaults, options);
  if (!options.headers) {
    config.headers = defaults.headers;
  }

  return fetch(url, config)
    .then(function (response) {
      if (!response.ok) {
        return response.json().then(function (err) {
          throw err;
        }).catch(function () {
          throw new Error('Request failed with status ' + response.status);
        });
      }
      return response.json();
    });
}

// --------------- Data Table Search ---------------
function initDataTablesSearch() {
  const searchInputs = document.querySelectorAll('[data-table-search]');
  searchInputs.forEach(function (input) {
    const targetId = input.dataset.tableSearch;
    const table = document.getElementById(targetId);
    if (!table) return;

    const handler = debounce(function () {
      const query = input.value.toLowerCase();
      const rows = table.querySelectorAll('tbody tr');

      rows.forEach(function (row) {
        const text = row.textContent.toLowerCase();
        row.style.display = text.includes(query) ? '' : 'none';
      });
    }, 300);

    input.addEventListener('input', handler);
  });
}

// --------------- Quantity Input Controls ---------------
function initQuantityInputs() {
  document.querySelectorAll('.quantity-input-group').forEach(function (group) {
    const input = group.querySelector('input');
    const decreaseBtn = group.querySelector('button:first-child');
    const increaseBtn = group.querySelector('button:last-child');
    const min = parseInt(input.min) || 0;
    const max = parseInt(input.max) || 9999;

    if (decreaseBtn) {
      decreaseBtn.addEventListener('click', function () {
        const current = parseInt(input.value) || 0;
        if (current > min) {
          input.value = current - 1;
          input.dispatchEvent(new Event('change', { bubbles: true }));
        }
      });
    }

    if (increaseBtn) {
      increaseBtn.addEventListener('click', function () {
        const current = parseInt(input.value) || 0;
        if (current < max) {
          input.value = current + 1;
          input.dispatchEvent(new Event('change', { bubbles: true }));
        }
      });
    }
  });
}

// --------------- Auto-Close Alerts ---------------
function initAutoCloseAlerts() {
  document.querySelectorAll('.alert-dismissible').forEach(function (alert) {
    setTimeout(function () {
      const bsAlert = typeof bootstrap !== 'undefined' ? bootstrap.Alert.getOrCreateInstance(alert) : null;
      if (bsAlert) {
        bsAlert.close();
      } else {
        alert.style.opacity = '0';
        alert.style.transition = 'opacity 0.3s ease';
        setTimeout(function () {
          alert.remove();
        }, 300);
      }
    }, 5000);
  });
}

// --------------- Copy to Clipboard ---------------
function copyToClipboard(text) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(function () {
      showToast('Copied to clipboard', 'success');
    }).catch(function () {
      fallbackCopy(text);
    });
  } else {
    fallbackCopy(text);
  }
}

function fallbackCopy(text) {
  const textarea = document.createElement('textarea');
  textarea.value = text;
  textarea.style.position = 'fixed';
  textarea.style.opacity = '0';
  document.body.appendChild(textarea);
  textarea.select();
  try {
    document.execCommand('copy');
    showToast('Copied to clipboard', 'success');
  } catch (err) {
    showToast('Failed to copy', 'error');
  }
  document.body.removeChild(textarea);
}

// --------------- Date Formatting ---------------
function formatDate(dateStr) {
  if (!dateStr) return '';
  const d = new Date(dateStr);
  if (isNaN(d.getTime())) return dateStr;

  const day = String(d.getDate()).padStart(2, '0');
  const month = String(d.getMonth() + 1).padStart(2, '0');
  const year = d.getFullYear();
  return day + '/' + month + '/' + year;
}

function formatDateTime(dateStr) {
  if (!dateStr) return '';
  const d = new Date(dateStr);
  if (isNaN(d.getTime())) return dateStr;

  const day = String(d.getDate()).padStart(2, '0');
  const month = String(d.getMonth() + 1).padStart(2, '0');
  const year = d.getFullYear();
  const hours = String(d.getHours()).padStart(2, '0');
  const minutes = String(d.getMinutes()).padStart(2, '0');
  return day + '/' + month + '/' + year + ' ' + hours + ':' + minutes;
}

function timeAgo(dateStr) {
  const now = new Date();
  const d = new Date(dateStr);
  const seconds = Math.floor((now - d) / 1000);

  if (seconds < 60) return 'just now';
  if (seconds < 3600) return Math.floor(seconds / 60) + 'm ago';
  if (seconds < 86400) return Math.floor(seconds / 3600) + 'h ago';
  if (seconds < 604800) return Math.floor(seconds / 86400) + 'd ago';
  return formatDate(dateStr);
}

// --------------- Print Receipt ---------------
function printReceipt(html) {
  const printWindow = window.open('', '_blank', 'width=400,height=600');
  if (!printWindow) {
    showToast('Pop-up blocked. Please allow pop-ups for printing.', 'warning');
    return;
  }

  printWindow.document.write(`
    <!DOCTYPE html>
    <html>
    <head>
      <title>Receipt</title>
      <style>
        body { font-family: 'Courier New', Courier, monospace; font-size: 12px; line-height: 1.4; padding: 20px; max-width: 300px; margin: 0 auto; }
        .receipt-header { text-align: center; border-bottom: 1px dashed #000; padding-bottom: 10px; margin-bottom: 8px; }
        .store-name { font-size: 16px; font-weight: 700; }
        .receipt-row { display: flex; justify-content: space-between; }
        .receipt-items { border-top: 1px dashed #000; border-bottom: 1px dashed #000; padding: 8px 0; margin: 8px 0; }
        .receipt-item { display: flex; justify-content: space-between; margin-bottom: 4px; }
        .receipt-totals { margin-top: 8px; }
        .receipt-footer { text-align: center; margin-top: 12px; padding-top: 10px; border-top: 1px dashed #000; }
        @media print { body { padding: 0; } }
      </style>
    </head>
    <body>
      ${html}
      <script>window.onload = function() { window.print(); window.close(); }<\/script>
    </body>
    </html>
  `);
  printWindow.document.close();
}

// --------------- Form Validation Helper ---------------
function validateRequired(formEl) {
  let isValid = true;
  const requiredFields = formEl.querySelectorAll('[required]');

  requiredFields.forEach(function (field) {
    field.style.borderColor = '';
    if (!field.value || !field.value.trim()) {
      field.style.borderColor = 'var(--danger)';
      isValid = false;
    }
  });

  if (!isValid) {
    showToast('Please fill in all required fields', 'warning');
  }

  return isValid;
}

// --------------- Image Preview ---------------
function initImagePreview() {
  document.querySelectorAll('[data-preview]').forEach(function (input) {
    const targetId = input.dataset.preview;
    const previewEl = document.getElementById(targetId);
    if (!previewEl) return;

    input.addEventListener('change', function (e) {
      const file = e.target.files[0];
      if (!file) return;

      if (!file.type.startsWith('image/')) {
        showToast('Please select an image file', 'warning');
        return;
      }

      const reader = new FileReader();
      reader.onload = function (ev) {
        previewEl.src = ev.target.result;
        previewEl.style.display = 'block';
      };
      reader.readAsDataURL(file);
    });
  });
}

// --------------- Number Formatting ---------------
function formatNumber(num, decimals = 2) {
  const n = parseFloat(num);
  if (isNaN(n)) return '0';
  return n.toLocaleString('en', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals
  });
}

function formatCompact(num) {
  const n = parseFloat(num);
  if (isNaN(n)) return '0';
  if (n >= 1000000) return (n / 1000000).toFixed(1) + 'M';
  if (n >= 1000) return (n / 1000).toFixed(1) + 'K';
  return n.toString();
}

// --------------- Stock Badge Helper ---------------
function getStockBadgeClass(qty) {
  if (qty <= 0) return 'badge-stock-out';
  if (qty <= 10) return 'badge-stock-low';
  return 'badge-stock-in';
}

function getStockLabel(qty) {
  if (qty <= 0) return 'Out of Stock';
  if (qty <= 10) return 'Low Stock';
  return 'In Stock';
}

// --------------- Status Badge Helpers ---------------
function getOrderStatusBadge(status) {
  const map = {
    'pending': 'bg-warning text-dark',
    'completed': 'bg-success',
    'cancelled': 'bg-danger',
    'refunded': 'bg-info',
    'processing': 'bg-primary'
  };
  return map[status] || 'bg-secondary';
}

function getPaymentStatusBadge(status) {
  const map = {
    'paid': 'bg-success',
    'unpaid': 'bg-danger',
    'partial': 'bg-warning text-dark',
    'refunded': 'bg-info'
  };
  return map[status] || 'bg-secondary';
}

// --------------- Delete Confirmation Helper ---------------
function confirmDelete(name, deleteUrl, callback) {
  showConfirmModal(
    'Delete Confirmation',
    'Are you sure you want to delete "' + name + '"? This action cannot be undone.',
    function () {
      showLoading('Deleting...');
      apiRequest(deleteUrl, { method: 'DELETE' })
        .then(function () {
          hideLoading();
          showToast(name + ' deleted successfully', 'success');
          if (typeof callback === 'function') {
            callback();
          }
        })
        .catch(function (error) {
          hideLoading();
          showToast('Delete failed: ' + (error.message || 'Unknown error'), 'error');
        });
    },
    {
      confirmText: 'Delete',
      confirmClass: 'btn-danger'
    }
  );
}

// --------------- Status Toggle Helper ---------------
function toggleStatus(url, newStatus, itemName) {
  showConfirmModal(
    'Update Status',
    'Change status of "' + itemName + '" to ' + newStatus + '?',
    function () {
      showLoading('Updating...');
      apiRequest(url, {
        method: 'PATCH',
        body: JSON.stringify({ is_active: newStatus === 'active' })
      })
        .then(function () {
          hideLoading();
          showToast(itemName + ' status updated', 'success');
          setTimeout(function () {
            location.reload();
          }, 1000);
        })
        .catch(function (error) {
          hideLoading();
          showToast('Update failed: ' + (error.message || 'Unknown error'), 'error');
        });
    }
  );
}

// --------------- Initialize Application ---------------
document.addEventListener('DOMContentLoaded', function () {
  applySavedTheme();
  applySavedSidebar();
  initKeyboardShortcuts();
  initPosSearch();
  initDataTablesSearch();
  initQuantityInputs();
  initAutoCloseAlerts();
  initImagePreview();

  const sidebarOverlay = document.querySelector('.sidebar-overlay');
  if (sidebarOverlay) {
    sidebarOverlay.addEventListener('click', toggleMobileSidebar);
  }

  const paymentAmountInput = document.getElementById('payment-amount');
  if (paymentAmountInput) {
    paymentAmountInput.addEventListener('input', updatePaymentChange);
  }

  document.querySelectorAll('.pos-payment-method').forEach(function (btn) {
    btn.addEventListener('click', function () {
      selectPaymentMethod(this.dataset.method);
    });
  });

  document.querySelectorAll('.pos-product-card:not(.out-of-stock)').forEach(function (card) {
    card.addEventListener('click', function () {
      const product = {
        id: parseInt(this.dataset.id),
        name: this.dataset.name,
        price: this.dataset.price,
        stock: parseInt(this.dataset.stock) || 0,
        image: this.dataset.image || ''
      };
      posAddProduct(product);
    });
  });

  const defaultPaymentMethod = document.querySelector('.pos-payment-method[data-method="cash"]');
  if (defaultPaymentMethod) {
    defaultPaymentMethod.classList.add('active');
  }

  if (typeof bootstrap !== 'undefined') {
    const tooltipTriggers = document.querySelectorAll('[data-bs-toggle="tooltip"]');
    tooltipTriggers.forEach(function (el) {
      new bootstrap.Tooltip(el);
    });

    const toastElList = document.querySelectorAll('.toast');
    toastElList.forEach(function (toastEl) {
      new bootstrap.Toast(toastEl);
    });
  }

  renderPosCart();
});
