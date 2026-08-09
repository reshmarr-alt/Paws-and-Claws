/* ==========================================================
   PAWS & CLAWS - Front-end interactions
   ========================================================== */

(function () {
  'use strict';

  /* ---------- Mobile sidebar ---------- */
  var sidebar = document.getElementById('sidebar');
  var menuToggle = document.getElementById('menuToggle');
  var overlay = document.getElementById('sidebarOverlay');

  function openSidebar() {
    if (!sidebar) return;
    sidebar.classList.add('open');
    if (overlay) overlay.classList.add('show');
    document.body.classList.add('menu-open');
  }

  function closeSidebar() {
    if (!sidebar) return;
    sidebar.classList.remove('open');
    if (overlay) overlay.classList.remove('show');
    document.body.classList.remove('menu-open');
  }

  if (menuToggle) {
    menuToggle.addEventListener('click', openSidebar);
  }
  if (overlay) {
    overlay.addEventListener('click', closeSidebar);
  }
  if (sidebar) {
    sidebar.querySelectorAll('a').forEach(function (link) {
      link.addEventListener('click', closeSidebar);
    });
  }

  /* ---------- Public mobile nav ---------- */
  var publicToggle = document.getElementById('publicMenuToggle');
  var publicNav = document.getElementById('publicMobileNav');

  if (publicToggle && publicNav) {
    publicToggle.addEventListener('click', function () {
      var expanded = publicToggle.getAttribute('aria-expanded') === 'true';
      publicToggle.setAttribute('aria-expanded', expanded ? 'false' : 'true');
      publicToggle.classList.toggle('open');
      publicNav.classList.toggle('open');
    });
    publicNav.querySelectorAll('a').forEach(function (link) {
      link.addEventListener('click', function () {
        publicNav.classList.remove('open');
        publicToggle.setAttribute('aria-expanded', 'false');
        publicToggle.classList.remove('open');
      });
    });
  }

  /* ---------- Show / hide password ---------- */
  var togglePass = document.getElementById('togglePass');
  if (togglePass) {
    togglePass.addEventListener('click', function () {
      var input = document.getElementById('password');
      var show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      togglePass.classList.toggle('show', show);
      togglePass.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
    });
  }

  /* ---------- Delete confirmations ---------- */
  document.querySelectorAll('form[data-confirm]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      if (!window.confirm(form.getAttribute('data-confirm'))) {
        e.preventDefault();
      }
    });
  });

  /* ---------- Flash auto-dismiss ---------- */
  document.querySelectorAll('.flash').forEach(function (flash) {
    setTimeout(function () {
      flash.style.transition = 'opacity .4s ease, transform .4s ease';
      flash.style.opacity = '0';
      flash.style.transform = 'translateY(-6px)';
      setTimeout(function () { flash.remove(); }, 400);
    }, 5000);
  });

  /* ---------- Bill live total ---------- */
  var billForm = document.getElementById('billForm');
  var billTotal = document.getElementById('billTotal');

  function formatRs(value) {
    return 'Rs ' + value.toLocaleString('en-IN', {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    });
  }

  function updateBillTotal() {
    if (!billForm || !billTotal) return;
    var inputs = billForm.querySelectorAll('.bill-input');
    var total = 0;
    inputs.forEach(function (input) {
      var n = parseFloat(input.value);
      if (!isNaN(n) && n > 0) total += n;
    });
    billTotal.textContent = formatRs(total);
  }

  if (billForm && billTotal) {
    billForm.addEventListener('input', function (e) {
      if (e.target.classList.contains('bill-input')) updateBillTotal();
    });
    updateBillTotal();
  }
})();
