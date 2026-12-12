/* ClubFlow client-side interactivity (Vanilla JS) */

(function () {
  "use strict";

  // Mobile sidebar toggle
  const sidebar = document.getElementById("cf-sidebar");
  const mobileMenuBtn = document.getElementById("cf-mobile-menu-btn");
  if (mobileMenuBtn && sidebar) {
    mobileMenuBtn.addEventListener("click", function () {
      sidebar.classList.toggle("is-open");
    });
    document.addEventListener("click", function (e) {
      if (
        sidebar.classList.contains("is-open") &&
        !sidebar.contains(e.target) &&
        !mobileMenuBtn.contains(e.target)
      ) {
        sidebar.classList.remove("is-open");
      }
    });
  }

  // Profile dropdown toggle
  const userMenuBtn = document.getElementById("cf-user-menu-btn");
  const userDropdown = document.getElementById("cf-user-dropdown");
  if (userMenuBtn && userDropdown) {
    userMenuBtn.addEventListener("click", function (e) {
      e.stopPropagation();
      userDropdown.classList.toggle("is-open");
    });
    document.addEventListener("click", function (e) {
      if (!userDropdown.contains(e.target) && !userMenuBtn.contains(e.target)) {
        userDropdown.classList.remove("is-open");
      }
    });
  }

  // Show/Hide password toggles
  document.querySelectorAll("[data-toggle-password]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const targetId = btn.getAttribute("data-toggle-password");
      const input = document.getElementById(targetId);
      if (!input) return;
      const isHidden = input.type === "password";
      input.type = isHidden ? "text" : "password";
      btn.textContent = isHidden ? "Hide" : "Show";
    });
  });

  // Modal helpers
  window.openModal = function (id) {
    const el = document.getElementById(id);
    if (el) {
      el.classList.add("is-open");
      if (userDropdown) userDropdown.classList.remove("is-open");
    }
  };

  window.closeModal = function (id) {
    const el = document.getElementById(id);
    if (el) el.classList.remove("is-open");
  };

  document.querySelectorAll("[data-open-modal]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      window.openModal(btn.getAttribute("data-open-modal"));
    });
  });

  document.querySelectorAll("[data-close-modal]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      window.closeModal(btn.getAttribute("data-close-modal"));
    });
  });

  document.querySelectorAll(".cf-modal-backdrop").forEach(function (backdrop) {
    backdrop.addEventListener("click", function (e) {
      if (e.target === backdrop) {
        backdrop.classList.remove("is-open");
      }
    });
  });

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") {
      document.querySelectorAll(".cf-modal-backdrop.is-open").forEach(function (m) {
        m.classList.remove("is-open");
      });
    }
  });

  // Toast auto-dismiss & close button
  document.querySelectorAll(".cf-toast").forEach(function (toast) {
    const closeBtn = toast.querySelector("button");
    if (closeBtn) {
      closeBtn.addEventListener("click", function () {
        toast.remove();
      });
    }
    setTimeout(function () {
      toast.remove();
    }, 6000);
  });

  // Loading state on form submit buttons
  document.querySelectorAll("form[data-loading]").forEach(function (form) {
    form.addEventListener("submit", function () {
      const submitBtn = form.querySelector('button[type="submit"]');
      if (submitBtn && !submitBtn.disabled) {
        submitBtn.dataset.originalText = submitBtn.textContent;
        submitBtn.textContent = form.getAttribute("data-loading") || "Submitting…";
        submitBtn.disabled = true;
      }
    });
  });

  // Dynamic budget items total calculation
  function formatINR(num) {
    return (
      "₹" +
      Number(num || 0).toLocaleString("en-IN", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      })
    );
  }

  function recalcContainer(containerId, totalId) {
    const container = document.getElementById(containerId);
    const totalEl = document.getElementById(totalId);
    if (!container || !totalEl) return;
    let total = 0;
    container.querySelectorAll('input[name="item_amount[]"]').forEach(function (inp) {
      const val = parseFloat(inp.value);
      if (!isNaN(val) && val > 0) total += val;
    });
    totalEl.textContent = formatINR(total);
  }

  window.addBudgetItemRow = function (containerId, totalId) {
    const container = document.getElementById(containerId);
    if (!container) return;
    const row = document.createElement("div");
    row.className = "cf-dynamic-row";
    row.innerHTML =
      '<input type="hidden" name="item_id[]" value="">' +
      '<input type="text" class="cf-input" name="item_name[]" placeholder="e.g. Venue, Components, Logistics" required>' +
      '<input type="number" class="cf-input" name="item_amount[]" min="0.01" step="0.01" placeholder="Amount (₹)" required>' +
      '<button type="button" class="cf-remove-btn" aria-label="Remove item">×</button>';
    container.appendChild(row);
    bindRowEvents(row, containerId, totalId);
  };

  window.addVendorQuotationRow = function (containerId) {
    const container = document.getElementById(containerId);
    if (!container) return;
    const row = document.createElement("div");
    row.className = "cf-vendor-input-row";
    row.innerHTML =
      '<input type="text" class="cf-input" name="vendor_name[]" placeholder="Vendor name">' +
      '<input type="number" class="cf-input" name="vendor_amount[]" min="0.01" step="0.01" placeholder="Quote (₹)">' +
      '<input type="text" class="cf-input" name="vendor_record[]" placeholder="Past work / remarks">' +
      '<button type="button" class="cf-remove-btn" aria-label="Remove vendor">×</button>';
    container.appendChild(row);
    const rm = row.querySelector(".cf-remove-btn");
    if (rm) {
      rm.addEventListener("click", function () {
        row.remove();
      });
    }
  };

  function bindRowEvents(row, containerId, totalId) {
    const amt = row.querySelector('input[name="item_amount[]"]');
    if (amt) {
      amt.addEventListener("input", function () {
        recalcContainer(containerId, totalId);
      });
    }
    const rm = row.querySelector(".cf-remove-btn");
    if (rm) {
      rm.addEventListener("click", function () {
        const container = document.getElementById(containerId);
        if (container && container.querySelectorAll(".cf-dynamic-row").length > 1) {
          row.remove();
          recalcContainer(containerId, totalId);
        }
      });
    }
  }

  // Bind any initial budget item containers
  document.querySelectorAll("[data-budget-items-container]").forEach(function (container) {
    const totalId = container.getAttribute("data-total-target");
    container.querySelectorAll(".cf-dynamic-row").forEach(function (row) {
      bindRowEvents(row, container.id, totalId);
    });
    recalcContainer(container.id, totalId);
  });

  // Expense return modal population
  document.querySelectorAll("[data-return-expense]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const form = document.getElementById("cf-return-expense-form");
      if (!form) return;
      form.action = btn.getAttribute("data-action");
      const nextInput = form.querySelector('input[name="next"]');
      if (nextInput) nextInput.value = btn.getAttribute("data-next") || "expenses";
      const label = document.getElementById("cf-return-expense-label");
      if (label) label.textContent = btn.getAttribute("data-label") || "Receipt";
      window.openModal("return-expense-modal");
    });
  });

  // Expense edit/resubmit modal population
  document.querySelectorAll("[data-edit-expense]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const form = document.getElementById("cf-resubmit-expense-form");
      if (!form) return;
      form.action = btn.getAttribute("data-action");
      form.querySelector('[name="expense_name"]').value = btn.getAttribute("data-name") || "";
      form.querySelector('[name="category"]').value = btn.getAttribute("data-category") || "";
      form.querySelector('[name="amount"]').value = btn.getAttribute("data-amount") || "";
      form.querySelector('[name="receipt_amount"]').value = btn.getAttribute("data-amount") || "";
      form.querySelector('[name="expense_date"]').value = btn.getAttribute("data-date") || "";
      form.querySelector('[name="vendor_name"]').value = btn.getAttribute("data-vendor") || "";
      form.querySelector('[name="receipt_number"]').value = btn.getAttribute("data-receipt-number") || "";
      form.querySelector('[name="description"]').value = btn.getAttribute("data-description") || "";
      const nextInput = form.querySelector('input[name="next"]');
      if (nextInput) nextInput.value = btn.getAttribute("data-next") || "expenses";
      window.openModal("resubmit-expense-modal");
    });
  });

  // Show selected file name in file inputs
  document.querySelectorAll("input[type='file'][data-filename-target]").forEach(function (inp) {
    inp.addEventListener("change", function () {
      const target = document.getElementById(inp.getAttribute("data-filename-target"));
      if (target) {
        target.textContent = inp.files && inp.files.length ? inp.files[0].name : "No file selected";
      }
    });
  });
})();
