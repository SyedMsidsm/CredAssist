import { useEffect, useRef, type ReactNode } from "react";
import type { Message } from "./api";

export function TopBar({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header>
      <div className="bar">
        <a href="/">{title}</a>
        <span>{children ?? "Demo credit union"}</span>
      </div>
      <p className="warn">Demo credit union. Not a real bank. Please don't enter real account details.</p>
    </header>
  );
}

const NAMES = { member: "Member", assistant: "CredAssist", staff: "Staff" };

/** The messages of one chat. `mine` is who is looking, so their side goes on the right. */
export function Messages({ messages, mine, waiting, children }: {
  messages: Message[];
  mine: "member" | "staff";
  waiting?: boolean;
  children?: ReactNode;
}) {
  const end = useRef<HTMLDivElement>(null);
  const last = messages.at(-1)?.id;
  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [last, waiting]);

  return (
    <div className="chat" role="log" aria-label="Chat">
      {messages.map((message) => {
        const own = message.role === mine;
        return (
          <article key={message.id} className={own ? "mine" : "theirs"}>
            {/* staff need to tell the member from CredAssist; members only need to spot a person */}
            <span className={!own && (mine === "staff" || message.role === "staff") ? "who" : "who hidden"}>{NAMES[message.role]}</span>
            <p className="said">{message.text}</p>
            {message.next_step && (
              <p className="next">
                <b>Do this next</b>
                {message.next_step}
              </p>
            )}
            {message.quotes.map((quote, index) => (
              <blockquote key={index}>
                "{quote.text}"
                <cite>
                  From our guide "{quote.guide}: {quote.heading}"
                  {quote.sources.map((source) => (
                    <span key={source.url}>
                      Official source:{" "}
                      <a href={source.url} target="_blank" rel="noreferrer">
                        {source.name}
                      </a>
                    </span>
                  ))}
                </cite>
              </blockquote>
            ))}
          </article>
        );
      })}
      {children}
      <div ref={end} />
    </div>
  );
}

export function Composer(props: {
  label: string;
  value: string;
  busy: boolean;
  onChange: (value: string) => void;
  onSend: () => void;
  children?: ReactNode;
}) {
  return (
    <form
      className="send"
      onSubmit={(event) => {
        event.preventDefault();
        if (props.value.trim() && !props.busy) props.onSend();
      }}
    >
      <input
        aria-label={props.label}
        placeholder={props.label}
        value={props.value}
        maxLength={1000}
        onChange={(event) => props.onChange(event.target.value)}
      />
      <button className="go" disabled={props.busy || !props.value.trim()}>
        Send
      </button>
      {props.children}
    </form>
  );
}

export const Problem = ({ text }: { text: string }) =>
  text ? (
    <p className="problem" role="alert">
      {text}
    </p>
  ) : null;
