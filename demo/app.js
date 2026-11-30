/* ApplyPilot AI - Simulated employer application site
   Shared logic for index.html and apply.html. No build step, no dependencies. */

(function () {
  "use strict";

  var API = "http://127.0.0.1:8000";

  function qs(name) {
    var match = new RegExp("[?&]" + name + "=([^&#]*)").exec(window.location.search);
    return match ? decodeURIComponent(match[1]) : "";
  }

  function request(path, options) {
    options = options || {};
    var init = { method: options.method || "GET", headers: {} };
    if (options.body) {
      init.headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(options.body);
    }
    return fetch(API + path, init).then(function (response) {
      if (!response.ok) throw new Error("HTTP " + response.status);
      return response.json();
    });
  }

  window.ApplyPilotDemo = { API: API, qs: qs, request: request };

  /* ---------------------------------------------------------------- */
  /* apply.html behaviour                                             */
  /* ---------------------------------------------------------------- */
  function initApplyPage() {
    var sourceId = qs("source_id") || "demo-google-ai-001";
    var appId = qs("app_id");
    var titleEl = document.getElementById("job_title");
    var companyEl = document.getElementById("job_company");
    var descEl = document.getElementById("job_desc");
    var metaEl = document.getElementById("job_meta");
    var statusEl = document.getElementById("backend_status");

    var FALLBACK = {
      company: "Google",
      title: "AI/ML Research Intern",
      description:
        "Join Google Research to work on cutting-edge machine learning projects. You will contribute to " +
        "research in large language models, computer vision, or reinforcement learning. Strong Python and " +
        "ML fundamentals required.",
      skills_required: ["Python", "Machine Learning", "TensorFlow", "PyTorch"],
      location: "Mountain View, CA / Remote",
    };

    function renderJob(job, offline) {
      titleEl.textContent = job.title || "Internship";
      companyEl.textContent = job.company || "";
      descEl.textContent = job.description || "";
      metaEl.innerHTML = "";
      var chips = [];
      if (job.location) chips.push(job.location);
      (job.skills_required || []).forEach(function (skill) { chips.push(skill); });
      chips.forEach(function (text) {
        var span = document.createElement("span");
        span.className = "chip";
        span.textContent = text;
        metaEl.appendChild(span);
      });
      if (offline) {
        var tag = document.createElement("span");
        tag.className = "offline-tag";
        tag.textContent = "Offline preview - backend unreachable";
        metaEl.appendChild(tag);
      }
    }

    request("/api/ext/job-context?source_id=" + encodeURIComponent(sourceId))
      .then(function (job) {
        renderJob(job, false);
        if (statusEl) {
          statusEl.textContent = "Live job context loaded from the ApplyPilot backend.";
          statusEl.style.color = "#86efac";
        }
      })
      .catch(function () {
        renderJob(FALLBACK, true);
        if (statusEl) {
          statusEl.textContent = "Backend unreachable - showing the built-in offline preview.";
          statusEl.style.color = "#fcd34d";
        }
      });

    /* ---------------- required field validation ---------------- */
    var REQUIRED = [
      ["full_name", "Full name is required."],
      ["email", "Email is required."],
      ["phone", "Phone number is required."],
      ["university", "University is required."],
      ["degree", "Degree is required."],
      ["major", "Major / field of study is required."],
      ["question_interest", "Please answer why you are interested in this internship."],
    ];

    function fieldWrapper(input) {
      return input.closest(".field");
    }

    function validateField(input, message) {
      var wrapper = fieldWrapper(input);
      if (!wrapper) return true;
      var error = wrapper.querySelector(".error-text");
      var value = (input.value || "").trim();
      var ok = value.length > 0;
      wrapper.classList.toggle("invalid", !ok);
      if (error) error.textContent = ok ? "" : message;
      return ok;
    }

    function validateAll() {
      var valid = true;
      REQUIRED.forEach(function (pair) {
        var input = document.getElementById(pair[0]);
        if (input && !validateField(input, pair[1])) valid = false;
      });
      return valid;
    }

    REQUIRED.forEach(function (pair) {
      var input = document.getElementById(pair[0]);
      if (!input) return;
      input.addEventListener("blur", function () { validateField(input, pair[1]); });
      input.addEventListener("input", function () {
        if (fieldWrapper(input) && fieldWrapper(input).classList.contains("invalid")) {
          validateField(input, pair[1]);
        }
      });
    });

    /* ---------------- live completeness summary ---------------- */
    var summaryEl = document.getElementById("missing_summary");
    function updateSummary() {
      if (!summaryEl) return;
      var missing = [];
      REQUIRED.forEach(function (pair) {
        var input = document.getElementById(pair[0]);
        if (input && !(input.value || "").trim()) missing.push(pair[0]);
      });
      var done = REQUIRED.length - missing.length;
      summaryEl.textContent = missing.length
        ? done + " of " + REQUIRED.length + " required fields complete. Still needed: " + missing.join(", ").replace(/_/g, " ")
        : "All " + REQUIRED.length + " required fields are complete. Review, then submit.";
    }

    var form = document.getElementById("application_form");
    if (form) {
      form.addEventListener("input", updateSummary);
      form.addEventListener("change", updateSummary);
      updateSummary();
    }

    /* ---------------- submit ---------------- */
    var submitBtn = document.getElementById("submit_application");
    var confirmEl = document.getElementById("confirmation");

    function findApplicationId() {
      if (appId) return Promise.resolve(appId);
      return request("/api/applications")
        .then(function (apps) {
          var match = (apps || []).filter(function (app) {
            return app.source_id === sourceId;
          })[0];
          return match ? match.id : null;
        })
        .catch(function () { return null; });
    }

    if (submitBtn) {
      submitBtn.addEventListener("click", function (event) {
        event.preventDefault();
        if (!validateAll()) {
          updateSummary();
          var firstInvalid = document.querySelector(".field.invalid input, .field.invalid textarea, .field.invalid select");
          if (firstInvalid) firstInvalid.focus();
          return;
        }

        submitBtn.disabled = true;
        submitBtn.textContent = "Submitting...";

        var reference = "AP-2026-" + Math.floor(1000 + Math.random() * 9000);
        var syncNote = document.getElementById("sync_note");

        findApplicationId()
          .then(function (id) {
            if (!id) return null;
            return request("/api/applications/" + id, {
              method: "PATCH",
              body: { status: "applied" },
            });
          })
          .then(function () {
            if (syncNote) {
              syncNote.textContent =
                "Application confirmed and synced to the ApplyPilot dashboard. Open the dashboard to see your progress update.";
              syncNote.style.color = "#86efac";
            }
          })
          .catch(function () {
            if (syncNote) {
              syncNote.textContent =
                "Application confirmed locally, but the backend is unreachable - progress was not synced to the dashboard.";
              syncNote.style.color = "#fcd34d";
            }
          })
          .then(function () {
            confirmEl.hidden = false;
            confirmEl.querySelector(".ref").textContent = reference;
            var title = document.getElementById("job_title");
            var company = document.getElementById("job_company");
            confirmEl.querySelector(".confirm-role").textContent =
              (title ? title.textContent : "the role") + " at " + (company ? company.textContent : "the company");
            form.hidden = true;
            submitBtn.hidden = true;
            confirmEl.scrollIntoView({ behavior: "smooth", block: "center" });
          });
      });
    }
  }

  /* ---------------------------------------------------------------- */
  /* index.html behaviour                                             */
  /* ---------------------------------------------------------------- */
  function initIndexPage() {
    var listEl = document.getElementById("job_list");
    var statusEl = document.getElementById("list_status");
    if (!listEl) return;

    var FALLBACK = [
      { source_id: "demo-google-ai-001", company: "Google", title: "AI/ML Research Intern", location: "Mountain View, CA / Remote", skills_required: ["Python", "Machine Learning", "PyTorch"] },
      { source_id: "demo-msft-data-002", company: "Microsoft", title: "Data Science Intern", location: "Redmond, WA / Hybrid", skills_required: ["Python", "SQL", "Statistics"] },
      { source_id: "demo-openai-005", company: "OpenAI", title: "Research Engineering Intern", location: "San Francisco, CA", skills_required: ["Python", "Machine Learning", "NLP"] },
      { source_id: "demo-carnival-010", company: "Carnival Corporation", title: "Business Intelligence & Data Science Intern", location: "Miami, FL / Hybrid", skills_required: ["Python", "SQL", "Tableau"] },
    ];

    function render(jobs, offline) {
      listEl.innerHTML = "";
      jobs.forEach(function (job) {
        var link = document.createElement("a");
        link.className = "job-card";
        link.href = "apply.html?source_id=" + encodeURIComponent(job.source_id);

        var h3 = document.createElement("h3");
        h3.textContent = job.title;
        var company = document.createElement("div");
        company.className = "company";
        company.textContent = job.company;
        var meta = document.createElement("div");
        meta.className = "job-meta";
        var chips = [job.location].concat(job.skills_required || []);
        chips.forEach(function (text) {
          if (!text) return;
          var span = document.createElement("span");
          span.className = "chip";
          span.textContent = text;
          meta.appendChild(span);
        });
        link.appendChild(h3);
        link.appendChild(company);
        link.appendChild(meta);
        listEl.appendChild(link);
      });
      if (statusEl) {
        statusEl.textContent = offline
          ? "Backend unreachable - showing the built-in demo postings."
          : "Live postings loaded from the ApplyPilot discovery agent.";
        statusEl.style.color = offline ? "#fcd34d" : "#86efac";
      }
    }

    request("/api/internships?status=all&limit=12")
      .then(function (jobs) {
        var internships = (jobs || []).filter(function (job) { return job.source === "demo" || job.source !== "demo"; });
        render(internships.length ? internships : FALLBACK, false);
      })
      .catch(function () { render(FALLBACK, true); });
  }

  document.addEventListener("DOMContentLoaded", function () {
    if (document.getElementById("application_form")) initApplyPage();
    if (document.getElementById("job_list")) initIndexPage();

    var hintClose = document.querySelector(".ext-hint .close");
    if (hintClose) {
      hintClose.addEventListener("click", function () {
        var hint = document.querySelector(".ext-hint");
        if (hint) hint.remove();
      });
    }
  });
})();
