import json
import os
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "amcec_credits.json"
HOST = "127.0.0.1"
PORT = 8765

DEFAULT_STATE = {
    "student_name": "",
    "track": "Minor",
    "target_credits": 20.0,
    "courses": [],
}


def load_state() -> dict:
    if DATA_FILE.exists():
        try:
            raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and isinstance(raw.get("courses"), list):
                target = float(raw.get("target_credits", 20.0))
                if target <= 0:
                    target = 20.0
                return {
                    "student_name": str(raw.get("student_name", "")),
                    "track": "Honors" if raw.get("track") == "Honors" else "Minor",
                    "target_credits": target,
                    "courses": [
                        {
                            "id": str(c.get("id", idx + 1)),
                            "code": str(c.get("code", "")).upper(),
                            "title": str(c.get("title", "")),
                            "credits": float(c.get("credits", 0)),
                            "grade": str(c.get("grade", "-")).upper() or "-",
                        }
                        for idx, c in enumerate(raw["courses"])
                    ],
                }
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            pass
    return json.loads(json.dumps(DEFAULT_STATE))


def save_state(payload: dict) -> dict:
    student_name = str(payload.get("student_name", "")).strip()
    track = "Honors" if payload.get("track") == "Honors" else "Minor"
    try:
        target_credits = float(payload.get("target_credits", 20.0))
        if target_credits <= 0:
            raise ValueError("Target credits must be positive")
    except (ValueError, TypeError) as exc:
        raise ValueError("Target credits must be a positive number.") from exc

    raw_courses = payload.get("courses", [])
    if not isinstance(raw_courses, list):
        raise ValueError("Courses must be a list.")

    cleaned_courses = []
    for idx, item in enumerate(raw_courses):
        if not isinstance(item, dict):
            continue
        code = str(item.get("code", "")).strip().upper()
        title = str(item.get("title", "")).strip()
        grade = str(item.get("grade", "-")).strip().upper() or "-"
        try:
            credits = float(item.get("credits", 0))
        except (ValueError, TypeError):
            credits = 0.0
        if not code or not title or credits <= 0:
            continue
        cleaned_courses.append(
            {
                "id": str(item.get("id") or f"course-{idx + 1}"),
                "code": code,
                "title": title,
                "credits": credits,
                "grade": grade,
            }
        )

    state = {
        "student_name": student_name,
        "track": track,
        "target_credits": target_credits,
        "courses": cleaned_courses,
    }
    DATA_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
    return state


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AMCEC Minor / Honors Degree Credit Tracker</title>
  <style>
    :root {
      --bg: #0b1020;
      --surface: #121a30;
      --surface-2: #182340;
      --border: rgba(148, 163, 184, 0.16);
      --text: #f1f5f9;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --accent-2: #818cf8;
      --success: #34d399;
      --danger: #fb7185;
      --shadow: 0 20px 45px rgba(2, 6, 23, 0.45);
      --radius: 16px;
    }

    * {
      box-sizing: border-box;
    }

    body {
      margin: 0;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background:
        radial-gradient(circle at 12% 8%, rgba(56, 189, 248, 0.14), transparent 36%),
        radial-gradient(circle at 88% 12%, rgba(129, 140, 248, 0.14), transparent 38%),
        var(--bg);
      color: var(--text);
      min-height: 100vh;
      padding: 28px 18px 56px;
    }

    .container {
      max-width: 980px;
      margin: 0 auto;
    }

    .topbar {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
      margin-bottom: 22px;
    }

    .brand-badge {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-size: 12px;
      font-weight: 600;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      color: var(--accent);
      background: rgba(56, 189, 248, 0.1);
      border: 1px solid rgba(56, 189, 248, 0.28);
      padding: 5px 11px;
      border-radius: 999px;
      margin-bottom: 8px;
    }

    h1 {
      margin: 0;
      font-size: clamp(1.45rem, 2.5vw, 2rem);
      font-weight: 700;
      letter-spacing: -0.02em;
    }

    .subtitle {
      margin: 6px 0 0;
      color: var(--muted);
      font-size: 0.94rem;
    }

    .status-pill {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-size: 0.84rem;
      color: var(--success);
      background: rgba(52, 211, 153, 0.1);
      border: 1px solid rgba(52, 211, 153, 0.25);
      padding: 8px 14px;
      border-radius: 999px;
      font-weight: 500;
    }

    .dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--success);
    }

    .grid-2 {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
      gap: 16px;
      margin-bottom: 18px;
    }

    .card {
      background: linear-gradient(180deg, rgba(24, 35, 64, 0.85), rgba(18, 26, 48, 0.94));
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 20px;
      box-shadow: var(--shadow);
      margin-bottom: 18px;
    }

    .card-title {
      margin: 0 0 14px;
      font-size: 1rem;
      font-weight: 600;
      color: var(--text);
      display: flex;
      align-items: center;
      justify-content: space-between;
    }

    .form-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
      gap: 12px;
      align-items: end;
    }

    .field {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }

    label {
      font-size: 0.8rem;
      color: var(--muted);
      font-weight: 500;
    }

    input, select {
      width: 100%;
      background: var(--surface);
      color: var(--text);
      border: 1px solid rgba(148, 163, 184, 0.22);
      border-radius: 10px;
      padding: 10px 12px;
      font-size: 0.92rem;
      outline: none;
      transition: border-color 0.15s ease, box-shadow 0.15s ease;
    }

    input:focus, select:focus {
      border-color: var(--accent);
      box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.18);
    }

    button {
      border: none;
      border-radius: 10px;
      padding: 10px 16px;
      font-size: 0.9rem;
      font-weight: 600;
      cursor: pointer;
      transition: transform 0.12s ease, opacity 0.15s ease, background 0.15s ease;
    }

    button:active {
      transform: scale(0.98);
    }

    .btn-primary {
      background: linear-gradient(135deg, var(--accent), var(--accent-2));
      color: #061021;
    }

    .btn-primary:hover {
      opacity: 0.94;
    }

    .btn-secondary {
      background: var(--surface-2);
      color: var(--text);
      border: 1px solid rgba(148, 163, 184, 0.24);
    }

    .btn-secondary:hover {
      border-color: var(--accent);
    }

    .btn-danger {
      background: rgba(251, 113, 133, 0.14);
      color: var(--danger);
      border: 1px solid rgba(251, 113, 133, 0.3);
      padding: 6px 11px;
      font-size: 0.8rem;
    }

    .btn-danger:hover {
      background: rgba(251, 113, 133, 0.24);
    }

    .stats-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 12px;
      margin-bottom: 14px;
    }

    .stat-box {
      background: rgba(11, 16, 32, 0.55);
      border: 1px solid rgba(148, 163, 184, 0.12);
      border-radius: 12px;
      padding: 14px;
    }

    .stat-label {
      font-size: 0.78rem;
      color: var(--muted);
      margin-bottom: 6px;
    }

    .stat-value {
      font-size: 1.35rem;
      font-weight: 700;
    }

    .progress-track {
      width: 100%;
      height: 12px;
      background: rgba(11, 16, 32, 0.75);
      border-radius: 999px;
      overflow: hidden;
      border: 1px solid rgba(148, 163, 184, 0.14);
    }

    .progress-fill {
      height: 100%;
      width: 0%;
      background: linear-gradient(90deg, var(--accent), var(--success));
      border-radius: 999px;
      transition: width 0.25s ease;
    }

    .table-wrap {
      overflow-x: auto;
    }

    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.9rem;
    }

    th, td {
      text-align: left;
      padding: 12px 10px;
      border-bottom: 1px solid rgba(148, 163, 184, 0.12);
    }

    th {
      color: var(--muted);
      font-size: 0.78rem;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      font-weight: 600;
    }

    .empty-state {
      text-align: center;
      color: var(--muted);
      padding: 28px 12px;
      font-size: 0.92rem;
    }

    .toast {
      margin-top: 10px;
      min-height: 20px;
      font-size: 0.84rem;
      color: var(--accent);
    }
  </style>
</head>
<body>
  <div class="container">
    <div class="topbar">
      <div>
        <div class="brand-badge">AMCEC • Python Local App</div>
        <h1>Minor / Honors Degree Credit Tracker</h1>
        <p class="subtitle" id="studentSubtitle">Track completed coursework, credits, and degree progress locally.</p>
      </div>
      <div class="status-pill">
        <span class="dot"></span>
        <span>Python Backend Connected</span>
      </div>
    </div>

    <div class="card">
      <h2 class="card-title">Student &amp; Track Configuration</h2>
      <div class="form-grid">
        <div class="field">
          <label for="studentName">Student Name</label>
          <input id="studentName" type="text" placeholder="Enter your name" />
        </div>
        <div class="field">
          <label for="trackSelect">Degree Track</label>
          <select id="trackSelect">
            <option value="Minor">Minor</option>
            <option value="Honors">Honors</option>
          </select>
        </div>
        <div class="field">
          <label for="targetCredits">Target Credits</label>
          <input id="targetCredits" type="number" step="0.5" min="1" value="20" />
        </div>
        <div class="field">
          <button class="btn-secondary" id="saveProfileBtn" type="button">Save Profile</button>
        </div>
      </div>
    </div>

    <div class="card">
      <h2 class="card-title">
        <span id="progressHeading">Minor Credit Progress</span>
        <span id="pctLabel" style="color: var(--accent); font-size: 0.92rem;">0.0%</span>
      </h2>
      <div class="stats-grid">
        <div class="stat-box">
          <div class="stat-label">Earned Credits</div>
          <div class="stat-value" id="earnedStat">0</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">Target Credits</div>
          <div class="stat-value" id="targetStat">20</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">Remaining Credits</div>
          <div class="stat-value" id="remainingStat">20</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">Courses Logged</div>
          <div class="stat-value" id="countStat">0</div>
        </div>
      </div>
      <div class="progress-track">
        <div class="progress-fill" id="progressBar"></div>
      </div>
    </div>

    <div class="card">
      <h2 class="card-title">Add Course</h2>
      <form id="courseForm" class="form-grid">
        <div class="field">
          <label for="courseCode">Course Code</label>
          <input id="courseCode" type="text" placeholder="e.g. CS301" required />
        </div>
        <div class="field" style="grid-column: span 2;">
          <label for="courseTitle">Course Title</label>
          <input id="courseTitle" type="text" placeholder="e.g. Machine Learning Fundamentals" required />
        </div>
        <div class="field">
          <label for="courseCredits">Credits</label>
          <input id="courseCredits" type="number" step="0.5" min="0.5" placeholder="4" required />
        </div>
        <div class="field">
          <label for="courseGrade">Grade</label>
          <input id="courseGrade" type="text" placeholder="A+" />
        </div>
        <div class="field">
          <button class="btn-primary" type="submit">Add Course</button>
        </div>
      </form>
      <div class="toast" id="statusMsg"></div>
    </div>

    <div class="card">
      <h2 class="card-title">Course Ledger</h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Code</th>
              <th>Course Title</th>
              <th>Credits</th>
              <th>Grade</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody id="coursesBody"></tbody>
        </table>
      </div>
    </div>
  </div>

  <script>
    let state = {
      student_name: "",
      track: "Minor",
      target_credits: 20,
      courses: []
    };

    const el = {
      studentName: document.getElementById("studentName"),
      trackSelect: document.getElementById("trackSelect"),
      targetCredits: document.getElementById("targetCredits"),
      saveProfileBtn: document.getElementById("saveProfileBtn"),
      studentSubtitle: document.getElementById("studentSubtitle"),
      progressHeading: document.getElementById("progressHeading"),
      pctLabel: document.getElementById("pctLabel"),
      earnedStat: document.getElementById("earnedStat"),
      targetStat: document.getElementById("targetStat"),
      remainingStat: document.getElementById("remainingStat"),
      countStat: document.getElementById("countStat"),
      progressBar: document.getElementById("progressBar"),
      courseForm: document.getElementById("courseForm"),
      courseCode: document.getElementById("courseCode"),
      courseTitle: document.getElementById("courseTitle"),
      courseCredits: document.getElementById("courseCredits"),
      courseGrade: document.getElementById("courseGrade"),
      coursesBody: document.getElementById("coursesBody"),
      statusMsg: document.getElementById("statusMsg")
    };

    function fmtNum(n) {
      return Number.isInteger(n) ? String(n) : String(Number(n.toFixed(2)));
    }

    function setStatus(msg, isError = false) {
      el.statusMsg.style.color = isError ? "var(--danger)" : "var(--accent)";
      el.statusMsg.textContent = msg;
    }

    function render() {
      el.studentName.value = state.student_name || "";
      el.trackSelect.value = state.track || "Minor";
      el.targetCredits.value = fmtNum(Number(state.target_credits) || 20);

      const namePart = state.student_name ? `${state.student_name} • ` : "";
      el.studentSubtitle.textContent = `${namePart}${state.track} Degree Credit Ledger saved to amcec_credits.json`;
      el.progressHeading.textContent = `${state.track} Credit Progress`;

      const earned = state.courses.reduce((acc, c) => acc + (Number(c.credits) || 0), 0);
      const target = Math.max(Number(state.target_credits) || 20, 0.5);
      const remaining = Math.max(target - earned, 0);
      const pct = Math.min((earned / target) * 100, 100);

      el.earnedStat.textContent = fmtNum(earned);
      el.targetStat.textContent = fmtNum(target);
      el.remainingStat.textContent = fmtNum(remaining);
      el.countStat.textContent = String(state.courses.length);
      el.pctLabel.textContent = `${pct.toFixed(1)}%`;
      el.progressBar.style.width = `${pct}%`;

      if (!state.courses.length) {
        el.coursesBody.innerHTML = `<tr><td colspan="5" class="empty-state">No courses added yet. Use the form above to log your first course.</td></tr>`;
        return;
      }

      el.coursesBody.innerHTML = state.courses.map((c, idx) => `
        <tr>
          <td><strong>${escapeHtml(c.code)}</strong></td>
          <td>${escapeHtml(c.title)}</td>
          <td>${fmtNum(Number(c.credits) || 0)}</td>
          <td>${escapeHtml(c.grade || "-")}</td>
          <td><button class="btn-danger" type="button" onclick="deleteCourse(${idx})">Delete</button></td>
        </tr>
      `).join("");
    }

    function escapeHtml(str) {
      return String(str)
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;");
    }

    async function syncState(nextState, successText) {
      const res = await fetch("/api/state", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(nextState)
      });
      const data = await res.json();
      if (!res.ok) {
        setStatus(data.error || "Failed to save changes.", true);
        return;
      }
      state = data;
      render();
      if (successText) setStatus(successText);
    }

    el.saveProfileBtn.addEventListener("click", async () => {
      const target = parseFloat(el.targetCredits.value);
      if (Number.isNaN(target) || target <= 0) {
        setStatus("Please enter a valid positive target credit value.", true);
        return;
      }
      await syncState({
        ...state,
        student_name: el.studentName.value.trim(),
        track: el.trackSelect.value,
        target_credits: target
      }, "Profile and target credits saved.");
    });

    el.courseForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const code = el.courseCode.value.trim().toUpperCase();
      const title = el.courseTitle.value.trim();
      const credits = parseFloat(el.courseCredits.value);
      const grade = (el.courseGrade.value.trim() || "-").toUpperCase();

      if (!code || !title || Number.isNaN(credits) || credits <= 0) {
        setStatus("Enter valid course code, title, and positive credits.", true);
        return;
      }

      const nextCourses = [
        ...state.courses,
        { id: String(Date.now()), code, title, credits, grade }
      ];

      await syncState({
        ...state,
        student_name: el.studentName.value.trim(),
        track: el.trackSelect.value,
        target_credits: parseFloat(el.targetCredits.value) || state.target_credits,
        courses: nextCourses
      }, `Added ${code} (${fmtNum(credits)} credits).`);

      el.courseForm.reset();
      el.courseCode.focus();
    });

    window.deleteCourse = async function(index) {
      const nextCourses = state.courses.filter((_, i) => i !== index);
      await syncState({
        ...state,
        courses: nextCourses
      }, "Course removed.");
    };

    async function init() {
      const res = await fetch("/api/state");
      state = await res.json();
      render();
    }

    init();
  </script>
</body>
</html>
"""


class TrackerHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:
        return

    def _send_json(self, code: int, payload: dict) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_html(self, html: str) -> None:
        raw = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            self._send_html(HTML_PAGE)
        elif path == "/api/state":
            self._send_json(200, load_state())
        else:
            self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path != "/api/state":
            self._send_json(404, {"error": "Not found"})
            return

        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        try:
            parsed = json.loads(body.decode("utf-8"))
            updated = save_state(parsed)
            self._send_json(200, updated)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send_json(400, {"error": f"Invalid JSON payload: {exc}"})
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), TrackerHandler)
    url = f"http://{HOST}:{PORT}"
    print(f"AMCEC Credit Tracker running at {url}")
    print(f"Saving data to {DATA_FILE}")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()