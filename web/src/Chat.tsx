import { useCallback, useEffect, useState } from "react";
import { api, ApiError, useChanges, type ChatView } from "./api";
import { Composer, Messages, Problem, TopBar } from "./parts";

export function Chat() {
  const [view, setView] = useState<ChatView>({ messages: [], with_staff: false });
  const [demo, setDemo] = useState(false);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  const failed = useCallback((error: unknown) => {
    if (error instanceof ApiError && error.status === 401) location.assign("/");
    else setProblem((error as Error).message);
  }, []);
  const reload = useCallback(() => api<ChatView>("/api/chat").then(setView, failed), [failed]);

  useEffect(() => {
    reload();
    api<{ demo: boolean }>("/api/me/member").then((me) => setDemo(me.demo), failed);
  }, [reload, failed]);
  useChanges("member", reload);

  async function run(action: () => Promise<ChatView>, after?: () => void) {
    setBusy(true);
    setProblem("");
    try {
      setView(await action());
      after?.();
    } catch (error) {
      failed(error);
    }
    setBusy(false);
  }

  return (
    <div className="page narrow fill">
      <TopBar title="CredAssist">
        {demo ? (
          <a href="/staff" target="_blank" rel="noreferrer">
            Open staff screen
          </a>
        ) : undefined}
      </TopBar>
      <Messages messages={view.messages} mine="member" waiting={busy}>
        {view.messages.length === 0 && (
          <p className="hint">Try: "I paid my EMI late last month. Will it hurt my score?"</p>
        )}
        {busy && <p className="hint">Looking through the guides…</p>}
      </Messages>
      <div className="foot">
        {view.with_staff ? (
          <p className="status" role="status">
            A person is looking at this. They'll reply here.
          </p>
        ) : (
          <button onClick={() => run(() => api("/api/chat/person", {}))} disabled={busy}>
            Talk to a person
          </button>
        )}
        <p className="small">Messages are sent to Adaption Labs, the AI service.</p>
      </div>
      <Problem text={problem} />
      <Composer
        label="Ask about your credit score or account"
        value={text}
        busy={busy}
        onChange={setText}
        onSend={() => run(() => api("/api/chat/messages", { text }), () => setText(""))}
      />
    </div>
  );
}
