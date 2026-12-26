// A page of its own to find out whether voice chat can work inside Telegram on a given phone.
// Nothing in the game uses it: delete this folder, mic-test.html and /mictest when that is known.
import "@fontsource/dela-gothic-one/latin-400.css";
import { createRoot } from "react-dom/client";

import "../index.css";
import { prepareWindow } from "../services/telegram";
import { MicTest } from "./MicTest";

prepareWindow();
createRoot(document.getElementById("root")!).render(<MicTest />);
