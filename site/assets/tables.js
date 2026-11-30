/* Table filters and sorting for the list views, and the agent line's copy button. Plain
   JavaScript, no library, no network. Every page is complete HTML without it: this only hides
   and reorders rows, and shows a Copy button next to a line that stays selectable text. */
(function () {
  "use strict";

  function cellText(row, index) {
    var cell = row.cells[index];
    return cell ? (cell.getAttribute("data-sort") || cell.textContent).trim() : "";
  }

  function compare(a, b) {
    var number = /^-?\d+(\.\d+)?$/;
    if (number.test(a) && number.test(b)) return parseFloat(a) - parseFloat(b);
    return a.localeCompare(b, "en", { numeric: true, sensitivity: "base" });
  }

  function makeSortable(table) {
    var headers = table.tHead ? table.tHead.rows[0].cells : [];
    Array.prototype.forEach.call(headers, function (th, index) {
      var button = document.createElement("button");
      button.type = "button";
      while (th.firstChild) button.appendChild(th.firstChild);
      th.appendChild(button);
      button.addEventListener("click", function () {
        var ascending = th.getAttribute("aria-sort") !== "ascending";
        Array.prototype.forEach.call(headers, function (h) { h.removeAttribute("aria-sort"); });
        th.setAttribute("aria-sort", ascending ? "ascending" : "descending");
        Array.prototype.forEach.call(table.tBodies, function (body) {
          var rows = Array.prototype.slice.call(body.rows);
          rows.sort(function (r1, r2) {
            var c = compare(cellText(r1, index), cellText(r2, index));
            return ascending ? c : -c;
          });
          rows.forEach(function (r) { body.appendChild(r); });
        });
      });
    });
  }

  function matches(row, wanted) {
    return Object.keys(wanted).every(function (key) {
      var have = (row.getAttribute("data-" + key) || "").split(" ");
      return have.indexOf(wanted[key]) !== -1;
    });
  }

  function makeFilter(form) {
    var target = form.getAttribute("data-filter-for");
    var tables = document.querySelectorAll('table[data-filterable="' + target + '"]');
    var status = form.querySelector("[data-filter-status]");
    function apply() {
      var wanted = {};
      Array.prototype.forEach.call(form.querySelectorAll("select[data-filter]"), function (s) {
        if (s.value) wanted[s.getAttribute("data-filter")] = s.value;
      });
      var shown = 0, total = 0;
      Array.prototype.forEach.call(tables, function (table) {
        Array.prototype.forEach.call(table.tBodies, function (body) {
          Array.prototype.forEach.call(body.rows, function (row) {
            var ok = matches(row, wanted);
            row.hidden = !ok;
            total += 1;
            if (ok) shown += 1;
          });
        });
      });
      if (status) status.textContent = shown + " of " + total + " shown";
    }
    form.addEventListener("change", apply);
    form.addEventListener("submit", function (e) { e.preventDefault(); });
    form.hidden = false;
    apply();
  }

  function makeCopy(button) {
    var box = button.parentNode, line = box.querySelector("[data-agent-line]");
    var status = box.querySelector("[data-copy-status]");
    if (!line) return;
    function done(ok) {
      if (status) status.textContent = ok ? "The agent line is on the clipboard." : "Select the line and copy it.";
      button.textContent = ok ? "Copied" : "Copy";
    }
    // Select the line and copy the selection: no clipboard or other browser API beyond the
    // document, and the line stays selected for a manual copy when the browser refuses.
    button.addEventListener("click", function () {
      var ok = false, range = document.createRange(), selection = window.getSelection();
      try {
        range.selectNodeContents(line);
        selection.removeAllRanges();
        selection.addRange(range);
        ok = document.execCommand("copy");
      } catch (e) { ok = false; }
      done(ok);
    });
    button.hidden = false;
  }

  function init() {
    Array.prototype.forEach.call(document.querySelectorAll("table[data-sortable]"), makeSortable);
    Array.prototype.forEach.call(document.querySelectorAll("form[data-filter-for]"), makeFilter);
    Array.prototype.forEach.call(document.querySelectorAll("button[data-copy]"), makeCopy);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
