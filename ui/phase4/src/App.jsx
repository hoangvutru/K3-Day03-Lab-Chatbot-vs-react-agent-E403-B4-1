import { useMemo, useRef, useState } from "react";
import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import {
  ArrowDown,
  ArrowRight,
  Brain,
  CaretLeft,
  CaretRight,
  Check,
  CircleNotch,
  ClockCounterClockwise,
  Database,
  GitBranch,
  Lightning,
  Play,
  ShieldCheck,
  Sparkle,
  Trash,
} from "@phosphor-icons/react";

gsap.registerPlugin(ScrollTrigger, useGSAP);

const SAMPLE_GOALS = [
  "Tôi là sinh viên năm 2, đã biết Python cơ bản và muốn trở thành Machine Learning Engineer trong 12 tháng.",
  "Tôi học ngành Kinh tế và muốn chuyển sang Data Analyst từ con số 0.",
  "Tôi muốn xây lộ trình Data Science từ Python đến Machine Learning nâng cao.",
];

function compactObservation(raw) {
  try {
    const parsed = JSON.parse(raw);
    const courses = parsed.courses || [];
    return {
      ok: parsed.ok,
      count: courses.length,
      names: courses.slice(0, 3).map((course) => course.title),
    };
  } catch {
    return { ok: false, count: 0, names: [] };
  }
}

function StatusMark({ status }) {
  const complete = status === "completed";
  const failed = status === "failed";
  return (
    <span className={`status-mark status-${status}`}>
      {complete ? <Check size={14} weight="bold" /> : null}
      {failed ? "!" : null}
      {!complete && !failed ? <CircleNotch size={14} /> : null}
      {status}
    </span>
  );
}

function Header({ result }) {
  return (
    <header className="nav-shell">
      <a className="brand" href="#top" aria-label="Phase 4 home">
        <span className="brand-index">P4</span>
        <span>Autonomous Course Agent</span>
      </a>
      <nav aria-label="Điều hướng chính">
        <a href="#planning">Planning</a>
        <a href="#execution">Execution</a>
        <a href="#roadmap">Roadmap</a>
      </nav>
      <div className="runtime-state">
        <span className={`runtime-dot ${result ? "is-ready" : ""}`} />
        {result ? result.status : "Ready"}
      </div>
    </header>
  );
}

function CapabilityMarquee() {
  const capabilities = [
    "Planning",
    "Memory",
    "Grounded tools",
    "Evaluation",
    "Prompt guardrails",
    "Resume",
  ];
  const track = [...capabilities, ...capabilities];
  return (
    <div className="capability-marquee" aria-label="Năng lực của agent">
      <div className="marquee-track">
        {track.map((capability, index) => (
          <span key={`${capability}-${index}`}>
            {capability}
            <i aria-hidden="true" />
          </span>
        ))}
      </div>
    </div>
  );
}

function GoalComposer({ onRun, loading }) {
  const [goal, setGoal] = useState(SAMPLE_GOALS[0]);
  const [offline, setOffline] = useState(false);
  const [resume, setResume] = useState(true);

  const submit = (event) => {
    event.preventDefault();
    onRun({ goal, offline, resume, max_steps: 8 });
  };

  return (
    <form className="goal-composer" onSubmit={submit}>
      <div className="composer-head">
        <span>Mục tiêu dài hạn</span>
        <Brain size={24} weight="duotone" />
      </div>
      <textarea
        value={goal}
        onChange={(event) => setGoal(event.target.value)}
        rows={6}
        maxLength={800}
        aria-label="Mục tiêu học tập dài hạn"
      />
      <div className="sample-row">
        {SAMPLE_GOALS.map((sample, index) => (
          <button
            type="button"
            key={sample}
            onClick={() => setGoal(sample)}
            className={goal === sample ? "is-active" : ""}
          >
            Mẫu {index + 1}
          </button>
        ))}
      </div>
      <div className="composer-options">
        <label>
          <input
            type="checkbox"
            checked={resume}
            onChange={(event) => setResume(event.target.checked)}
          />
          <span>Resume Memory</span>
        </label>
        <label>
          <input
            type="checkbox"
            checked={offline}
            onChange={(event) => setOffline(event.target.checked)}
          />
          <span>Planner offline</span>
        </label>
      </div>
      <button className="run-button" disabled={loading || !goal.trim()}>
        {loading ? (
          <>
            <CircleNotch className="spin" size={20} />
            Agent đang theo đuổi goal
          </>
        ) : (
          <>
            Chạy Autonomous Plan
            <Play size={18} weight="fill" />
          </>
        )}
      </button>
    </form>
  );
}

function PlanningAccordion({ plan }) {
  const [active, setActive] = useState(0);
  return (
    <div className="plan-accordion">
      {plan.map((task, index) => (
        <button
          type="button"
          className={`plan-slice ${active === index ? "is-open" : ""}`}
          key={task.task_id}
          onMouseEnter={() => setActive(index)}
          onFocus={() => setActive(index)}
          onClick={() => setActive(index)}
        >
          <span className="slice-index">{String(index + 1).padStart(2, "0")}</span>
          <span className="slice-body">
            <strong>{task.objective}</strong>
            <small>
              {task.query} · {task.difficulty || "Mọi trình độ"}
            </small>
          </span>
          <StatusMark status={task.status} />
        </button>
      ))}
    </div>
  );
}

function EvaluationCarousel({ evaluations }) {
  const [active, setActive] = useState(0);
  const entries = evaluations.length
    ? evaluations
    : [{ reason: "Chưa có evaluation.", unique_courses: 0, difficulty_levels: [] }];
  const current = entries[Math.min(active, entries.length - 1)];

  return (
    <div className="evaluation-carousel">
      <div className="evaluation-copy">
        <p>{current.reason}</p>
        <strong>{current.unique_courses || 0} khóa đã xác minh</strong>
        <span>
          {(current.difficulty_levels || []).join(" · ") || "Chưa có tầng độ khó"}
        </span>
      </div>
      <div className="carousel-controls">
        <button
          type="button"
          aria-label="Evaluation trước"
          onClick={() => setActive((value) => Math.max(0, value - 1))}
          disabled={active === 0}
        >
          <CaretLeft size={18} />
        </button>
        <span>{active + 1} / {entries.length}</span>
        <button
          type="button"
          aria-label="Evaluation tiếp theo"
          onClick={() => setActive((value) => Math.min(entries.length - 1, value + 1))}
          disabled={active === entries.length - 1}
        >
          <CaretRight size={18} />
        </button>
      </div>
    </div>
  );
}

function App() {
  const root = useRef(null);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [lastGoal, setLastGoal] = useState(SAMPLE_GOALS[0]);

  const actionTrace = useMemo(
    () => (result?.trace || []).filter((item) => item.Action),
    [result],
  );

  useGSAP(
    () => {
      gsap.from(".hero-kicker, .hero-title, .hero-copy, .hero-actions", {
        y: 36,
        opacity: 0,
        duration: 0.9,
        stagger: 0.12,
        ease: "power3.out",
      });
      gsap.fromTo(
        ".inline-visual",
        { scale: 0.8, opacity: 0.35 },
        {
          scale: 1,
          opacity: 1,
          ease: "none",
          scrollTrigger: {
            trigger: ".hero",
            start: "top top",
            end: "bottom top",
            scrub: true,
          },
        },
      );
    },
    { scope: root },
  );

  useGSAP(
    () => {
      if (!result) return;
      gsap.from(".bento-card", {
        y: 55,
        opacity: 0,
        duration: 0.75,
        stagger: 0.08,
        ease: "power3.out",
        scrollTrigger: {
          trigger: ".bento-grid",
          start: "top 82%",
        },
      });
      gsap.utils.toArray(".trace-card").forEach((card, index) => {
        gsap.fromTo(
          card,
          { y: 90, scale: 0.94, opacity: 0.45 },
          {
            y: index * 8,
            scale: 1,
            opacity: 1,
            ease: "none",
            scrollTrigger: {
              trigger: card,
              start: "top 88%",
              end: "top 48%",
              scrub: true,
            },
          },
        );
      });
      ScrollTrigger.refresh();
    },
    { scope: root, dependencies: [result] },
  );

  const runGoal = async (payload) => {
    setLoading(true);
    setError("");
    setLastGoal(payload.goal);
    try {
      const response = await fetch("/api/goals", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Không thể chạy goal.");
      setResult(data);
      window.setTimeout(() => {
        document.getElementById("planning")?.scrollIntoView({ behavior: "smooth" });
      }, 120);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  };

  const clearMemory = async () => {
    if (!window.confirm("Xóa Memory của goal này và bắt đầu lại?")) return;
    try {
      await fetch(`/api/memory?goal=${encodeURIComponent(lastGoal)}`, {
        method: "DELETE",
      });
      setResult(null);
    } catch {
      setError("Không thể xóa Memory.");
    }
  };

  return (
    <main ref={root} id="top" className="app-shell">
      <Header result={result} />

      <section className="hero">
        <div className="hero-copy-column">
          <div className="hero-kicker">
            <Lightning size={18} weight="fill" />
            Planning · Memory · Evaluation
          </div>
          <h1 className="hero-title">
            Mục tiêu thành{" "}
            <span
              className="inline-visual"
              role="img"
              aria-label="Không gian học tập"
            />
            {" "}lộ trình có trí nhớ.
          </h1>
          <p className="hero-copy">
            Phase 4 không chỉ trả lời. Agent tự chia goal, thực thi từng task,
            lưu tiến độ, đánh giá khoảng trống và tiếp tục từ nơi đã dừng.
          </p>
          <div className="hero-actions">
            <a className="primary-link" href="#goal-console">
              Khởi tạo goal
              <ArrowDown size={18} />
            </a>
            <a className="secondary-link" href="#planning">
              Xem cách agent vận hành
              <ArrowRight size={18} />
            </a>
          </div>
        </div>
        <div id="goal-console" className="hero-console-column">
          <GoalComposer onRun={runGoal} loading={loading} />
          {error ? <div className="error-banner" role="alert">{error}</div> : null}
        </div>
      </section>

      <CapabilityMarquee />

      {result ? (
        <>
          <section id="planning" className="workspace-section">
            <div className="section-heading">
              <span>Kế hoạch đang sống</span>
              <h2>Agent nhìn thấy toàn bộ hành trình, không chỉ Action kế tiếp.</h2>
            </div>

            <div className="bento-grid">
              <article className="bento-card plan-card">
                <div className="card-heading">
                  <GitBranch size={24} weight="duotone" />
                  <div>
                    <span>Planning</span>
                    <h3>{result.plan.length} task có thứ tự</h3>
                  </div>
                </div>
                <PlanningAccordion plan={result.plan} />
              </article>

              <article className="bento-card memory-card">
                <div className="card-heading">
                  <Database size={24} weight="duotone" />
                  <div>
                    <span>Persistent Memory</span>
                    <h3>{result.resumed ? "Đã resume" : "Goal mới"}</h3>
                  </div>
                </div>
                <dl className="memory-list">
                  <div>
                    <dt>Goal ID</dt>
                    <dd>{result.goal_id}</dd>
                  </div>
                  <div>
                    <dt>Plan source</dt>
                    <dd>{result.plan_source}</dd>
                  </div>
                  <div>
                    <dt>Re-plans</dt>
                    <dd>{result.replans}</dd>
                  </div>
                </dl>
                <button className="danger-link" type="button" onClick={clearMemory}>
                  <Trash size={17} />
                  Xóa Memory goal này
                </button>
              </article>

              <article className="bento-card metric-card">
                <ClockCounterClockwise size={23} />
                <strong>{actionTrace.length}</strong>
                <span>Autonomous steps</span>
              </article>
              <article className="bento-card metric-card accent-card">
                <ShieldCheck size={23} />
                <strong>{result.guardrail_triggered ? "Blocked" : "Grounded"}</strong>
                <span>Safety state</span>
              </article>
              <article className="bento-card metric-card">
                <Sparkle size={23} />
                <strong>{result.status}</strong>
                <span>Goal evaluation</span>
              </article>
            </div>
          </section>

          <section id="execution" className="execution-section">
            <div className="execution-intro">
              <span>Execution trace</span>
              <h2>Mỗi quyết định để lại bằng chứng.</h2>
              <p>
                Tool chỉ đọc catalog. Observation được lưu vào Memory trước khi
                Agent đánh giá bước tiếp theo.
              </p>
            </div>
            <div className="trace-stack">
              {actionTrace.map((item, index) => {
                const observation = compactObservation(item.Observation);
                return (
                  <article className="trace-card" key={`${item.Step}-${item.Plan}`}>
                    <div className="trace-number">{String(index + 1).padStart(2, "0")}</div>
                    <div className="trace-main">
                      <span>{item.Plan}</span>
                      <h3>{item.Action.tool}</h3>
                      <code>
                        {JSON.stringify(item.Action.arguments, null, 2)}
                      </code>
                    </div>
                    <div className="trace-result">
                      <span>Observation</span>
                      <strong>{observation.count} khóa</strong>
                      {observation.names.map((name) => <small key={name}>{name}</small>)}
                      <p>{item.Memory}</p>
                    </div>
                  </article>
                );
              })}
            </div>
          </section>

          <section className="evaluation-section">
            <div className="section-heading compact-heading">
              <span>Goal evaluation</span>
              <h2>Hoàn thành chỉ khi đủ bằng chứng.</h2>
            </div>
            <EvaluationCarousel evaluations={result.evaluations || []} />
          </section>

          <section id="roadmap" className="roadmap-section">
            <div className="roadmap-orbit" aria-hidden="true" />
            <div className="roadmap-heading">
              <span>Grounded roadmap</span>
              <h2>Kế hoạch có thể tiếp tục vào ngày mai.</h2>
            </div>
            <pre>{result.answer}</pre>
            <div className="roadmap-actions">
              <button
                type="button"
                onClick={() => runGoal({
                  goal: lastGoal,
                  offline: false,
                  resume: true,
                  max_steps: 8,
                })}
                disabled={loading}
              >
                <ClockCounterClockwise size={18} />
                Resume goal
              </button>
              <a href="#goal-console">
                Tạo goal khác
                <ArrowRight size={18} />
              </a>
            </div>
          </section>
        </>
      ) : (
        <section className="empty-preview" aria-label="Mô tả quy trình">
          <div>Planning</div>
          <ArrowRight size={22} />
          <div>Execution</div>
          <ArrowRight size={22} />
          <div>Memory</div>
          <ArrowRight size={22} />
          <div>Evaluation</div>
        </section>
      )}

      <footer>
        <div>
          <span className="brand-index">P4</span>
          <strong>Autonomous Course Agent</strong>
        </div>
        <p>Planning rõ ràng. Memory có kiểm soát. Dữ liệu có nguồn gốc.</p>
      </footer>
    </main>
  );
}

export default App;
