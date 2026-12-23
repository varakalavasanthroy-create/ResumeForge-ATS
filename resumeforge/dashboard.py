"""Offline text dashboard with local job controls."""

HTML = r"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width,initial-scale=1" />
    <title>ResumeForge ATS</title>
    <style>
      :root {
        font-family: Geist, system-ui, sans-serif;
        color: #1c342d;
        background: #f3f5f0;
        font-size: 15px;
        --green: #1d5b47;
        --border: #d9e1d8;
      }
      * {
        box-sizing: border-box;
      }
      body {
        margin: 0;
      }
      button,
      a,
      input,
      textarea {
        font: inherit;
      }
      button,
      a {
        touch-action: manipulation;
      }
      button {
        cursor: pointer;
        border: 1px solid var(--border);
        border-radius: 7px;
        padding: 10px 14px;
        background: white;
        color: #1c342d;
      }
      button:hover {
        border-color: var(--green);
      }
      button:disabled {
        opacity: 0.4;
        cursor: default;
      }
      .primary {
        background: var(--green);
        color: white;
        border-color: var(--green);
      }
      .shell {
        display: grid;
        grid-template-columns: 230px minmax(0, 1fr);
        min-height: 100vh;
      }
      aside {
        padding: 30px 18px;
        background: #e8eee5;
        border-right: 1px solid var(--border);
      }
      h1 {
        font-size: 23px;
        margin: 0 0 8px;
        letter-spacing: -0.7px;
      }
      aside p {
        font-size: 13px;
        color: #52675c;
        margin: 0 0 28px;
      }
      aside h2 {
        font-size: 14px;
        margin: 30px 0 12px;
      }
      #jobs {
        display: grid;
        gap: 8px;
      }
      #jobs button {
        text-align: left;
        font-size: 13px;
      }
      main {
        width: 100%;
        max-width: 1200px;
        padding: 34px;
        margin: auto;
      }
      h2 {
        font-size: 22px;
        letter-spacing: -0.4px;
        margin: 0 0 20px;
      }
      h3 {
        font-size: 16px;
        margin: 0 0 12px;
      }
      .panel {
        background: white;
        border: 1px solid var(--border);
        border-radius: 12px;
        padding: 24px;
        margin-bottom: 24px;
      }
      .grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 20px;
      }
      label {
        display: block;
        font-weight: 600;
        font-size: 13px;
        margin-bottom: 16px;
      }
      textarea {
        display: block;
        width: 100%;
        padding: 12px;
        margin-top: 8px;
        border: 1px solid var(--border);
        border-radius: 7px;
        resize: vertical;
        line-height: 1.5;
        background: #fafcf8;
      }
      details {
        margin: 14px 0;
      }
      summary {
        cursor: pointer;
        font-weight: 600;
        font-size: 13px;
      }
      pre {
        white-space: pre-wrap;
        overflow-wrap: anywhere;
        font:
          13px/1.6 ui-monospace,
          monospace;
        margin: 0;
      }
      .actions {
        display: flex;
        gap: 9px;
        align-items: center;
        flex-wrap: wrap;
      }
      small,
      .muted {
        font-size: 12px;
        color: #52675c;
        line-height: 1.5;
      }
      .metrics {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 12px;
        margin: 20px 0;
      }
      .metric {
        border-top: 1px solid var(--border);
        padding-top: 14px;
      }
      .metric strong {
        display: block;
        font-size: 28px;
        margin-top: 7px;
        letter-spacing: -1px;
      }
      .track {
        height: 7px;
        border-radius: 5px;
        background: #e7eee5;
        margin: 16px 0;
      }
      #bar {
        height: 100%;
        background: var(--green);
        border-radius: 5px;
      }
      #message {
        padding: 12px 0;
        min-height: 40px;
        color: #784320;
      }
      .status {
        font-size: 14px;
        font-weight: 600;
        margin-bottom: 10px;
      }
      a {
        color: var(--green);
      }
      a.disabled {
        pointer-events: none;
        opacity: 0.4;
      }
      .comparison pre {
        min-height: 160px;
        max-height: 400px;
        overflow: auto;
        border: 1px solid var(--border);
        padding: 16px;
        border-radius: 7px;
        background: #fafcf8;
      }
      input[type="number"] {
        width: 80px;
        padding: 9px;
        border: 1px solid var(--border);
        border-radius: 7px;
      }
      .scroll {
        overflow: auto;
        max-height: 350px;
      }
      table {
        border-collapse: collapse;
        width: 100%;
        font-size: 13px;
      }
      th,
      td {
        padding: 9px;
        text-align: left;
        border-bottom: 1px solid var(--border);
      }
      canvas {
        display: block;
        width: 100%;
        height: 170px;
        margin: 16px 0;
      }
      #source-info { overflow-wrap: anywhere; }
      #run-title {
        overflow-wrap: anywhere;
      }
      .grid > *, main, .shell > *, fieldset { min-width: 0; }
      fieldset { border: 1px solid var(--border); border-radius: 10px; margin: 18px 0; padding: 16px; }
      legend { font-weight: 600; padding: 0 6px; }
      input[type=text], select {
        display: block; width: 100%; padding: 10px; border: 1px solid var(--border);
        border-radius: 7px; margin-top: 6px; font: inherit; font-weight: 400;
      }
      input[type=file] { max-width: 100%; }
      :focus-visible { outline: 3px solid #087483; outline-offset: 3px; }
      .proof { border-left: 3px solid var(--green); padding: 10px 14px; background: #f3f7f4;
               overflow-wrap: anywhere; margin: 12px 0; }
      #pages img { display: block; width: 100%; border: 1px solid var(--border); }
      #pages figure { margin: 12px 0; }
      #pages figcaption { margin: 5px 0; font-weight: 600; }
      #document-output { margin-top: 16px; }
      #document-diff { padding: 14px 0; }
      @media (max-width: 900px) {
        .shell {
          grid-template-columns: 1fr;
        }
        aside {
          border-right: 0;
          padding: 20px;
        }
        aside p {
          margin-bottom: 16px;
        }
        #jobs {
          grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
        }
        main {
          padding: 20px;
        }
        .grid {
          grid-template-columns: 1fr;
        }
        .metrics {
          grid-template-columns: 1fr 1fr;
        }
        .panel {
          padding: 18px;
        }
      }
    </style>
  </head>
  <body>
    <div class="shell">
      <aside>
        <h1>ResumeForge ATS</h1>
        <p>Local resume workbench</p>
        <button id="new-run">New optimization</button>
        <h2>Saved runs</h2>
        <div id="jobs"></div>
        <p style="margin-top: 24px"><a href="/docs">API documentation</a></p>
      </aside>
      <main>
        <section class="panel" id="editor">
          <h2>Tailor with supported evidence</h2>
          <form id="form">
            <div class="grid">
              <label
                >Resume text<textarea id="r" rows="8" required></textarea>
              </label>
              <label
                >Full job description<textarea
                  id="j"
                  rows="8"
                  required
                ></textarea>
              </label>
            </div>
            <div class="grid">
              <label>Resume file (local extraction)
                <input id="resume-file" type="file" accept=".pdf,.docx,.txt" />
              </label>
              <label>JD file (local extraction)
                <input id="jd-file" type="file" accept=".pdf,.docx,.txt" />
              </label>
            </div>
            <small id="source-info">Optional PDF, DOCX or UTF-8 TXT, up to 5 MB. Review extracted text before optimizing.</small>
            <details>
              <summary>Career evidence</summary>
              <div class="actions">
                <button type="button" id="load-profile">Load saved profile</button>
                <button type="button" id="save-profile">Save evidence profile</button>
              </div>
              <fieldset>
                <legend>Review a claim</legend>
                <label>Evidence record
                  <select id="fact-choice"><option value="">New self-attestation</option></select>
                </label>
                <p class="proof" id="fact-note" role="status">Keep the employer or project and all qualifications in context.</p>
                <div class="grid">
                  <label>Record ID<input type="text" id="fact-id" maxlength="128" /></label>
                  <label>Employer or project<input type="text" id="fact-scope" maxlength="256" /></label>
                </div>
                <label>Complete claim<input type="text" id="fact-claim" maxlength="4000" /></label>
                <label>Source or basis<input type="text" id="fact-source" maxlength="512" /></label>
                <label><input id="fact-confirm" type="checkbox" /> I confirm the exact claim and its context.</label>
                <button type="button" id="apply-fact">Add to draft</button>
                <p class="muted">Save the evidence profile to keep changes. Import a reviewed citation in the JSON field for document editing.</p>
              </fieldset>
              <label
                >Evidence records in JSON<textarea id="e" rows="5">[]</textarea>
              </label>
              <small
                >Verified and document-supported claims require exact source
                citations. User-confirmed records remain self-attested.</small
              >
            </details>
            <details>
              <summary>Search settings</summary>
              <label
                >Configuration in JSON<textarea id="c" rows="4">
{"policy":"multiobjective","target":95,"rounds":50,"variants":5,"patience":5,"seconds":60,"max_evaluations":2500,"beam_width":5}</textarea>
              </label>
            </details>
            <div class="actions">
              <button class="primary" type="submit">Start optimization</button
              ><button type="button" id="analyze">Analyze requirements</button>
            </div>
          </form>
          <div id="message" role="status" aria-live="polite"></div>
          <details id="analysis-panel" hidden>
            <summary>Requirement analysis</summary>
            <pre id="analysis"></pre>
          </details>
        </section>
        <section class="panel" id="document-editor">
          <details>
            <summary>Compare and edit a source document</summary>
            <p>Replace one complete line under its matching scope. Choose a cited record from Career evidence. Only the verified PDF path checks layout.</p>
            <div class="grid">
              <label>Original file
                <input type="file" id="edit-file" accept=".pdf,.docx,.tex" />
              </label>
              <label>Replacement from evidence
                <select id="edit-id"><option value="">Choose a cited record</option></select>
              </label>
            </div>
            <label>Exact original line<input type="text" id="edit-old" maxlength="4000" /></label>
            <p class="proof" id="edit-preview">Select a source-supported claim to review the replacement.</p>
            <p class="muted">Use a single-run DOCX paragraph, a literal line in a simple LaTeX article or report, or an equal-width line in a supported Courier PDF. Keep the original file.</p>
            <button type="button" id="compare-edit" class="primary">Verify and compare</button>
            <span id="edit-status" role="status"></span>
            <div id="document-output" hidden>
              <a id="edit-download">Download edited document</a>
              <pre id="document-diff" aria-label="Document changes"></pre>
              <div id="pages"></div>
              <details><summary>Verification receipt</summary><pre id="edit-receipt"></pre></details>
            </div>
          </details>
        </section>
        <section class="panel" id="monitor">
          <h2 id="run-title">Select a saved run</h2>
          <div id="status" class="status" aria-live="polite">
            No run selected
          </div>
          <small id="runtime"
            >Progress shows committed checkpoint measurements.</small
          >
          <div class="metrics">
            <div class="metric">
              <small>Baseline coverage</small><strong id="baseline">—</strong>
            </div>
            <div class="metric">
              <small>Selected coverage</small><strong id="coverage">—</strong>
            </div>
            <div class="metric">
              <small>Internal index</small><strong id="score">—</strong>
            </div>
            <div class="metric">
              <small>Configured target</small><strong id="target">—</strong>
            </div>
          </div>
          <div class="track" id="track" hidden><div id="bar"></div></div>
          <p id="counts" class="muted">
            Candidate counts appear after a checkpoint is committed.
          </p>
          <p id="reason" class="muted"></p>
          <div class="actions">
            <button id="pause" disabled>Pause</button
            ><button id="cancel" disabled>Cancel</button
            ><button id="resume" disabled>Resume</button
            ><button id="delete" disabled>Delete run data</button>
          </div>
          <p class="muted">
            Indices are internal heuristics. External checker verification is
            unavailable in this workflow.
          </p>
          <div class="actions">
            <a id="download-resume" class="disabled">Download resume</a
            ><a id="download-report" class="disabled">Download JSON report</a>
          </div>
          <details>
            <summary>Committed progress</summary>
            <pre id="progress"></pre>
          </details>
        </section>
        <section class="panel comparison">
          <h2>Version comparison</h2>
          <div class="grid">
            <div>
              <h3>Original text</h3>
              <pre id="original"></pre>
            </div>
            <div>
              <h3>Selected text</h3>
              <pre id="selected"></pre>
            </div>
          </div>
          <details>
            <summary>Exact text diff</summary>
            <pre id="diff"></pre>
          </details>
          <div class="actions">
            <label style="margin: 0"
              >Version
              <input
                id="version"
                type="number"
                min="0"
                step="1"
                value="0" /></label
            ><button id="export-version" disabled>Export version</button>
          </div>
        </section>
        <section class="panel">
          <h2>Candidate history</h2>
          <button id="load-history" disabled>Load recorded candidates</button>
          <p id="history-note" class="muted"></p>
          <canvas
            id="chart"
            aria-label="Recorded candidate internal index chart"
            hidden
          ></canvas>
          <div class="scroll">
            <table>
              <thead>
                <tr>
                  <th>Round</th>
                  <th>Coverage</th>
                  <th>Internal index</th>
                  <th>Accepted gain</th>
                </tr>
              </thead>
              <tbody id="history"></tbody>
            </table>
          </div>
        </section>
        <section class="panel" id="career">
          <h2>Private application journal</h2>
          <p class="muted">Self-reported outcomes stay local. Unknown results stay outside known-outcome denominators. Observed rates do not establish that a resume caused an interview.</p>
          <div class="actions">
            <button id="refresh-career">Refresh journal</button>
            <button id="job-hashes">Use selected run hashes</button>
          </div>
          <div class="grid">
            <label>Application record in JSON
              <textarea id="application-record" rows="7" placeholder="Enter employer, role, date, input hashes and actual outcome flags."></textarea>
            </label>
            <label>Manual checker receipt in JSON
              <textarea id="measurement-record" rows="7" placeholder="Enter an actual observed receipt with provider label, timestamp, exact hashes and evidence reference."></textarea>
            </label>
          </div>
          <div class="actions">
            <button id="save-application">Record application outcome</button>
            <label>Checker
              <select id="checker">
                <option value="jobstack">Jobstack AI</option>
                <option value="makeperfectresume">MakePerfectResume</option>
                <option value="enhancv">Enhancv</option>
                <option value="jobscan">Jobscan</option>
              </select>
            </label>
            <button id="save-measurement">Import selected TXT receipt</button>
          </div>
          <p id="career-note" class="muted">No career journal loaded.</p>
          <div class="scroll">
            <table>
              <thead><tr><th>Outcome</th><th>Successes</th><th>Known</th><th>Unknown</th><th>Observed rate</th></tr></thead>
              <tbody id="outcomes"></tbody>
            </table>
          </div>
          <details><summary>Application history</summary><pre id="applications"></pre></details>
          <details><summary>External score history (manual, receipt authenticity unverified)</summary><pre id="measurements"></pre></details>
          <details><summary>Cohorts and uncertainty intervals</summary><pre id="cohorts"></pre></details>
          <details>
            <summary>Delete private career data</summary>
            <label><input type="checkbox" id="confirm-career-delete" /> I intend to delete the saved career profile and journal.</label>
            <button id="delete-career">Delete profile and journal</button>
          </details>
        </section>
      </main>
    </div>
    <script>
      const el = (id) => document.getElementById(id);
      let selectedJob = null,
        timer = null,
        lastStatus = null;
      const active = new Set([
        "queued",
        "running",
        "pause_requested",
        "cancel_requested",
      ]);
      const terminal = new Set(["completed", "paused", "cancelled"]);
      const number = (value) =>
        typeof value === "number" && Number.isFinite(value)
          ? value.toFixed(2)
          : "—";
      async function request(path, method = "GET", data = null) {
        const options = { method };
        if (data !== null) {
          options.headers = { "Content-Type": "application/json" };
          options.body = JSON.stringify(data);
        }
        const response = await fetch(path, options);
        if (!response.ok) {
          let error;
          try {
            error = await response.json();
          } catch {
            error = { detail: "Request failed" };
          }
          throw new Error(
            typeof error.detail === "string"
              ? error.detail
              : "Check the input fields and configuration",
          );
        }
        return response;
      }
      function message(text) {
        el("message").textContent = text;
      }
      async function refreshJobs() {
        try {
          const jobs = await (await request("/jobs")).json();
          el("jobs").replaceChildren();
          for (const job of jobs) {
            const button = document.createElement("button");
            button.textContent =
              job.job_id.slice(0, 8) + " · " + job.status.replaceAll("_", " ");
            button.onclick = () => selectJob(job.job_id);
            el("jobs").append(button);
          }
          if (!jobs.length) {
            const text = document.createElement("small");
            text.textContent = "No saved runs";
            el("jobs").append(text);
          }
        } catch (error) {
          message(error.message);
        }
      }
      function clearComparison() {
        for (const id of ["original", "selected", "diff", "history"])
          el(id).textContent = "";
        el("chart").hidden = true;
        el("history-note").textContent = "";
      }
      function selectJob(id) {
        selectedJob = id;
        lastStatus = null;
        clearComparison();
        if (timer) clearTimeout(timer);
        loadJob(id);
        el("monitor").scrollIntoView({ behavior: "smooth" });
      }
      async function loadJob(id) {
        try {
          const job = await (await request("/jobs/" + id)).json();
          if (selectedJob !== id) return;
          const progress = job.progress || {};
          el("run-title").textContent = "Run " + id.slice(0, 8);
          el("status").textContent = job.status.replaceAll("_", " ");
          el("runtime").textContent =
            "Policy " +
            job.policy +
            " · Recorded runtime " +
            number(progress.elapsed_seconds) +
            " s";
          el("baseline").textContent = number(progress.baseline_coverage);
          el("coverage").textContent = number(progress.best_coverage);
          el("score").textContent = number(progress.best_optimization_index);
          el("target").textContent = number(job.target);
          el("track").hidden =
            typeof progress.best_optimization_index !== "number";
          el("bar").style.width =
            Math.max(0, Math.min(100, progress.best_optimization_index || 0)) +
            "%";
          el("counts").textContent =
            progress.round === undefined
              ? "Awaiting the first committed checkpoint"
              : "Round " +
                progress.round +
                " · Candidates " +
                progress.candidates +
                " · Accepted improvements " +
                progress.accepted_improvements +
                " · Other candidates " +
                progress.other_candidates;
          el("reason").textContent = job.error || progress.stop_reason || "";
          el("progress").textContent = JSON.stringify(progress, null, 2);
          el("pause").disabled =
            !active.has(job.status) ||
            job.status === "pause_requested" ||
            job.status === "cancel_requested";
          el("cancel").disabled =
            !active.has(job.status) || job.status === "cancel_requested";
          el("resume").disabled = !["paused", "cancelled", "failed"].includes(
            job.status,
          );
          el("delete").disabled = active.has(job.status);
          el("export-version").disabled = !terminal.has(job.status);
          el("load-history").disabled = !terminal.has(job.status);
          for (const [idName, kind] of [
            ["download-resume", "resume"],
            ["download-report", "report"],
          ]) {
            const link = el(idName);
            link.classList.toggle("disabled", !terminal.has(job.status));
            if (terminal.has(job.status))
              link.href = "/jobs/" + id + "/artifacts/" + kind;
            else link.removeAttribute("href");
          }
          if (lastStatus !== job.status) {
            lastStatus = job.status;
            refreshJobs();
            if (terminal.has(job.status)) {
              try {
                const comparison = await (
                  await request("/jobs/" + id + "/comparison")
                ).json();
                if (selectedJob === id) {
                  el("original").textContent = comparison.original;
                  el("selected").textContent = comparison.optimized;
                  el("diff").textContent = comparison.diff;
                }
              } catch (error) {
                message(error.message);
              }
            }
          }
          if (active.has(job.status) && selectedJob === id)
            timer = setTimeout(() => loadJob(id), 1000);
        } catch (error) {
          message(error.message);
        }
      }
      el("form").onsubmit = async (event) => {
        event.preventDefault();
        message("");
        try {
          const payload = {
            resume: el("r").value,
            jd: el("j").value,
            evidence: JSON.parse(el("e").value),
            config: JSON.parse(el("c").value),
          };
          const job = await (await request("/jobs", "POST", payload)).json();
          await refreshJobs();
          selectJob(job.job_id);
        } catch (error) {
          message(error.message);
        }
      };
      el("analyze").onclick = async () => {
        try {
          const result = await (
            await request("/analyze", "POST", {
              resume: el("r").value,
              jd: el("j").value,
            })
          ).json();
          el("analysis").textContent = JSON.stringify(result, null, 2);
          el("analysis-panel").hidden = false;
          el("analysis-panel").open = true;
        } catch (error) {
          message(error.message);
        }
      };
      for (const action of ["pause", "cancel", "resume"])
        el(action).onclick = async () => {
          if (!selectedJob) return;
          try {
            await request(
              "/jobs/" + selectedJob + "/control/" + action,
              "POST",
              {},
            );
            if (timer) clearTimeout(timer);
            await loadJob(selectedJob);
          } catch (error) {
            message(error.message);
          }
        };
      el("delete").onclick = async () => {
        if (!selectedJob) return;
        try {
          await request("/jobs/" + selectedJob, "DELETE");
          selectedJob = null;
          if (timer) clearTimeout(timer);
          clearComparison();
          el("run-title").textContent = "Select a saved run";
          el("status").textContent = "Run data deleted";
          for (const id of [
            "pause",
            "cancel",
            "resume",
            "delete",
            "export-version",
            "load-history",
          ])
            el(id).disabled = true;
          for (const id of ["baseline", "coverage", "score", "target"])
            el(id).textContent = "—";
          for (const id of ["download-resume", "download-report"]) {
            el(id).removeAttribute("href");
            el(id).classList.add("disabled");
          }
          el("track").hidden = true;
          el("counts").textContent = "";
          el("reason").textContent = "";
          el("progress").textContent = "";
          await refreshJobs();
        } catch (error) {
          message(error.message);
        }
      };
      el("export-version").onclick = async () => {
        if (!selectedJob) return;
        try {
          const version = Number(el("version").value);
          if (!Number.isInteger(version) || version < 0)
            throw new Error("Choose a nonnegative version number");
          const response = await request(
            "/jobs/" + selectedJob + "/versions/" + version,
            "POST",
            {},
          );
          const url = URL.createObjectURL(await response.blob());
          const link = document.createElement("a");
          link.href = url;
          link.download = "resumeforge-version-" + version + ".txt";
          link.click();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
        } catch (error) {
          message(error.message);
        }
      };
      el("load-history").onclick = async () => {
        if (!selectedJob) return;
        try {
          const report = await (
            await request("/jobs/" + selectedJob + "/artifacts/report")
          ).json();
          const history = report.history || [];
          el("history").replaceChildren();
          const shown = history.slice(-100);
          el("history-note").textContent =
            "Showing " +
            shown.length +
            " of " +
            history.length +
            " recorded candidates. Download the report for the complete history.";
          for (const item of shown) {
            const row = document.createElement("tr");
            for (const value of [
              item.round,
              number(item.score),
              number(
                item.optimization_index === undefined
                  ? item.score
                  : item.optimization_index,
              ),
              item.improvement ? "Yes" : "No",
            ]) {
              const cell = document.createElement("td");
              cell.textContent = String(value);
              row.append(cell);
            }
            el("history").append(row);
          }
          const values = history
            .map((item) =>
              item.optimization_index === undefined
                ? item.score
                : item.optimization_index,
            )
            .filter((value) => typeof value === "number");
          const canvas = el("chart");
          canvas.hidden = !values.length;
          if (values.length) {
            const scale = window.devicePixelRatio || 1;
            canvas.width = canvas.clientWidth * scale;
            canvas.height = 170 * scale;
            const ctx = canvas.getContext("2d");
            ctx.scale(scale, scale);
            const width = canvas.clientWidth;
            ctx.strokeStyle = "#d9e1d8";
            ctx.beginPath();
            ctx.moveTo(28, 12);
            ctx.lineTo(28, 145);
            ctx.lineTo(width - 10, 145);
            ctx.stroke();
            ctx.fillStyle = "#52675c";
            ctx.font = "11px system-ui";
            ctx.fillText("100", 0, 16);
            ctx.fillText("0", 14, 148);
            ctx.strokeStyle = "#1d5b47";
            ctx.beginPath();
            values.forEach((value, index) => {
              const x =
                30 + (index / Math.max(1, values.length - 1)) * (width - 45);
              const y = 145 - (value / 100) * 130;
              if (index === 0) ctx.moveTo(x, y);
              else ctx.lineTo(x, y);
            });
            ctx.stroke();
            if (values.length === 1) {
              ctx.beginPath();
              ctx.arc(30, 145 - (values[0] / 100) * 130, 3, 0, 2 * Math.PI);
              ctx.fillStyle = "#1d5b47";
              ctx.fill();
            }
          }
        } catch (error) {
          message(error.message);
        }
      };
      el("new-run").onclick = () => {
        el("editor").scrollIntoView({ behavior: "smooth" });
        el("r").focus();
      };
      async function extractFile(inputId, targetId) {
        const file = el(inputId).files[0];
        if (!file) return;
        if (file.size > 5000000) {
          message("File exceeds the 5 MB local extraction limit");
          return;
        }
        el(inputId).disabled = true;
        try {
          message("Extracting the document locally…");
          const response = await fetch("/extract?filename=" + encodeURIComponent(file.name), {
            method: "POST",
            headers: { "Content-Type": "application/octet-stream" },
            body: file,
          });
          if (!response.ok) throw new Error("Local extraction failed. Check the format and limits.");
          const report = await response.json();
          el(targetId).value = report.text;
          el("source-info").textContent =
            "Uploaded source SHA-256: " + report.input_sha256 + ". " + report.warnings.join(". ");
          message("Extracted locally. Review the text and reading order before starting.");
        } catch (error) {
          message(error.message);
        } finally {
          el(inputId).disabled = false;
          el(inputId).value = "";
        }
      }
      el("resume-file").onchange = () => extractFile("resume-file", "r");
      el("jd-file").onchange = () => extractFile("jd-file", "j");
      let profileRevision = "";
      const fields = ["id", "scope", "claim", "source"];
      let editRevision = 0;
      function clearDocument() {
        editRevision++;
        const download = el("edit-download");
        if (download.hasAttribute("href")) URL.revokeObjectURL(download.href);
        download.removeAttribute("href");
        el("document-output").hidden = true;
        el("pages").replaceChildren();
        for (const id of ["edit-status", "document-diff", "edit-receipt"]) el(id).textContent = "";
      }
      function ledger() {
        const data = JSON.parse(el("e").value);
        if (!Array.isArray(data) || data.some(f => !f || typeof f.id !== "string") ||
            new Set(data.map(f => f.id)).size !== data.length) throw Error("Use a list of unique evidence IDs.");
        return data;
      }
      function displayFact() {
        const record = ledger().find(f => f.id === el("fact-choice").value);
        const locked = record && (record.status !== "USER_CONFIRMED" ||
          Object.keys(record).some(k => ![...fields, "status"].includes(k)));
        for (const key of fields) {
          el("fact-" + key).value = record?.[key] ?? "";
          el("fact-" + key).readOnly = Boolean(locked || (record && key === "id"));
        }
        el("fact-confirm").disabled = Boolean(locked);
        el("fact-confirm").checked = false;
        el("apply-fact").disabled = Boolean(locked);
        el("apply-fact").textContent = record ? "Update draft" : "Add to draft";
        el("fact-note").textContent = locked ? record.status + " · Read only. Retain its original citation and constraints." :
          "Only self-attested records can be changed here. Include limits on your experience.";
      }
      function refreshFacts(selected = "") {
        clearDocument();
        el("fact-choice").replaceChildren(new Option("New self-attestation", ""));
        el("edit-id").replaceChildren(new Option("Choose a cited record", ""));
        el("edit-preview").textContent = "Select a source-supported claim to review the replacement.";
        try {
          for (const record of ledger()) {
            const label = record.id + " · " + record.scope;
            el("fact-choice").add(new Option(label, record.id));
            if (["VERIFIED", "DOCUMENT_SUPPORTED"].includes(record.status))
              el("edit-id").add(new Option(label, record.id));
          }
          el("fact-choice").value = selected;
          displayFact();
        } catch {
          el("apply-fact").disabled = true;
          el("fact-note").textContent = "Check the evidence JSON and record IDs.";
        }
      }
      el("e").oninput = () => refreshFacts();
      el("fact-choice").onchange = displayFact;
      for (const key of fields) el("fact-" + key).oninput = () => { el("fact-confirm").checked = false; };
      el("apply-fact").onclick = () => {
        try {
          const records = ledger();
          const record = {status: "USER_CONFIRMED"};
          for (const key of fields) {
            record[key] = el("fact-" + key).value.trim();
            if (!record[key]) throw Error("Complete all four claim fields.");
          }
          if (!el("fact-confirm").checked) throw Error("Confirm this claim before applying it.");
          const index = records.findIndex(f => f.id === record.id);
          if (index < 0) records.push(record);
          else if (el("fact-choice").value === record.id && records[index].status === "USER_CONFIRMED" &&
                   Object.keys(records[index]).every(k => k in record)) records[index] = record;
          else throw Error("Use a new record ID. Existing supported claims are protected.");
          el("e").value = JSON.stringify(records, null, 2);
          refreshFacts(record.id);
          el("fact-note").textContent = "Draft updated. Save the evidence profile to keep this change.";
        } catch (error) { el("fact-note").textContent = error.message; }
      };
      el("edit-file").onchange = clearDocument;
      el("edit-old").oninput = clearDocument;
      el("edit-id").onchange = () => {
        clearDocument();
        const f = ledger().find(record => record.id === el("edit-id").value);
        el("edit-preview").textContent = f ? f.scope + " — " + f.claim : "Choose a cited record.";
      };
      el("compare-edit").onclick = async () => {
        clearDocument();
        const generation = editRevision;
        el("compare-edit").disabled = true;
        try {
          const file = el("edit-file").files[0], old = el("edit-old").value;
          const fact = ledger().find(record => record.id === el("edit-id").value);
          if (!file || file.size > 5000000 || !old.trim() || !fact)
            throw Error("Choose a file up to 5 MB, a cited record and the original line.");
          const suffix = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
          el("edit-status").textContent = "Verifying locally…";
          const content = await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result.split(",")[1]);
            reader.onerror = () => reject(Error("File read failed"));
            reader.readAsDataURL(file);
          });
          const result = await (await request("/documents/edit", "POST", {suffix, content, fact, old})).json();
          if (generation !== editRevision) return;
          const link = el("edit-download");
          const bytes = Uint8Array.from(atob(result.content), c => c.charCodeAt(0));
          link.href = URL.createObjectURL(new Blob([bytes], {type:"application/octet-stream"}));
          link.download = "edited" + suffix;
          el("document-diff").textContent = result.diff;
          el("edit-receipt").textContent = JSON.stringify(result.receipt, null, 2);
          result.previews.forEach((pair, i) => {
            const row = document.createElement("div");
            row.className = "grid";
            pair.forEach((data, j) => {
              const figure = document.createElement("figure"), img = new Image();
              const caption = document.createElement("figcaption");
              caption.textContent = (j ? "Edited" : "Original") + " · Page " + (i+1);
              img.alt = caption.textContent + ". See the text changes above.";
              img.src = "data:image/png;base64," + data;
              figure.append(caption, img);
              row.append(figure);
            });
            el("pages").append(row);
          });
          el("document-output").hidden = false;
          el("edit-status").textContent = result.previews.length ? "All pages verified. Review the changes." :
            "Source text checked. Review layout in your editor.";
        } catch (error) {
          if (generation === editRevision) el("edit-status").textContent = error.message;
        } finally { el("compare-edit").disabled = false; }
      };
      async function refreshCareer() {
        const data = await (await request("/career")).json();
        el("applications").textContent = JSON.stringify(data.applications, null, 2);
        el("measurements").textContent = JSON.stringify(data.summary.measurements, null, 2);
        el("cohorts").textContent = JSON.stringify(data.summary.analytics, null, 2);
        el("outcomes").replaceChildren();
        for (const [name, metric] of Object.entries(data.summary.analytics.overall)) {
          if (typeof metric !== "object" || metric === null) continue;
          const row = document.createElement("tr");
          for (const value of [name, metric.successes, metric.known, metric.unknown,
            metric.observed_rate === null ? "—" : number(metric.observed_rate * 100) + "%"]) {
            const cell = document.createElement("td");
            cell.textContent = String(value);
            row.append(cell);
          }
          el("outcomes").append(row);
        }
        el("career-note").textContent = data.summary.applications + " applications. Local, self-reported observations; no causal estimate.";
      }
      el("refresh-career").onclick = () => refreshCareer().catch(error => message(error.message));
      el("load-profile").onclick = async () => {
        try {
          const data = await (await request("/career/profile")).json();
          profileRevision = data.revision;
          el("e").value = JSON.stringify(data.evidence, null, 2);
          refreshFacts();
          message("Loaded the saved local evidence profile.");
        } catch (error) { message(error.message); }
      };
      el("save-profile").onclick = async () => {
        try {
          const data = await (await request("/career/profile", "POST", {
            evidence: JSON.parse(el("e").value), expected_revision: profileRevision,
          })).json();
          profileRevision = data.revision;
          message("Saved the scoped evidence profile locally.");
        } catch (error) { message(error.message); }
      };
      el("job-hashes").onclick = async () => {
        if (!selectedJob) { message("Select a completed run first."); return; }
        try {
          const hashes = await (await request("/career/jobs/" + selectedJob + "/hashes")).json();
          el("application-record").value = JSON.stringify({
            ...hashes, employer: "", role: "", applied: "YYYY-MM-DD", outcome: "applied",
            cohort: "unknown", eligibility: "unknown", shortlisted: null,
            interviewed: null, offered: null,
          }, null, 2);
          message("Inserted exact selected TXT and full JD hashes. Enter the actual application details.");
        } catch (error) { message(error.message); }
      };
      el("save-application").onclick = async () => {
        try {
          await request("/career/applications", "POST", JSON.parse(el("application-record").value));
          await refreshCareer();
          message("Recorded the application outcome locally.");
        } catch (error) { message(error.message); }
      };
      el("save-measurement").onclick = async () => {
        if (!selectedJob) { message("Select the completed run whose TXT was measured."); return; }
        try {
          await request("/career/measurements/" + selectedJob + "?provider=" + el("checker").value,
            "POST", JSON.parse(el("measurement-record").value));
          await refreshCareer();
          message("Imported a hash-matched manual receipt. Provider authenticity is unverified.");
        } catch (error) { message(error.message); }
      };
      el("delete-career").onclick = async () => {
        if (!el("confirm-career-delete").checked) {
          message("Select the career deletion checkbox before deleting."); return;
        }
        try {
          await request("/career", "DELETE");
          profileRevision = "";
          el("e").value = "[]";
          refreshFacts();
          el("confirm-career-delete").checked = false;
          await refreshCareer();
          message("Deleted the saved profile and journal. Existing run snapshots remain.");
        } catch (error) { message(error.message); }
      };
      refreshJobs();
    </script>
  </body>
</html>
"""
