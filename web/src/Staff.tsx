import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, useChanges, type Case, type CaseView } from "./api";
import { Composer, Messages, Problem, TopBar } from "./parts";

const GROUPS = [
  ["waiting", "Waiting"],
  ["with_staff", "With staff"],
  ["closed", "Closed"],
] as const;

const REASONS: Record<string, string> = {
  urgent: "Urgent",
  asked_for_person: "Asked for a person",
  not_covered: "Not in the guides",
  ai_unavailable: "AI unavailable",
  limit_reached: "AI limit reached",
};

function age(since: string) {
  const minutes = Math.max(0, Math.round((Date.now() - Date.parse(since)) / 60000));
  return minutes < 60 ? `${minutes} min` : `${Math.round(minutes / 60)} h`;
}

const Tag = ({ reason }: { reason: string }) =>
  reason === "urgent" ? <b className="tag">URGENT</b> : <em>{REASONS[reason] ?? reason}</em>;

export function Staff() {
  const [cases, setCases] = useState<Case[]>([]);
  const [open, setOpen] = useState<CaseView | null>(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");
  const chosen = useRef<number | null>(null); // the case on screen, read by reloads

  const failed = useCallback((error: unknown) => {
    if (error instanceof ApiError && error.status === 401) location.assign("/");
    else setProblem((error as Error).message);
  }, []);

  const show = useCallback((view: CaseView) => {
    if (view.case.id === chosen.current) setOpen(view);
  }, []);

  const reload = useCallback(() => {
    api<{ cases: Case[] }>("/api/cases").then((data) => setCases(data.cases), failed);
    if (chosen.current) api<CaseView>(`/api/cases/${chosen.current}`).then(show, failed);
  }, [failed, show]);

  useEffect(reload, [reload]);
  useChanges("staff", reload);

  function choose(id: number | null) {
    chosen.current = id;
    setOpen(null);
    setText("");
    setProblem("");
    reload();
  }

  async function run(action: () => Promise<CaseView>, after?: () => void) {
    setBusy(true);
    setProblem("");
    try {
      show(await action());
      after?.();
      reload();
    } catch (error) {
      failed(error);
    }
    setBusy(false);
  }

  return (
    <div className="page wide fill">
      <TopBar title="CredAssist staff" />
      <main className={open ? "split picked" : "split"}>
        <nav aria-label="Cases">
          {GROUPS.map(([state, title]) => {
            const rows = cases.filter((c) => c.state === state);
            return (
              <section key={state}>
                <h2>
                  {title} ({rows.length})
                </h2>
                {rows.map((c) => (
                  <button
                    key={c.id}
                    className="row"
                    aria-current={open?.case.id === c.id}
                    onClick={() => choose(c.id)}
                  >
                    <span>
                      <Tag reason={c.reason} /> {age(c.created_at)}
                      {c.is_sample && " · Sample"}
                    </span>
                    {c.summary}
                  </button>
                ))}
              </section>
            );
          })}
        </nav>
        {open ? (
          <section className="case" aria-label="Case">
            <div className="case-head">
              <button className="back" onClick={() => choose(null)}>
                Back to cases
              </button>
              <h2>
                <Tag reason={open.case.reason} /> {open.case.member}
              </h2>
              <p className="summary">{open.case.summary}</p>
            </div>
            <Messages messages={open.messages} mine="staff" />
            <Problem text={problem} />
            {open.case.state === "closed" ? (
              <p className="status">This case is closed.</p>
            ) : (
              <Composer
                label="Write a reply"
                value={text}
                busy={busy}
                onChange={setText}
                onSend={() =>
                  run(() => api(`/api/cases/${open.case.id}/messages`, { text }), () => setText(""))
                }
              >
                <button type="button" disabled={busy} onClick={() => run(() => api(`/api/cases/${open.case.id}/close`, {}))}>
                  Close case
                </button>
              </Composer>
            )}
          </section>
        ) : (
          <p className="empty">
            Pick a case to read it and reply.
            <Problem text={problem} />
          </p>
        )}
      </main>
    </div>
  );
}
