// TaskNest Crew — web client. Plain JS, no build step.
const $ = (sel) => document.querySelector(sel);
const el = (tag, cls, text) => {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
};

const ROLE_NAMES = {
  lead: "Tech Lead", engineer: "Engineer", reviewer: "Code Reviewer", designer: "Designer",
  pm: "Product Manager", generalist: "Single agent", baseline: "Single prompt", system: "System",
};
const ROLE_INITIALS = {
  lead: "TL", engineer: "EN", reviewer: "CR", designer: "DS", pm: "PM", generalist: "AI", baseline: "AI", system: "··",
};
const VERSION_HINTS = {
  baseline: "V0 · one prompt, no tools, no actions.",
  single: "V1 · one agent that has every tool.",
  team: "V2 · a Tech Lead delegating to specialists.",
};

let version = "team";
let running = false;

// ---------- setup ----------
async function init() {
  const cfg = await (await fetch("/api/config")).json();
  const picker = $("#providerPicker");
  cfg.providers.forEach((p) => {
    const opt = el("option", null, p);
    opt.value = p;
    if (p === cfg.default_provider) opt.selected = true;
    picker.appendChild(opt);
  });

  const examples = $("#examples");
  cfg.examples.slice(0, 8).forEach((ex) => {
    const card = el("button", "example");
    card.type = "button";
    card.append(el("b", null, ex.title), el("span", null, ex.task));
    card.onclick = () => { $("#taskInput").value = ex.task; autosize(); $("#taskInput").focus(); };
    examples.appendChild(card);
  });

  document.querySelectorAll("#versionPicker button").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll("#versionPicker button").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      version = btn.dataset.version;
      $("#versionHint").textContent = VERSION_HINTS[version];
    };
  });
  $("#versionHint").textContent = VERSION_HINTS[version];
  $("#newRun").onclick = () => location.reload();
}

function autosize() {
  const t = $("#taskInput");
  t.style.height = "auto";
  t.style.height = Math.min(t.scrollHeight, 200) + "px";
}
$("#taskInput").addEventListener("input", autosize);
$("#taskInput").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("#composer").requestSubmit(); }
});

// ---------- run ----------
$("#composer").addEventListener("submit", async (e) => {
  e.preventDefault();
  const task = $("#taskInput").value.trim();
  if (!task || running) return;
  running = true;
  $("#sendBtn").disabled = true;
  $("#welcome")?.remove();

  const thread = $("#thread");
  thread.innerHTML = "";
  const userMsg = el("div", "user-msg");
  userMsg.appendChild(el("div", null, task));
  thread.appendChild(userMsg);
  $("#taskInput").value = "";
  autosize();

  const res = await fetch("/api/runs", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ task, version, provider: $("#providerPicker").value }),
  });
  const { run_id } = await res.json();
  const view = new RunView(thread, run_id);
  const source = new EventSource(`/api/runs/${run_id}/stream`);
  source.onmessage = (msg) => {
    const data = JSON.parse(msg.data);
    if (data.kind === "done") {
      view.done(data);
      source.close();
      running = false;
      $("#sendBtn").disabled = false;
    } else {
      view.event(data);
    }
  };
});

class RunView {
  constructor(thread, runId) {
    this.thread = thread;
    this.runId = runId;
    this.container = thread;
    this.lastTool = {};
    this.pending = el("div", "thinking", "Working");
    this.thread.appendChild(this.pending);
  }

  add(node) {
    this.container.appendChild(node);
    this.thread.appendChild(this.pending);
    this.thread.scrollTop = this.thread.scrollHeight;
  }

  stepNode(agent, label) {
    const step = el("div", "step");
    const avatar = el("span", `avatar ${agent}`, ROLE_INITIALS[agent] || "AI");
    const body = el("div", "body");
    const who = el("div", "who", ROLE_NAMES[agent] || agent);
    if (label) who.appendChild(el("span", null, label));
    body.appendChild(who);
    step.append(avatar, body);
    return { step, body };
  }

  event(e) {
    const d = e.data;
    const nested = e.agent !== "lead" && e.agent !== "system" && version === "team";
    this.container = this.thread;
    switch (e.type) {
      case "llm_call": {
        if (!d.text) return;
        const { step, body } = this.stepNode(e.agent, `step ${d.step}`);
        body.appendChild(el("div", "text", d.text));
        if (nested) step.classList.add("nested");
        this.add(step);
        break;
      }
      case "delegate": {
        const line = el("div", "delegation");
        line.append("Tech Lead → ", el("b", null, ROLE_NAMES[d.role]), `: ${d.task.slice(0, 160)}${d.task.length > 160 ? "…" : ""}`);
        this.add(line);
        break;
      }
      case "tool_call": {
        if (d.tool === "delegate") return; // shown as a delegation line instead
        const wrap = el("div", nested ? "tool-row deep" : "tool-row");
        const pill = el("button", "tool");
        pill.type = "button";
        const args = Object.entries(d.arguments || {})
          .filter(([k]) => k !== "content")
          .map(([k, v]) => `${k}=${typeof v === "string" ? v : JSON.stringify(v)}`).join("  ");
        pill.append(el("span", "name", d.tool), el("span", "args", args));
        const result = el("div", "tool-result", "…");
        pill.onclick = () => result.classList.toggle("open");
        wrap.append(pill, result);
        this.lastTool[d.call_id] = { pill, result };
        this.add(wrap);
        break;
      }
      case "tool_result": {
        const t = this.lastTool[d.call_id];
        if (d.tool === "delegate") {
          const { step, body } = this.stepNode("lead", "received report");
          body.appendChild(el("div", "text", d.content.split("\n")[0]));
          this.add(step);
        } else if (t) {
          t.result.textContent = d.content;
          if (d.is_error) t.pill.classList.add("error");
        }
        break;
      }
      case "approval_request":
        this.approval(e.agent, d);
        break;
      case "approval_decision": {
        const card = document.getElementById(`apr-${d.request_id}`);
        if (card) {
          card.querySelector(".actions").replaceWith(
            el("div", `result ${d.decision}`, d.decision === "approve" ? "✓ Approved" : "✕ Denied"));
        }
        break;
      }
      case "error": {
        const { step, body } = this.stepNode("system", "error");
        body.appendChild(el("div", "text", d.message));
        this.add(step);
        break;
      }
    }
  }

  approval(agent, d) {
    const card = el("div", "approval");
    card.id = `apr-${d.request_id}`;
    card.append(el("h4", null, `${ROLE_NAMES[agent] || agent} asks for approval: ${d.tool}`));
    card.appendChild(el("pre", null, JSON.stringify(d.arguments, null, 2)));
    const actions = el("div", "actions");
    const yes = el("button", "approve", "Approve");
    const no = el("button", null, "Deny");
    const send = async (decision) => {
      yes.disabled = no.disabled = true;
      await fetch(`/api/runs/${this.runId}/approvals/${d.request_id}`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ decision }),
      });
    };
    yes.onclick = () => send("approve");
    no.onclick = () => send("deny");
    actions.append(yes, no);
    card.appendChild(actions);
    this.add(card);
  }

  done(data) {
    this.pending.remove();
    const final = el("section", "final");
    final.append(el("h4", null, `Final report · ${data.stopped}`), el("div", "text", data.final));

    const m = data.metrics;
    const metrics = el("div", "metrics");
    [["LLM calls", m.llm_calls], ["tool calls", m.tool_calls], ["delegations", m.delegations],
     ["approvals", m.approvals_requested], ["tokens", (m.input_tokens + m.output_tokens).toLocaleString()],
     ["cost", "$" + m.cost_usd.toFixed(4)], ["time", m.duration_s + "s"]].forEach(([k, v]) => {
      const chip = el("span", "metric");
      chip.append(el("b", null, String(v)), ` ${k}`);
      metrics.appendChild(chip);
    });
    final.appendChild(metrics);

    const s = data.state;
    const artifacts = el("div", "artifacts");
    s.diffs.forEach((f) => artifacts.appendChild(detail(`Changed · ${f.path}`, f.diff, true)));
    s.tickets.forEach((t) => artifacts.appendChild(detail(`Ticket · ${t.id} ${t.title}`,
      `${t.description}\n\nAcceptance criteria:\n- ${t.acceptance_criteria.join("\n- ")}\n\nAssignee: ${t.assignee_role}`)));
    s.reviews.forEach((r) => artifacts.appendChild(detail(`Review · PR #${r.pr_id} ${r.verdict}`, r.comments)));
    s.outbox.forEach((o) => artifacts.appendChild(detail(`Simulated action · ${o.action}`, JSON.stringify(o, null, 2))));
    if (artifacts.children.length) final.appendChild(artifacts);

    this.thread.appendChild(final);
    this.thread.scrollTop = this.thread.scrollHeight;
  }
}

function detail(title, body, isDiff = false) {
  const d = el("details");
  d.appendChild(el("summary", null, title));
  const pre = el("pre");
  if (isDiff) {
    body.split("\n").forEach((line) => {
      const cls = line.startsWith("+") && !line.startsWith("+++") ? "diff-add"
        : line.startsWith("-") && !line.startsWith("---") ? "diff-del" : null;
      pre.appendChild(el("span", cls, line + "\n"));
    });
  } else {
    pre.textContent = body;
  }
  d.appendChild(pre);
  return d;
}

init();
