import { useState, type FormEvent } from "react";
import { api, type Role } from "./api";
import { Problem, TopBar } from "./parts";

export function Start() {
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setProblem("");
    try {
      await action();
    } catch (error) {
      setProblem((error as Error).message);
    }
    setBusy(false);
  }

  const tryDemo = () =>
    run(async () => {
      await api("/api/demo", {});
      setReady(true);
    });

  const signIn = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    run(async () => {
      const user = await api<{ role: Role }>("/api/login", { email: form.get("email"), password: form.get("password") });
      location.assign(user.role === "staff" ? "/staff" : "/chat");
    });
  };

  return (
    <div className="page narrow">
      <TopBar title="CredAssist" />
      <main className="start">
        <h1>Understand your credit score, and what to do about it.</h1>
        <p>Ask in your own words. You get a short answer, one next step, and the exact line it came from.</p>

        {ready ? (
          <section>
            <h2>Your demo is ready</h2>
            <p>You play both sides. Ask as the member, then answer as staff in the second tab.</p>
            <p className="buttons">
              <a className="button go" href="/chat">
                Ask as a member
              </a>
              <a className="button" href="/staff" target="_blank" rel="noreferrer">
                Open the staff screen in a new tab
              </a>
            </p>
          </section>
        ) : (
          <p className="buttons">
            <button className="go" onClick={tryDemo} disabled={busy}>
              Try the demo
            </button>
            <span>No sign-up. It is deleted after 24 hours.</span>
          </p>
        )}

        <details>
          <summary>Sign in</summary>
          <form onSubmit={signIn}>
            <label>
              Email
              <input name="email" type="email" required autoComplete="username" />
            </label>
            <label>
              Password
              <input name="password" type="password" required autoComplete="current-password" />
            </label>
            <button disabled={busy}>Sign in</button>
          </form>
        </details>
        <Problem text={problem} />
      </main>
    </div>
  );
}
