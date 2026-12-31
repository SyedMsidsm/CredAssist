import { createRoot } from "react-dom/client";
import { Chat } from "./Chat";
import { Staff } from "./Staff";
import { Start } from "./Start";
import "./styles.css";

// three views, so the address decides and no router is needed
const Page = location.pathname === "/chat" ? Chat : location.pathname === "/staff" ? Staff : Start;

createRoot(document.getElementById("root")!).render(<Page />);
